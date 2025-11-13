# SAP HANA Data Analysis with AI

A powerful Streamlit application that enables CSV to XML conversion and SAP HANA database integration with AI-powered analysis using Large Language Models (LLM).

## 🚀 Features

- **AI-Powered Data Analysis**: Analyze your data using GPT-4 via SAP AI Core proxy
- **CSV to XML Conversion**: Convert CSV files to structured XML format
- **SAP HANA Integration**: Seamlessly store and retrieve data from SAP HANA database
- **Intelligent Schema Generation**: AI automatically generates optimal HANA table schemas
- **Interactive Data Visualization**: Create charts and visualizations with Plotly
- **SQL Query Assistant**: Generate SQL queries using natural language
- **Multi-language Support**: Interface available in Spanish and English

## 📋 Prerequisites

### System Requirements
- Python 3.8 or higher
- SAP HANA database access
- SAP AI Core proxy access (for LLM functionality)

### Required SAP Components
- SAP HANA Database (on-premise or cloud)
- SAP AI Core with GenAI Hub proxy
- Valid SAP credentials and connectivity

## 🛠️ Installation

1. **Clone the repository**
```bash
git clone <repository-url>
cd HANA_Agent_TRX
```

2. **Install dependencies**
```bash
pip install -r requirements.txt
```

3. **Configure environment variables**
Create a `.env` file in the root directory based on `env.sample`:

```bash
cp env.sample .env
```

## ⚙️ Configuration

### SAP HANA Database Configuration

Edit the `.env` file with your SAP HANA connection details:

```env
# SAP HANA Database Configuration
HANA_ADDRESS=your-hana-server.domain.com
HANA_PORT=443
HANA_USER=your-username
HANA_PASSWORD=your-password
HANA_ENCRYPT=True
```

### Configuration Parameters

| Parameter | Description | Example |
|-----------|-------------|---------|
| `HANA_ADDRESS` | HANA server hostname or IP address | `hana-server.company.com` |
| `HANA_PORT` | HANA database port (usually 443 for HTTPS) | `443` |
| `HANA_USER` | Database username | `DBUSER` |
| `HANA_PASSWORD` | Database password | `SecurePassword123!` |
| `HANA_ENCRYPT` | Enable SSL/TLS encryption | `True` |

### SAP AI Core Configuration

The application uses SAP's GenAI Hub proxy. Ensure you have:
- Valid SAP AI Core subscription
- Proper authentication setup
- Access to GPT-4 model through the proxy

## 🏃‍♂️ Running the Application

1. **Start the Streamlit application**
```bash
streamlit run app.py
```

2. **Access the application**
Open your web browser and navigate to:
- Local: http://localhost:8501
- Network: http://your-ip:8501

## 📖 User Guide

### 1. Database Connection
1. Click **"Connect to HANA"** in the sidebar
2. Wait for successful connection confirmation
3. The connection status will show green when successful

### 2. Tables Overview
- Browse existing tables in your HANA database
- Filter tables by schema
- Load selected tables for analysis
- Set row limits to optimize performance

### 3. AI-Powered Table Analysis
- Select a loaded table
- Click **"Analyze with AI"** to get intelligent insights
- View AI-generated analysis including:
  - Data content summary
  - Data quality assessment
  - Business use cases
  - Recommended next steps

### 4. AI Query Assistant
- Select a table for querying
- Ask questions in natural language
- Get AI-generated SQL queries
- Execute queries directly in the interface

### 5. Data Visualization
- Create interactive charts and graphs
- Generate correlation heatmaps
- Visualize data distributions
- Export visualizations

### 6. CSV to XML & HANA (Main Feature)

#### Step 1: Upload CSV File
- Click **"Select CSV file"**
- Upload your CSV file
- Preview the data structure

#### Step 2: AI Analysis
- Click **"Analyze CSV with AI"**
- Get intelligent recommendations for:
  - Suggested table name
  - Data quality assessment
  - Optimal XML structure
  - Data cleaning suggestions

