import streamlit as st
import pandas as pd
import json
import xml.etree.ElementTree as ET
import xml.dom.minidom
from typing import Dict, List, Optional
import plotly.express as px
import plotly.graph_objects as go
from dotenv import load_dotenv
import io
import tempfile
import os
from sqlalchemy import text

# Import HANA connection module
from hana import HANAConnection

#############################################################################
# GEN AI HUB SETUP
#############################################################################
from dotenv import load_dotenv
load_dotenv()
from gen_ai_hub.proxy.core.proxy_clients import get_proxy_client

proxy_client = get_proxy_client("gen-ai-hub")  # for an AI Core proxy

from langchain.prompts import PromptTemplate
from gen_ai_hub.proxy.langchain.openai import ChatOpenAI

#############################################################################
# CSV TO XML AND HANA FUNCTIONS
#############################################################################

def csv_to_xml(df: pd.DataFrame, root_name: str = "data", row_name: str = "row") -> str:
    """
    Convert a pandas DataFrame to XML format
    
    Args:
        df (pd.DataFrame): DataFrame to convert
        root_name (str): Name of the root XML element
        row_name (str): Name of each row element
        
    Returns:
        str: XML string representation
    """
    # Create root element
    root = ET.Element(root_name)
    
    # Add each row as a child element
    for index, row in df.iterrows():
        row_element = ET.SubElement(root, row_name)
        row_element.set("id", str(index))
        
        # Add each column as a child element
        for column, value in row.items():
            col_element = ET.SubElement(row_element, str(column).replace(" ", "_").replace("-", "_"))
            col_element.text = str(value) if pd.notna(value) else ""
    
    # Convert to string and format
    xml_string = ET.tostring(root, encoding='unicode')
    
    # Pretty print the XML
    dom = xml.dom.minidom.parseString(xml_string)
    return dom.toprettyxml(indent="  ")

def generate_hana_table_schema_with_llm(df: pd.DataFrame, table_name: str) -> str:
    """
    Use LLM to generate optimal HANA table schema based on DataFrame structure
    """
    # Get DataFrame info
    df_info = {
        "table_name": table_name,
        "columns": list(df.columns),
        "data_types": df.dtypes.to_dict(),
        "sample_data": df.head(3).to_dict(),
        "max_string_lengths": {}
    }
    
    # Calculate max string lengths for varchar sizing
    for col in df.columns:
        if df[col].dtype == 'object':
            max_len = df[col].astype(str).str.len().max()
            df_info["max_string_lengths"][col] = max_len
    
    prompt = f"""
    Based on the following DataFrame structure, generate an optimal SAP HANA table creation SQL statement.
    
    Table Name: {table_name}
    Columns: {df_info['columns']}
    Data Types: {json.dumps(df_info['data_types'], indent=2, default=str)}
    Sample Data: {json.dumps(df_info['sample_data'], indent=2, default=str)}
    Max String Lengths: {json.dumps(df_info['max_string_lengths'], indent=2)}
    
    Requirements:
    1. Use appropriate SAP HANA data types (NVARCHAR, INTEGER, DECIMAL, DATE, TIMESTAMP, etc.)
    2. For string columns, use appropriate VARCHAR/NVARCHAR lengths based on max lengths + buffer
    3. Consider adding a primary key if one doesn't exist
    4. Use proper column naming conventions
    5. Add NOT NULL constraints where appropriate
    
    Return ONLY the CREATE TABLE SQL statement, nothing else.
    """
    
    return ask_llm_simple(prompt)

def create_table_in_hana(hana_connection: HANAConnection, create_sql: str) -> bool:
    """
    Create a table in HANA using the provided SQL
    """
    try:
        # Execute the CREATE TABLE statement
        result = hana_connection.connection.execute(text(create_sql))
        return True
    except Exception as e:
        st.error(f"Error creating table: {str(e)}")
        return False

