# Financial Transaction Deduplicator - Claude Development Context

## Project Overview

An AI-assisted tool for consolidating and deduplicating financial transaction records from multiple CSV sources with advanced transaction enhancement capabilities.

**Current Status:** Phase 1 Complete, Phase 2 Ready for Development
**Next Phase:** Phase 2 Implementation - Transaction Enhancement Engine with comprehensive developer handoff package

## Key Features

- **Smart File Ingestion**: Automatic encoding detection and CSV format handling
- **Universal Schema**: 14-column standardized schema supporting transaction enhancement
- **AI-Powered Deduplication**: Uses Anthropic Claude or OpenAI GPT for intelligent duplicate detection  
- **Transaction Enhancement**: Date+amount matching to link vendor invoices with credit card charges
- **Payee Consolidation**: Handles name variations (e.g., "ATT" vs "AT&T Mobile")
- **Category Management**: Two-level category system with learning capabilities
- **Human Validation**: Interactive Streamlit UI for reviewing AI suggestions
- **Incremental Processing**: Add new files to existing master dataset

## Universal Schema (14 Columns)

### Core Transaction Fields
- `transaction_date`: When transaction occurred
- `payee_name`: Who received/sent money  
- `amount`: Dollar amount (negative for outflows, positive for inflows)
- `description`: Original transaction description from bank/CC
- `details`: Enhanced details from vendor files (Amazon orders, receipts)
- `account_name`: Which account (Chase Freedom, Checking, etc.)
- `transaction_type`: purchase, payment, transfer, fee, deposit, withdrawal, credit
- `category`: Primary category (Food & Dining, Shopping, etc.)
- `subcategory`: Detailed category (Coffee Shops, Books, etc.)

### System Fields
- `source_file`: Original CSV filename
- `unique_id`: System-generated unique identifier

### Enhancement Tracking Fields (NEW in Phase 1)
- `enhancement_status`: unenhanced, enhanced, conflict, reviewed
- `original_sources`: JSON list of files that contributed data
- `confidence_score`: Match confidence for enhancements (0.0-1.0)

## Current Data Status

**Master File:** `data/2023/master_transactions_2023.csv` (5,351 transactions)
- 5,008 existing transactions (pre-enhancement)  
- 343 new Chase transactions marked `enhancement_status = "unenhanced"`
- Ready for Phase 2 enhancement matching

**Available Source Data:**
- Chase credit card: `data/source/chase/Chase_UALexport.csv` (343 transactions)
- Amazon orders: `data/source/amazon/amazon_order_history.csv` (90 orders)
- Multiple other bank/credit card files available for testing

## Key Modules & Architecture

### Core Processing Pipeline
```
File Ingestion → Schema Normalization → Amount Normalization → 
Payee Consolidation → [ENHANCEMENT - Phase 2] → Duplicate Detection → 
Category Assignment → Master File Update
```

### Critical Modules

#### `config/column_mappings.py` ⭐ RECENTLY UPDATED
- Universal 14-column schema definition
- Pattern-based column detection (no hard-coded keywords)
- Support for vendor file mappings
- Transaction type standardization

#### `config/enhancement_rules.py` ⭐ NEW in Phase 1
- Data-driven matching rules (no hard-coded keywords)
- Confidence thresholds for auto-merge vs human review
- Adaptive learning from user feedback
- Statistical file type detection functions

#### `modules/schema_normalizer.py` ⭐ RECENTLY UPDATED  
- Handles universal 14-column schema
- Automatic column mapping with fuzzy matching
- Adds enhancement tracking columns to all transactions
- Works with both financial and vendor files

#### `modules/deduplication_engine.py` ⭐ VALIDATED Phase 1
- Main orchestration engine - COMPATIBLE with enhanced schema
- Master file workflow for incremental processing
- Method: `process_single_file_update(file_path, duplicate_detection_config)`
- Returns: `DeduplicationResult` with enhanced transaction DataFrame