#### Step 3: Convert to XML
- Configure XML element names
- Set preview row limits
- Click **"Convert to XML"**
- Download the generated XML file

#### Step 4: Store in SAP HANA
- Configure table name and schema
- Choose creation options:
  - ✅ **Create new table**: Automatically create the table
  - ✅ **Use AI for optimal schema**: Generate optimized table structure
- Click **"Process and store in HANA"**
- Monitor the automated process:
  1. AI schema generation
  2. Table creation
  3. Data insertion
  4. Success confirmation

## 🏗️ Architecture

### Components

1. **Frontend (Streamlit)**
   - Multi-tab interface
   - File upload capabilities
   - Interactive data visualization
   - Real-time progress indicators

2. **Backend (Python)**
   - SAP HANA connectivity (`hana.py`)
   - XML processing utilities
   - LLM integration
   - Data transformation pipeline

3. **AI Integration**
   - SAP AI Core proxy client
   - GPT-4 model access
   - Natural language processing
   - Intelligent schema generation

4. **Database Layer**
   - SQLAlchemy ORM
   - SAP HANA-specific drivers
   - Connection pooling
   - Transaction management

### Data Flow

```
CSV File → AI Analysis → XML Conversion → Schema Generation → HANA Storage
    ↓           ↓             ↓              ↓               ↓
  Upload    Intelligence   Structure    Optimization    Persistence
```

## 🔧 Advanced Configuration

### Custom Schema Generation

The AI can generate optimized HANA table schemas based on:
- Data types analysis
- String length optimization
- Primary key suggestions
- NULL constraint recommendations
- Column naming conventions

### Performance Optimization

- **Row Limits**: Set appropriate limits for large datasets
- **Connection Pooling**: Managed automatically by SQLAlchemy
- **Batch Processing**: Data insertion uses batch operations
- **Memory Management**: Streaming for large XML files

## 🚨 Troubleshooting

### Common Issues

1. **Connection Failed**
   - Verify HANA server accessibility
   - Check credentials in `.env` file
   - Ensure network connectivity
   - Validate SSL/TLS settings

2. **AI Analysis Not Working**
   - Confirm SAP AI Core proxy access
   - Check authentication tokens
   - Verify model availability

3. **CSV Upload Issues**
   - Ensure file is valid CSV format
   - Check file size limits
   - Verify column headers

4. **Table Creation Errors**
   - Check user permissions in HANA
   - Verify schema exists (if specified)
   - Review generated SQL syntax

### Debug Mode

Enable debug logging by setting:
```python
logging.basicConfig(level=logging.DEBUG)
```

## 📚 Dependencies

### Core Libraries
- `streamlit`: Web application framework
- `pandas`: Data manipulation and analysis
- `sqlalchemy`: Database ORM
- `plotly`: Interactive visualizations
- `python-dotenv`: Environment variable management

### SAP-Specific Libraries
- `hdbcli`: SAP HANA database client
- `sqlalchemy-hana`: HANA SQLAlchemy dialect
- `sap-ai-sdk-gen`: SAP AI Core SDK
- `langchain`: LLM integration framework

### XML Processing
- `xml.etree.ElementTree`: XML parsing and generation
- `xml.dom.minidom`: Pretty-printing XML

## 🔐 Security Considerations

- Store credentials securely in `.env` file
- Use SSL/TLS encryption for database connections
- Implement proper access controls in HANA
- Validate all user inputs
- Sanitize SQL queries

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## 📞 Support

For issues and questions:
- Create an issue in the GitHub repository
- Check the troubleshooting section
- Review SAP HANA documentation
- Consult SAP AI Core documentation

## 🔄 Version History

- **v1.0.0**: Initial release with CSV to XML to HANA functionality
- AI-powered analysis and schema generation
- Multi-tab interface with visualization capabilities
- Full SAP HANA integration

---

**Built with ❤️ using Streamlit, SAP HANA, and AI**