def insert_data_to_hana(hana_connection: HANAConnection, df: pd.DataFrame, table_name: str, schema: str = None) -> bool:
    """
    Insert DataFrame data into HANA table
    """
    try:
        # Prepare table name
        if schema:
            full_table_name = f'"{schema}"."{table_name}"'
        else:
            full_table_name = f'"{table_name}"'
        
        # Use pandas to_sql method
        df.to_sql(
            name=table_name,
            con=hana_connection.engine,
            schema=schema,
            if_exists='append',
            index=False,
            method='multi'
        )
        return True
    except Exception as e:
        st.error(f"Error inserting data: {str(e)}")
        return False

def process_csv_with_llm(df: pd.DataFrame, filename: str) -> Dict:
    """
    Use LLM to analyze CSV and provide processing recommendations
    """
    df_info = {
        "filename": filename,
        "rows": len(df),
        "columns": len(df.columns),
        "column_names": list(df.columns),
        "data_types": df.dtypes.to_dict(),
        "sample_data": df.head(5).to_dict(),
        "null_counts": df.isnull().sum().to_dict()
    }
    
    prompt = f"""
    Analyze the following CSV file and provide processing recommendations:
    
    File: {filename}
    Rows: {df_info['rows']}
    Columns: {df_info['columns']}
    Column Names: {df_info['column_names']}
    Data Types: {json.dumps(df_info['data_types'], indent=2, default=str)}
    Sample Data: {json.dumps(df_info['sample_data'], indent=2, default=str)}
    Null Counts: {json.dumps(df_info['null_counts'], indent=2, default=str)}
    
    Please provide:
    1. A summary of the data content
    2. Suggested table name for HANA storage
    3. Data quality assessment
    4. Any data cleaning recommendations
    5. Optimal XML structure recommendations
    
    Format your response as a clear analysis.
    """
    
    analysis = ask_llm_simple(prompt)
    
    # Extract suggested table name (simple approach)
    table_name = filename.replace('.csv', '').replace(' ', '_').replace('-', '_').upper()
    
    return {
        "analysis": analysis,
        "suggested_table_name": table_name,
        "data_summary": df_info
    }

#############################################################################
# LLM FUNCTIONS 
#############################################################################

def ask_llm_simple(prompt: str) -> str:
    """
    Invoke the LLM (GPT-4 via the AI Core proxy) with the provided prompt
    """
    llm = ChatOpenAI(proxy_model_name="gpt-4.1", proxy_client=proxy_client)
    response = llm.invoke(prompt).content
    return response

def analyze_table_with_llm(df: pd.DataFrame, table_name: str) -> str:
    """
    Analyze a DataFrame using LLM and provide insights
    """
    # Get basic info about the DataFrame
    df_info = {
        "table_name": table_name,
        "rows": len(df),
        "columns": len(df.columns),
        "column_names": list(df.columns),
        "data_types": df.dtypes.to_dict(),
        "sample_data": df.head(3).to_dict(),
        "null_counts": df.isnull().sum().to_dict()
    }
    
    # Create prompt for analysis
    prompt = f"""
    Analyze the following database table and provide insights:
    
    Table Name: {table_name}
    Number of Rows: {df_info['rows']}
    Number of Columns: {df_info['columns']}
    
    Column Information:
    {json.dumps(df_info['data_types'], indent=2, default=str)}
    
    Sample Data (first 3 rows):
    {json.dumps(df_info['sample_data'], indent=2, default=str)}
    
    Null Value Counts:
    {json.dumps(df_info['null_counts'], indent=2, default=str)}
    
    Please provide:
    1. A summary of what this table contains
    2. Key insights about the data quality
    3. Potential business use cases
    4. Any data patterns or anomalies you notice
    5. Suggestions for further analysis
    
    Keep the response concise but informative.
    """
    
    return ask_llm_simple(prompt)