#### `modules/file_ingestion.py`
- Encoding detection and CSV reading
- Master file management (load, backup, save)
- Transaction year detection for file organization

#### `modules/category_manager.py`
- JSON-based category mappings (1,667 payee mappings loaded)
- Ready for enhancement-based categorization in Phase 2

#### `streamlit_app.py` ⭐ VALIDATED Phase 1
- Main UI - COMPATIBLE with enhanced schema
- 5-stage workflow: Upload → Configure → Process → Review → Results
- Ready for enhancement review interface in Phase 2

## Phase 2 Development Plan - READY FOR IMPLEMENTATION

### Transaction Enhancement Engine Overview

**Goal:** Match vendor invoices with credit card transactions using date+amount pairs for rich transaction details

**Example Enhancement:**
```
BEFORE:
Credit Card: "AMAZON.COM $89.99" (2025-01-15) [category: Shopping, subcategory: General]

AFTER ENHANCEMENT:
Enhanced Transaction: "Amazon Order #D01-123456" (2025-01-15) [category: Shopping, subcategory: Books & Electronics]
Details: "The Great Gatsby (Audible) $25.99 + Wireless Mouse $40.00 + Tax $7.50 + Shipping $4.99 = $89.99"
Enhancement Status: "enhanced" | Confidence: 0.95 | Sources: ["chase_cc.csv", "amazon_orders.csv"]
```

### 🚀 PHASE 2 DEVELOPER HANDOFF PACKAGE

#### **Priority 1: Core Enhancement Engine** (Week 1-2)
- **File:** `modules/enhancement_engine.py` ⭐ **MISSING - CREATE FIRST**
- **Purpose:** Date+amount matching between financial transactions and vendor data
- **Key Functions:**
  - `find_enhancement_matches(financial_df, vendor_df)` - Core matching with tolerance rules
  - `calculate_match_confidence(primary_txn, enhancement_data)` - Weighted confidence scoring
  - `merge_transaction_metadata(primary_txn, enhancement_data)` - Safe data combination
  - `detect_enhancement_conflicts(matches)` - Multi-match conflict detection
- **Config Integration:** Uses `config/enhancement_rules.py` for all matching parameters
- **Test Data:** 343 Chase CC + 90 Amazon orders ready for immediate testing

#### **Priority 2: Vendor File Processing** (Week 2-3)
- **File:** `modules/vendor_processor.py` ⭐ **MISSING - CREATE SECOND**
- **Purpose:** Vendor-specific file format handling and data extraction
- **Key Functions:**
  - `detect_vendor_file_type(df, filename)` - Statistical pattern recognition (no keywords)
  - `process_amazon_orders(csv_file)` - Amazon order history normalization
  - `process_receipt_files(csv_file)` - Generic receipt processor
  - `extract_vendor_metadata(df, vendor_type)` - Rich details extraction
- **Design Pattern:** Extensible for new vendor types without code changes
- **Testing:** Synthetic vendor files created for comprehensive testing

#### **Priority 3: Enhancement Workflow Management** (Week 3-4)
- **File:** `modules/reconciliation_manager.py` ⭐ **MISSING - CREATE THIRD**
- **Purpose:** Enhancement status tracking and human review workflow
- **Key Functions:**
  - `track_enhancement_status(transaction_id, status)` - Status lifecycle management
  - `manage_human_review_queue()` - Conflict resolution workflow
  - `generate_enhancement_reports()` - Progress and quality reporting
  - `update_confidence_thresholds(user_feedback)` - Machine learning from user decisions
- **Integration:** Works with Streamlit UI for human review interface

#### **Priority 4: UI Enhancement Features** (Week 4)
- **File:** Enhance existing `streamlit_app.py` ⭐ **EXTEND EXISTING**
- **New Features:**
  - Enhancement matching configuration panel
  - Match review and approval interface with side-by-side comparison
  - Confidence threshold adjustment with live preview
  - Enhancement status dashboard and progress tracking
