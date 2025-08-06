# Financial Transaction Deduplicator

An AI-assisted tool for consolidating and deduplicating financial transaction records from multiple CSV sources.

## Features

- **Smart File Ingestion**: Automatic encoding detection and CSV format handling
- **Column Standardization**: Maps various bank/credit card export formats to standard schema
- **AI-Powered Deduplication**: Uses Anthropic Claude or OpenAI GPT for intelligent duplicate detection
- **Payee Consolidation**: Handles name variations (e.g., "ATT" vs "AT&T Mobile")
- **Category Management**: Two-level category system with learning capabilities
- **Credit Card Reconciliation**: Prevents double-counting of credit card payments vs individual transactions
- **Human Validation**: Interactive Streamlit UI for reviewing AI suggestions
- **Incremental Processing**: Add new files to existing master dataset

## Project Structure

```
financial_deduplicator/
├── config/              # Configuration files
├── data/               # Data storage (master file, uploads, backups)
├── modules/            # Core processing modules
├── tests/              # Unit tests
├── utils/              # Utility functions
└── streamlit_app.py    # Web interface
```

## Setup

1. **Clone and setup the project:**
   ```bash
   git clone <repository-url>
   cd financial_deduplicator
   pip install -e .
   ```

2. **Configure environment:**
   ```bash
   cp .env.example .env
   # Edit .env to add your API keys
   ```

3. **Test the installation:**
   ```bash
   python test_runner.py
   ```

4. **Run the application:**
   ```bash
   streamlit run streamlit_app.py
   ```

## Development Status

### ✅ Completed Modules
- **file_ingestion.py**: CSV reading with encoding detection and validation
- **Configuration**: Column mappings and category definitions
- **Testing Framework**: Unit tests and test runner
- **Utilities**: Logging, helpers, and common functions

### 🔄 In Development
- **schema_normalizer.py**: Column standardization (NEXT)
- **amount_normalizer.py**: Amount field consolidation
- **payee_consolidator.py**: Name matching and cleaning
- **category_manager.py**: Category assignment logic
- **ai_assistant.py**: API integration
- **deduplication_engine.py**: Core duplicate detection
- **data_manager.py**: Master file operations
- **streamlit_app.py**: User interface

## Usage

### Basic Workflow
1. Upload CSV files through the Streamlit interface
2. Review column mappings and data preview
3. AI analyzes for potential duplicates and suggests categories
4. Human validation of AI suggestions
5. Approved records added to master dataset
6. Export consolidated data

### Supported CSV Formats
- Various date formats (MM/DD/YYYY, YYYY-MM-DD, etc.)
- Single amount column or separate debit/credit columns
- Different column names (automatically mapped)
- Multiple encodings (UTF-8, Latin-1, etc.)

## API Requirements

You'll need API keys for either:
- **Anthropic Claude** (recommended): For advanced reasoning and deduplication
- **OpenAI GPT**: Alternative AI provider

Add these to your `.env` file.

## Testing

Run individual module tests:
```bash
python test_runner.py
```

Run full test suite:
```bash
pytest tests/ -v
```

## Contributing

1. Each module is developed and tested independently
2. Use the test runner to validate before integration
3. Keep the Streamlit UI lightweight - core logic stays in modules
4. Follow the modular architecture pattern

## License

MIT License - see LICENSE file for details