def generate_sql_query_with_llm(table_info: Dict, user_question: str) -> str:
    """
    Generate SQL query based on user question and table information
    """
    prompt = f"""
    Based on the following table information, generate a SQL query to answer the user's question.
    
    Table Information:
    {json.dumps(table_info, indent=2, default=str)}
    
    User Question: {user_question}
    
    Please provide:
    1. A SQL query that answers the question
    2. A brief explanation of what the query does
    
    Return only the SQL query and explanation, no additional text.
    """
    
    return ask_llm_simple(prompt)

#############################################################################
# STREAMLIT APP
#############################################################################

def main():
    st.set_page_config(
        page_title="HANA Data Analysis with AI",
        page_icon="🏢",
        layout="wide"
    )
    
    st.title("🏢 SAP HANA Data Analysis with AI")
    st.markdown("---")
    
    # Initialize session state
    if 'hana_connection' not in st.session_state:
        st.session_state.hana_connection = None
    if 'connected' not in st.session_state:
        st.session_state.connected = False
    if 'tables_data' not in st.session_state:
        st.session_state.tables_data = {}
    if 'tables_list' not in st.session_state:
        st.session_state.tables_list = []
    
    # Sidebar for connection
    with st.sidebar:
        st.header("🔗 Database Connection")
        
        if not st.session_state.connected:
            st.info("Connect to SAP HANA to start analyzing data")
            if st.button("Connect to HANA", type="primary"):
                with st.spinner("Connecting to SAP HANA..."):
                    try:
                        hana = HANAConnection()
                        if hana.connect():
                            st.session_state.hana_connection = hana
                            st.session_state.connected = True
                            st.success("✅ Connected successfully!")
                            st.rerun()
                        else:
                            st.error("❌ Connection failed!")
                    except Exception as e:
                        st.error(f"❌ Error: {str(e)}")
        else:
            st.success("✅ Connected to SAP HANA")
            if st.button("Disconnect"):
                if st.session_state.hana_connection:
                    st.session_state.hana_connection.disconnect()
                st.session_state.connected = False
                st.session_state.hana_connection = None
                st.session_state.tables_data = {}
                st.session_state.tables_list = []
                st.rerun()
    
    if not st.session_state.connected:
        st.warning("Please connect to SAP HANA using the sidebar to start analyzing data.")
        return
    
    # Main content tabs
    tab1, tab2, tab3, tab4, tab5 = st.tabs(["📊 Tables Overview", "🔍 Table Analysis", "💬 AI Query Assistant", "📈 Data Visualization", "📄 CSV to XML & HANA"])
    
    with tab1:
        st.header("Database Tables Overview")
        
        col1, col2 = st.columns([1, 1])
        
        with col1:
            schema_filter = st.text_input("Filter by Schema (optional)", placeholder="Enter schema name...")
        
        with col2:
            if st.button("Load Tables", type="primary"):
                with st.spinner("Loading tables from HANA..."):
                    hana = st.session_state.hana_connection
                    tables = hana.get_tables(schema_filter if schema_filter else None)
                    st.session_state.tables_list = tables
        
        if st.session_state.tables_list:
            st.subheader(f"Found {len(st.session_state.tables_list)} tables")
            
            # Display tables in a nice format
            tables_df = pd.DataFrame(st.session_state.tables_list)
            st.dataframe(tables_df, use_container_width=True)
            
            # Load selected tables
            st.subheader("Load Tables for Analysis")
            selected_tables = st.multiselect(
                "Select tables to load:",
                options=[f"{t['schema']}.{t['table_name']}" for t in st.session_state.tables_list],
                help="Select tables you want to analyze with AI"
            )
            
            col1, col2 = st.columns([1, 1])
            with col1:
                row_limit = st.number_input("Row limit per table", min_value=10, max_value=10000, value=1000)
            
            with col2:
                if st.button("Load Selected Tables") and selected_tables:
                    with st.spinner("Loading table data..."):
                        hana = st.session_state.hana_connection
                        for table_full_name in selected_tables:
                            schema, table_name = table_full_name.split('.')
                            df = hana.load_table_to_dataframe(table_name, schema, row_limit)
                            if not df.empty:
                                st.session_state.tables_data[table_full_name] = df
                        st.success(f"Loaded {len(st.session_state.tables_data)} tables successfully!")
    
    with tab2:
        st.header("AI-Powered Table Analysis")
        
        if not st.session_state.tables_data:
            st.info("Please load some tables in the 'Tables Overview' tab first.")
        else:
            selected_table = st.selectbox(
                "Select a table to analyze:",
                options=list(st.session_state.tables_data.keys())
            )
            
            if selected_table:
                df = st.session_state.tables_data[selected_table]
                
                col1, col2 = st.columns([2, 1])
                
                with col1:
                    st.subheader(f"Table: {selected_table}")
                    st.write(f"**Rows:** {len(df)} | **Columns:** {len(df.columns)}")
                    
                    # Show data preview
                    with st.expander("Data Preview", expanded=True):
                        st.dataframe(df.head(10), use_container_width=True)
                    
                    # Show column info
                    with st.expander("Column Information"):
                        col_info = pd.DataFrame({
                            'Column': df.columns,
                            'Data Type': df.dtypes,
                            'Null Count': df.isnull().sum(),
                            'Null %': (df.isnull().sum() / len(df) * 100).round(2)
                        })
                        st.dataframe(col_info, use_container_width=True)
                
                with col2:
                    if st.button("🤖 Analyze with AI", type="primary"):
                        with st.spinner("AI is analyzing the table..."):
                            analysis = analyze_table_with_llm(df, selected_table)
                            st.markdown("### AI Analysis Results")
                            st.markdown(analysis)
    
    with tab3:
        st.header("AI Query Assistant")
        
        if not st.session_state.tables_data:
            st.info("Please load some tables in the 'Tables Overview' tab first.")
        else:
            st.markdown("Ask questions about your data and get SQL queries generated by AI!")
            
            selected_table = st.selectbox(
                "Select a table for querying:",
                options=list(st.session_state.tables_data.keys()),
                key="query_table"
            )
            
            if selected_table:
                df = st.session_state.tables_data[selected_table]
                
                # Show table info for context
                with st.expander("Table Context"):
                    st.write(f"**Table:** {selected_table}")
                    st.write(f"**Columns:** {', '.join(df.columns)}")
                    st.write(f"**Sample Data:**")
                    st.dataframe(df.head(3), use_container_width=True)
                
                user_question = st.text_area(
                    "What would you like to know about this data?",
                    placeholder="e.g., What are the top 10 products by sales? Show me the average age by department...",
                    height=100
                )
                
                if st.button("🔍 Generate Query") and user_question:
                    with st.spinner("AI is generating SQL query..."):
                        table_info = {
                            "table_name": selected_table,
                            "columns": list(df.columns),
                            "data_types": df.dtypes.to_dict(),
                            "sample_data": df.head(3).to_dict()
                        }
                        response = generate_sql_query_with_llm(table_info, user_question)
                        
                        st.markdown("### Generated Response")
                        st.markdown(response)
                        
                        # Try to extract and execute SQL if possible
                        if "SELECT" in response.upper():
                            st.markdown("### Query Execution")
                            try:
                                # Extract SQL query (simple approach)
                                lines = response.split('\n')
                                sql_lines = [line for line in lines if 'SELECT' in line.upper() or 'FROM' in line.upper() or 'WHERE' in line.upper() or 'ORDER' in line.upper() or 'GROUP' in line.upper()]
                                if sql_lines:
                                    sql_query = ' '.join(sql_lines).strip()
                                    st.code(sql_query, language='sql')
                                    
                                    # Execute query
                                    hana = st.session_state.hana_connection
                                    result_df = hana.execute_query(sql_query)
                                    
                                    if not result_df.empty:
                                        st.markdown("### Query Results")
                                        st.dataframe(result_df, use_container_width=True)
                                    else:
                                        st.warning("Query executed but returned no results.")
                            except Exception as e:
                                st.error(f"Error executing query: {str(e)}")
    
    with tab4:
        st.header("Data Visualization")
        
        if not st.session_state.tables_data:
            st.info("Please load some tables in the 'Tables Overview' tab first.")
        else:
            selected_table = st.selectbox(
                "Select a table for visualization:",
                options=list(st.session_state.tables_data.keys()),
                key="viz_table"
            )
            
            if selected_table:
                df = st.session_state.tables_data[selected_table]
                
                st.subheader(f"Visualizations for {selected_table}")
                
                # Basic statistics
                col1, col2 = st.columns([1, 1])
                
                with col1:
                    st.markdown("#### Numeric Columns Statistics")
                    numeric_cols = df.select_dtypes(include=['number']).columns
                    if len(numeric_cols) > 0:
                        st.dataframe(df[numeric_cols].describe(), use_container_width=True)
                    else:
                        st.info("No numeric columns found.")
                
                with col2:
                    st.markdown("#### Data Quality Overview")
                    quality_data = {
                        'Column': df.columns,
                        'Null Count': df.isnull().sum(),
                        'Null %': (df.isnull().sum() / len(df) * 100).round(2)
                    }
                    quality_df = pd.DataFrame(quality_data)
                    
                    fig = px.bar(quality_df, x='Column', y='Null %', 
                               title="Missing Data Percentage by Column")
                    fig.update_xaxis(tickangle=45)
                    st.plotly_chart(fig, use_container_width=True)
                
                # Interactive visualizations
                if len(numeric_cols) > 0:
                    st.markdown("#### Interactive Visualizations")
                    
                    viz_type = st.selectbox(
                        "Select visualization type:",
                        ["Histogram", "Box Plot", "Correlation Heatmap", "Scatter Plot"]
                    )
                    
                    if viz_type == "Histogram":
                        col_to_plot = st.selectbox("Select column:", numeric_cols)
                        fig = px.histogram(df, x=col_to_plot, title=f"Distribution of {col_to_plot}")
                        st.plotly_chart(fig, use_container_width=True)
                    
                    elif viz_type == "Box Plot":
                        col_to_plot = st.selectbox("Select column:", numeric_cols)
                        fig = px.box(df, y=col_to_plot, title=f"Box Plot of {col_to_plot}")
                        st.plotly_chart(fig, use_container_width=True)
                    
                    elif viz_type == "Correlation Heatmap":
                        if len(numeric_cols) > 1:
                            corr_matrix = df[numeric_cols].corr()
                            fig = px.imshow(corr_matrix, text_auto=True, aspect="auto",
                                          title="Correlation Heatmap")
                            st.plotly_chart(fig, use_container_width=True)
                        else:
                            st.info("Need at least 2 numeric columns for correlation.")
                    
                    elif viz_type == "Scatter Plot":
                        if len(numeric_cols) >= 2:
                            col1, col2 = st.columns([1, 1])
                            with col1:
                                x_col = st.selectbox("X-axis:", numeric_cols)
                            with col2:
                                y_col = st.selectbox("Y-axis:", [col for col in numeric_cols if col != x_col])
                            
                            fig = px.scatter(df, x=x_col, y=y_col, 
                                           title=f"Scatter Plot: {x_col} vs {y_col}")
                            st.plotly_chart(fig, use_container_width=True)
                        else:
                            st.info("Need at least 2 numeric columns for scatter plot.")
    
    with tab5:
        st.header("📄 CSV to XML & HANA Storage")
        st.markdown("Carga un archivo CSV, conviértelo a XML y almacénalo en SAP HANA usando AI")
        
        # Initialize session state for CSV processing
        if 'csv_data' not in st.session_state:
            st.session_state.csv_data = None
        if 'xml_data' not in st.session_state:
            st.session_state.xml_data = None
        if 'csv_analysis' not in st.session_state:
            st.session_state.csv_analysis = None
        
        # Step 1: Upload CSV
        st.subheader("🔄 Paso 1: Cargar archivo CSV")
        uploaded_file = st.file_uploader(
            "Selecciona un archivo CSV",
            type=['csv'],
            help="Sube un archivo CSV que será analizado por AI y convertido a XML"
        )
        
        if uploaded_file is not None:
            try:
                # Read CSV file
                df = pd.read_csv(uploaded_file)
                st.session_state.csv_data = df
                
                st.success(f"✅ Archivo CSV cargado: {uploaded_file.name}")
                st.write(f"**Filas:** {len(df)} | **Columnas:** {len(df.columns)}")
                
                # Show data preview
                with st.expander("Vista previa de datos", expanded=True):
                    st.dataframe(df.head(10), use_container_width=True)
                
                # Step 2: AI Analysis
                st.subheader("🤖 Paso 2: Análisis con IA")
                
                col1, col2 = st.columns([1, 1])
                
                with col1:
                    if st.button("🔍 Analizar CSV con IA", type="primary"):
                        with st.spinner("IA analizando el archivo CSV..."):
                            analysis_result = process_csv_with_llm(df, uploaded_file.name)
                            st.session_state.csv_analysis = analysis_result
                
                with col2:
                    if st.session_state.csv_analysis:
                        st.info(f"Tabla sugerida: **{st.session_state.csv_analysis['suggested_table_name']}**")
                
                if st.session_state.csv_analysis:
                    st.markdown("### 📋 Análisis de IA")
                    st.markdown(st.session_state.csv_analysis['analysis'])
                
                # Step 3: Convert to XML
                st.subheader("🔄 Paso 3: Conversión a XML")
                
                col1, col2 = st.columns([1, 1])
                
                with col1:
                    root_element = st.text_input("Nombre del elemento raíz XML", value="data")
                    row_element = st.text_input("Nombre del elemento fila XML", value="record")
                
                with col2:
                    max_preview_rows = st.number_input("Filas a mostrar en vista previa", min_value=1, max_value=100, value=5)
                
                if st.button("🔄 Convertir a XML", type="secondary"):
                    with st.spinner("Convirtiendo CSV a XML..."):
                        xml_content = csv_to_xml(df, root_element, row_element)
                        st.session_state.xml_data = xml_content
                
                if st.session_state.xml_data:
                    st.success("✅ Conversión a XML completada")
                    
                    # Show XML preview
                    with st.expander("Vista previa XML"):
                        # Show only first few records for preview
                        preview_df = df.head(max_preview_rows)
                        preview_xml = csv_to_xml(preview_df, root_element, row_element)
                        st.code(preview_xml, language='xml')
                    
                    # Download XML
                    st.download_button(
                        label="📥 Descargar XML",
                        data=st.session_state.xml_data,
                        file_name=f"{uploaded_file.name.replace('.csv', '')}.xml",
                        mime="application/xml"
                    )
                
                # Step 4: Store in HANA
                st.subheader("🗄️ Paso 4: Almacenar en SAP HANA")
                
                col1, col2 = st.columns([1, 1])
                
                with col1:
                    # Table configuration
                    suggested_name = st.session_state.csv_analysis['suggested_table_name'] if st.session_state.csv_analysis else uploaded_file.name.replace('.csv', '').upper()
                    table_name = st.text_input("Nombre de la tabla", value=suggested_name)
                    schema_name = st.text_input("Schema (opcional)", placeholder="Dejar vacío para schema por defecto")
                
                with col2:
                    # Processing options
                    create_new_table = st.checkbox("Crear nueva tabla", value=True)
                    use_ai_schema = st.checkbox("Usar IA para generar esquema óptimo", value=True)
                
                # Show AI-generated schema preview
                if use_ai_schema and st.button("👁️ Vista previa del esquema generado por IA"):
                    with st.spinner("Generando esquema con IA..."):
                        schema_sql = generate_hana_table_schema_with_llm(df, table_name)
                        st.code(schema_sql, language='sql')
                
                # Process and store data
                if st.button("🚀 Procesar y almacenar en HANA", type="primary"):
                    try:
                        hana = st.session_state.hana_connection
                        
                        with st.spinner("Procesando y almacenando datos..."):
                            # Step 4.1: Create table if needed
                            if create_new_table:
                                if use_ai_schema:
                                    # Generate optimal schema with AI
                                    st.info("🤖 Generando esquema óptimo con IA...")
                                    schema_sql = generate_hana_table_schema_with_llm(df, table_name)
                                    st.code(schema_sql, language='sql')
                                    
                                    # Create table
                                    if create_table_in_hana(hana, schema_sql):
                                        st.success("✅ Tabla creada exitosamente")
                                    else:
                                        st.error("❌ Error al crear la tabla")
                                        st.stop()
                                else:
                                    # Use basic schema
                                    st.info("📋 Usando esquema básico...")
                            
                            # Step 4.2: Insert data
                            st.info("📤 Insertando datos en HANA...")
                            if insert_data_to_hana(hana, df, table_name, schema_name if schema_name else None):
                                st.success("✅ Datos almacenados exitosamente en HANA")
                                
                                # Show summary
                                st.balloons()
                                
                                summary_col1, summary_col2 = st.columns([1, 1])
                                
                                with summary_col1:
                                    st.metric("Filas procesadas", len(df))
                                    st.metric("Columnas", len(df.columns))
                                
                                with summary_col2:
                                    full_table_name = f"{schema_name}.{table_name}" if schema_name else table_name
                                    st.metric("Tabla creada", full_table_name)
                                    
                                    # Add to session state for analysis
                                    st.session_state.tables_data[full_table_name] = df
                                
                                # Show final AI summary
                                st.subheader("📊 Resumen del procesamiento")
                                final_prompt = f"""
                                Se ha completado exitosamente el procesamiento de un archivo CSV:
                                
                                Archivo: {uploaded_file.name}
                                Filas procesadas: {len(df)}
                                Columnas: {len(df.columns)}
                                Tabla HANA: {full_table_name}
                                
                                Proporciona un resumen final del procesamiento y sugerencias para el próximo análisis de estos datos.
                                """
                                
                                with st.spinner("Generando resumen final..."):
                                    final_summary = ask_llm_simple(final_prompt)
                                    st.info(final_summary)
                            else:
                                st.error("❌ Error al insertar datos en HANA")
                    
                    except Exception as e:
                        st.error(f"❌ Error durante el procesamiento: {str(e)}")
                
            except Exception as e:
                st.error(f"Error al procesar el archivo CSV: {str(e)}")
        
        else:
            st.info("👆 Carga un archivo CSV para comenzar el procesamiento")
            
            # Show example of what the process does
            with st.expander("ℹ️ ¿Cómo funciona este proceso?"):
                st.markdown("""
                ### Proceso automático CSV → XML → HANA:
                
                1. **📤 Carga de CSV**: Sube tu archivo CSV
                2. **🤖 Análisis con IA**: El LLM analiza la estructura y calidad de los datos
                3. **🔄 Conversión a XML**: Los datos se convierten a formato XML estructurado
                4. **🗄️ Almacenamiento en HANA**: 
                   - El LLM genera un esquema óptimo de tabla HANA
                   - Se crea la tabla automáticamente
                   - Los datos se insertan en la base de datos
                
                ### Ventajas:
                - ✅ Procesamiento completamente automatizado
                - ✅ Esquemas optimizados por IA
                - ✅ Análisis inteligente de tipos de datos
                - ✅ Conversión XML para intercambio de datos
                - ✅ Integración directa con SAP HANA
                """)

if __name__ == "__main__":
    main()