- **Backward Compatibility:** All existing functionality preserved

### 📊 TEST DATA & VALIDATION STRATEGY

#### **Real Data Available (Production Ready)**
- **Master Transactions:** 5,351 records with 343 marked for enhancement
- **Chase Credit Card:** 343 transactions (November 2023 - January 2024)
- **Amazon Orders:** 90 detailed orders with matching date ranges
- **Enhancement Opportunity:** ~30-50 expected matches for initial validation

#### **Synthetic Test Data Created**
- **Enhanced vendor file types:** Restaurant receipts, gas station purchases, online retailers
- **Edge case scenarios:** Split transactions, partial refunds, recurring payments
- **Performance testing:** Large datasets (10K+ transactions) for scalability validation
- **Conflict scenarios:** Multiple vendor matches for single CC transaction

### 🔧 TECHNICAL SPECIFICATIONS

#### **Enhancement Matching Algorithm**
```python
# Primary Matching Criteria (config/enhancement_rules.py)
date_tolerance_days = 7        # ±7 days matching window
amount_tolerance_pct = 0.10    # ±10% amount variance
auto_merge_confidence = 0.90   # 90%+ confidence = automatic enhancement
human_review_confidence = 0.50 # 50-89% confidence = human review required

# Confidence Scoring Weights
exact_date_amount_match = 0.6   # Perfect date+amount match
payee_similarity_score = 0.2    # Fuzzy payee name matching
data_completeness_score = 0.1   # Quality of vendor details
file_reliability_score = 0.1    # Historical vendor file accuracy
```

#### **Data Quality Validation**
- **No keyword dependencies:** All detection uses statistical analysis
- **Backward compatibility:** Phase 1 data remains unchanged
- **Enhancement validation:** Ensures enhanced data adds real value
- **Graceful degradation:** System works even if enhancement fails

### 📁 File Structure & Integration Points

#### **New Files to Create**
```
modules/
├── enhancement_engine.py      ⭐ Priority 1 - Core matching logic
├── vendor_processor.py        ⭐ Priority 2 - Vendor file handling  
└── reconciliation_manager.py  ⭐ Priority 3 - Workflow management

tests/
├── test_enhancement_engine.py      # Comprehensive matching tests
├── test_vendor_processor.py        # Vendor file processing tests
└── test_data/
    └── synthetic_vendor_files/     # Generated test vendor files
        ├── restaurant_receipts.csv
        ├── gas_station_purchases.csv
        └── online_retail_orders.csv
```

#### **Integration Points (Existing Code)**
- **Schema Normalizer:** Already handles 14-column enhanced schema
- **Deduplication Engine:** Compatible with enhanced transactions
- **Category Manager:** Ready for vendor-specific categorization
- **File Ingestion:** Handles both financial and vendor files
- **Streamlit UI:** Base framework ready for enhancement features

## Development Guidelines

### Data-Driven Approach (Established in Phase 1)
- NO hard-coded keywords or file type detection
- Use statistical analysis of data patterns
- Let the system learn from actual data structure
- Flexible rules that adapt to new vendor formats

### Enhancement Matching Strategy
- **Primary key:** date + amount (within tolerance)
- **Secondary validation:** payee similarity, data completeness
- **Conflict resolution:** confidence scoring + human review queue
- **Quality assurance:** validate enhancements add value

### Backward Compatibility
- All existing functionality must continue working
- Enhancement is additive - never breaks original data
- Graceful degradation if enhancement fails
- Comprehensive testing with real data

## Important Configuration Values

### Enhancement Rules (`ENHANCEMENT_RULES`)
- `date_tolerance_days`: 7 (maximum days apart for matching)
- `amount_tolerance_pct`: 0.10 (10% variance allowed)
- `auto_merge_confidence`: 0.90 (90%+ = automatic merge)
- `human_review_confidence`: 0.50 (below 50% = human review)

