import os
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
import logging
from typing import List, Dict, Optional
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class HANAConnection:
    """
    Class to handle SAP HANA connections and DataFrame operations
    """
    
    def __init__(self):
        """
        Initialize connection with credentials from .env file
        """
        load_dotenv()
        
        self.address = os.getenv('HANA_ADDRESS')
        self.port = os.getenv('HANA_PORT')
        self.user = os.getenv('HANA_USER')
        self.password = os.getenv('HANA_PASSWORD')
        self.encrypt = os.getenv('HANA_ENCRYPT', 'True').lower() == 'true'
        
        self.engine = None
        self.connection = None
        
        # Validate credentials
        if not all([self.address, self.port, self.user, self.password]):
            raise ValueError("HANA credentials missing in .env file")
    
    def connect(self):
        """
        Establish connection to HANA database
        """
        try:
            # Validate that all credentials are available
            logger.info(f"Attempting to connect to HANA: {self.address}:{self.port}")
            logger.info(f"User: {self.user}")
            logger.info(f"Encrypt: {self.encrypt}")
            
            # Create connection string for SAP HANA
            connection_string = (
                f"hana://{self.user}:{self.password}@{self.address}:{self.port}"
                f"?encrypt={'true' if self.encrypt else 'false'}"
            )
            
            logger.info("Creating SQLAlchemy engine...")
            self.engine = create_engine(connection_string, echo=False)
            
            logger.info("Establishing connection...")
            self.connection = self.engine.connect()
            
            # Test connection with a simple query
            logger.info("Testing connection with test query...")
            test_result = self.connection.execute(text("SELECT 1 FROM DUMMY"))
            test_value = test_result.fetchone()[0]
            
            if test_value == 1:
                logger.info("✅ Successful connection to SAP HANA")
                return True
            else:
                logger.error("❌ Test query did not return expected value")
                return False
            
        except SQLAlchemyError as e:
            logger.error(f"❌ SQLAlchemy error connecting to HANA: {e}")
            logger.error(f"Error type: {type(e).__name__}")
            return False
        except Exception as e:
            logger.error(f"❌ Unexpected error connecting: {e}")
            logger.error(f"Error type: {type(e).__name__}")
            return False
    
    def disconnect(self):
        """
        Close database connection
        """
        try:
            if self.connection:
                self.connection.close()
            if self.engine:
                self.engine.dispose()
            logger.info("Connection closed successfully")
        except Exception as e:
            logger.error(f"Error closing connection: {e}")
    
    def get_tables(self, schema: Optional[str] = None) -> List[Dict]:
        """
        Get list of available tables in the database
        
        Args:
            schema (str, optional): Specific schema to query
            
        Returns:
            List[Dict]: List of dictionaries with table information
        """
        if not self.connection:
            logger.error("No active connection")
            return []
        
        try:
            # Query to get tables
            if schema:
                query = text("""
                    SELECT SCHEMA_NAME, TABLE_NAME, TABLE_TYPE
                    FROM SYS.TABLES 
                    WHERE SCHEMA_NAME = :schema
                    ORDER BY SCHEMA_NAME, TABLE_NAME
                """)
                result = self.connection.execute(query, {"schema": schema})
            else:
                query = text("""
                    SELECT SCHEMA_NAME, TABLE_NAME, TABLE_TYPE
                    FROM SYS.TABLES 
                    WHERE SCHEMA_NAME NOT LIKE 'SYS%' 
                    AND SCHEMA_NAME NOT LIKE '_SYS_%'
                    ORDER BY SCHEMA_NAME, TABLE_NAME
                """)
                result = self.connection.execute(query)
            
            tables = []
            for row in result:
                tables.append({
                    'schema': row[0],
                    'table_name': row[1],
                    'table_type': row[2],
                    'record_count': None  # Can be obtained with COUNT(*) if needed
                })
            
            logger.info(f"Found {len(tables)} tables")
            return tables
            
        except SQLAlchemyError as e:
            logger.error(f"Error getting tables: {e}")
            return []
    
    def get_table_info(self, table_name: str, schema: Optional[str] = None) -> Dict:
        """
        Get detailed information about a specific table
        
        Args:
            table_name (str): Table name
            schema (str, optional): Table schema
            
        Returns:
            Dict: Table information including columns
        """
        if not self.connection:
            logger.error("No active connection")
            return {}
        
        try:
            # Query to get column information
            if schema:
                query = text("""
                    SELECT COLUMN_NAME, DATA_TYPE_NAME, LENGTH, IS_NULLABLE, DEFAULT_VALUE
                    FROM SYS.TABLE_COLUMNS 
                    WHERE TABLE_NAME = :table_name AND SCHEMA_NAME = :schema
                    ORDER BY POSITION
                """)
                result = self.connection.execute(query, {"table_name": table_name, "schema": schema})
            else:
                query = text("""
                    SELECT COLUMN_NAME, DATA_TYPE_NAME, LENGTH, IS_NULLABLE, DEFAULT_VALUE
                    FROM SYS.TABLE_COLUMNS 
                    WHERE TABLE_NAME = :table_name
                    ORDER BY POSITION
                """)
                result = self.connection.execute(query, {"table_name": table_name})
            
            columns = []
            for row in result:
                columns.append({
                    'column_name': row[0],
                    'data_type': row[1],
                    'length': row[2],
                    'is_nullable': row[3],
                    'default_value': row[4]
                })
            
            return {
                'table_name': table_name,
                'schema': schema,
                'columns': columns
            }
            
        except SQLAlchemyError as e:
            logger.error(f"Error getting table information: {e}")
            return {}
    
    def load_table_to_dataframe(self, table_name: str, schema: Optional[str] = None, 
                               limit: Optional[int] = None) -> pd.DataFrame:
        """
        Load a complete table into a pandas DataFrame
        
        Args:
            table_name (str): Table name
            schema (str, optional): Table schema
            limit (int, optional): Row limit to load
            
        Returns:
            pd.DataFrame: DataFrame with table data
        """
        if not self.connection:
            logger.error("No active connection")
            return pd.DataFrame()
        
        try:
            # Build query
            if schema:
                table_full_name = f'"{schema}"."{table_name}"'
            else:
                table_full_name = f'"{table_name}"'
            
            query = f"SELECT * FROM {table_full_name}"
            if limit:
                query += f" LIMIT {limit}"
            
            # Load data into DataFrame
            df = pd.read_sql(query, self.connection)
            logger.info(f"Table {table_name} loaded: {len(df)} rows, {len(df.columns)} columns")
            
            return df
            
        except SQLAlchemyError as e:
            logger.error(f"Error loading table {table_name}: {e}")
            return pd.DataFrame()
        except Exception as e:
            logger.error(f"Unexpected error loading table: {e}")
            return pd.DataFrame()
    
    def execute_query(self, query: str) -> pd.DataFrame:
        """
        Execute a custom query and return a DataFrame
        
        Args:
            query (str): SQL query to execute
            
        Returns:
            pd.DataFrame: Query result
        """
        if not self.connection:
            logger.error("No active connection")
            return pd.DataFrame()
        
        try:
            df = pd.read_sql(query, self.connection)
            logger.info(f"Query executed: {len(df)} rows returned")
            return df
            
        except SQLAlchemyError as e:
            logger.error(f"Error executing query: {e}")
            return pd.DataFrame()
    
    def load_all_tables(self, schema: Optional[str] = None, limit: Optional[int] = 1000) -> Dict[str, pd.DataFrame]:
        """
        Load all available tables into DataFrames
        
        Args:
            schema (str, optional): Specific schema
            limit (int, optional): Row limit per table
            
        Returns:
            Dict[str, pd.DataFrame]: Dictionary with table name as key and DataFrame as value
        """
        tables_info = self.get_tables(schema)
        dataframes = {}
        
        for table_info in tables_info:
            table_name = table_info['table_name']
            table_schema = table_info['schema']
            
            try:
                df = self.load_table_to_dataframe(table_name, table_schema, limit)
                if not df.empty:
                    key = f"{table_schema}.{table_name}" if table_schema else table_name
                    dataframes[key] = df
                    
            except Exception as e:
                logger.warning(f"Could not load table {table_name}: {e}")
                continue
        
        logger.info(f"Loaded {len(dataframes)} tables into DataFrames")
        return dataframes


def main():
    """
    Main function to test connection and functionality
    """
    hana = HANAConnection()
    
    try:
        # Connect
        if hana.connect():
            print("✅ Successful connection to SAP HANA")
            
            # Get table list
            print("\n📋 Getting table list...")
            tables = hana.get_tables()
            
            if tables:
                print(f"Found {len(tables)} tables:")
                for table in tables[:10]:  # Show only first 10
                    print(f"  - {table['schema']}.{table['table_name']} (type: {table['table_type']})")
                
                if len(tables) > 10:
                    print(f"  ... and {len(tables) - 10} more tables")
                
                # Load some tables as example
                print("\n📊 Loading tables into DataFrames...")
                dataframes = hana.load_all_tables(limit=100)  # Limit to 100 rows per table
                
                print(f"Loaded {len(dataframes)} DataFrames:")
                for name, df in dataframes.items():
                    print(f"  - {name}: {len(df)} rows x {len(df.columns)} columns")
                
            else:
                print("No tables found")
        
        else:
            print("❌ Error connecting to SAP HANA")
    
    finally:
        hana.disconnect()


if __name__ == "__main__":
    main()