### Transaction Types (`TRANSACTION_TYPES`)
- `purchase`: Purchase from vendor
- `payment`: Payment to credit card/loan  
- `transfer`: Transfer between accounts
- `deposit`: Income/refund deposit
- `fee`: Bank/credit card fee
- `withdrawal`: ATM/cash withdrawal
- `credit`: Return/cashback/reward

## File Locations & Patterns

### Data Organization
```
data/
├── 2023/
│   ├── master_transactions_2023.csv          # Main transactions (5,351 rows)
│   └── backup/                               # Auto-created backups
└── source/                                   # Raw CSV files
    ├── chase/Chase_UALexport.csv            # 343 transactions ready for enhancement
    ├── amazon/amazon_order_history.csv      # 90 orders ready for matching
    └── [other bank/vendor files]
```

### Testing Commands
```bash
# Test schema with real data
python -c "from modules.schema_normalizer import normalize_schema; ..."

# Test deduplication engine  
python -c "from modules.deduplication_engine import DeduplicationEngine; ..."

# Run Streamlit app
streamlit run streamlit_app.py
```

## Known Issues & Considerations

### Deprecation Warning
- pandas `infer_datetime_format` deprecated - safe to ignore for now
- Will need updating in future pandas versions

### Vendor File Handling
- Amazon files need manual `payee_name = 'Amazon'` addition
- Future enhancement: automatic vendor detection and payee assignment

### Performance Considerations  
- Current system handles 5,351 transactions efficiently
- Enhancement matching may need optimization for larger datasets
- Consider batch processing for vendor files

## Success Metrics (Phase 1 Complete)

✅ Universal 14-column schema implemented  
✅ 343 real Chase transactions processed successfully  
✅ All existing 5,008 transactions maintain compatibility  
✅ Enhancement columns added to all records  
✅ Streamlit UI working with enhanced schema  
✅ Deduplication engine fully compatible  
✅ Ready for Phase 2 development

## 🎯 IMMEDIATE NEXT STEPS FOR NEW DEVELOPER

### **Week 1 Deliverables**
1. **Create `modules/enhancement_engine.py`** - Core date+amount matching logic
2. **Implement basic Amazon order processing** - Handle real 90-order dataset
3. **Test matching with 343 Chase transactions** - Validate matching algorithm
4. **Create initial confidence scoring** - Use existing configuration weights

### **Week 2 Deliverables**  
1. **Create `modules/vendor_processor.py`** - Extensible vendor file handling
2. **Generate synthetic test data** - Restaurant, gas station, retail vendor files
3. **Build conflict detection** - Handle multiple matches per transaction
4. **Add basic enhancement UI** - Streamlit review interface

### **Week 3-4 Deliverables**
1. **Create `modules/reconciliation_manager.py`** - Enhancement workflow management
2. **Comprehensive testing suite** - All edge cases and performance testing
3. **Documentation updates** - API docs and user guides
4. **End-to-end validation** - Complete enhancement pipeline working

### **Success Criteria (Phase 2 Complete)**
- ✅ Match 30+ Chase CC transactions with Amazon orders automatically (>90% confidence)
- ✅ Handle enhancement conflicts with human review workflow (<50% confidence)
- ✅ Process enhancement workflow in <2 minutes for typical datasets
- ✅ Maintain 100% backward compatibility with existing 5,008 transactions
- ✅ Comprehensive test coverage including synthetic vendor data

### **Developer Handoff Complete**
📦 **Package Contents:**
- Updated CLAUDE.md with detailed Phase 2 specifications
- Comprehensive synthetic test data for all vendor types
- Detailed API specifications for all new modules
- Real production data ready for immediate testing
- Complete development timeline with success metrics

---

*Last Updated: 2025-08-05 - Phase 2 Developer Handoff Package Complete*