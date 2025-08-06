# Phase 2 API Specifications
# Transaction Enhancement Engine Modules

**Project:** AI Financial Transaction Deduplicator  
**Phase:** 2 - Transaction Enhancement Engine  
**Document Type:** Technical API Specifications  
**Version:** 1.0  
**Date:** August 5, 2025  

---

## 📋 Module Overview

This document provides complete API specifications for the three new modules required for Phase 2 implementation:

1. **`modules/enhancement_engine.py`** - Core date+amount matching logic
2. **`modules/vendor_processor.py`** - Vendor file processing and normalization  
3. **`modules/reconciliation_manager.py`** - Enhancement workflow and status management

---

## 🔧 Module 1: Enhancement Engine (`modules/enhancement_engine.py`)

### Purpose
Core enhancement matching logic that identifies potential matches between credit card transactions and vendor data using date+amount matching with configurable tolerances.

### Dependencies
```python
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Union
from dataclasses import dataclass
from fuzzywuzzy import fuzz
import logging

from config.enhancement_rules import ENHANCEMENT_RULES, MATCHING_STRATEGY
from utils.helpers import generate_unique_id
```

### Data Classes

#### `EnhancementMatch`
```python
@dataclass
class EnhancementMatch:
    """Represents a potential match between financial and vendor transaction"""
    
    financial_transaction_id: str
    vendor_transaction_id: str
    confidence_score: float
    match_details: Dict[str, Union[str, float, bool]]
    enhancement_data: Dict[str, any]
    conflict_indicators: List[str]
    
    # Matching criteria scores
    date_score: float          # 0.0-1.0 based on date proximity
    amount_score: float        # 0.0-1.0 based on amount similarity  
    payee_score: float         # 0.0-1.0 based on payee name similarity
    completeness_score: float  # 0.0-1.0 based on data quality
```

#### `EnhancementResult`
```python
@dataclass  
class EnhancementResult:
    """Results from enhancement matching process"""
    
    total_financial_transactions: int
    total_vendor_transactions: int
    potential_matches_found: int
    
    # Match categories
    high_confidence_matches: List[EnhancementMatch]    # ≥90% confidence
    medium_confidence_matches: List[EnhancementMatch]  # 50-89% confidence  
    low_confidence_matches: List[EnhancementMatch]     # <50% confidence
    conflicts: List[List[EnhancementMatch]]            # Multiple matches per transaction
    
    # Processing metadata
    processing_time: float
    config_used: Dict[str, any]
    quality_metrics: Dict[str, float]
```

### Core Functions

#### `find_enhancement_matches()`
```python
def find_enhancement_matches(
    financial_df: pd.DataFrame,
    vendor_df: pd.DataFrame, 
    config: Optional[Dict] = None
) -> EnhancementResult:
    """
    Primary matching function - identifies potential enhancement matches
    
    Args:
        financial_df: DataFrame with credit card/bank transactions
                     Must have columns: transaction_date, amount, payee_name
        vendor_df: DataFrame with vendor transaction details  
                  Must have columns: date, amount, vendor/payee info
        config: Optional override of ENHANCEMENT_RULES configuration
        
    Returns:
        EnhancementResult object with categorized matches and metadata
        
    Raises:
        ValueError: If required columns missing from input DataFrames
        TypeError: If date/amount columns cannot be parsed
        
    Algorithm:
        1. Validate input DataFrames have required columns
        2. Parse and normalize date/amount columns
        3. Apply date tolerance filtering (±N days)
        4. Apply amount tolerance filtering (±N% variance)
        5. Calculate payee similarity scores for candidate pairs
        6. Compute overall confidence scores using weighted criteria
        7. Categorize matches by confidence thresholds
        8. Detect and flag conflict scenarios (multiple matches)
        9. Return structured results with processing metadata
    """
```

#### `calculate_match_confidence()`
```python
def calculate_match_confidence(
    financial_txn: pd.Series,
    vendor_txn: pd.Series,
    config: Optional[Dict] = None
) -> Tuple[float, Dict[str, float]]:
    """
    Calculate confidence score for a potential transaction match
    
    Args:
        financial_txn: Single row from financial transactions DataFrame
        vendor_txn: Single row from vendor transactions DataFrame  
        config: Optional configuration override
        
    Returns:
        Tuple of (overall_confidence_score, individual_component_scores)
        
    Confidence Components:
        - exact_date_amount_match: 0.6 weight (60%)
          * 1.0 if exact date and amount match
          * Scaled down based on date/amount differences within tolerance
          
        - payee_similarity_score: 0.2 weight (20%) 
          * Uses fuzzy string matching (fuzzywuzzy)
          * Handles common variations (AMAZON vs Amazon.com)
          * Weighted by length and common abbreviations
          
        - data_completeness_score: 0.1 weight (10%)
          * Higher score for richer vendor data
          * Considers number of populated fields, detail length
          * Bonus for structured data (item breakdowns, tax details)
          
        - file_reliability_score: 0.1 weight (10%)
          * Based on historical accuracy of vendor file type
          * Higher score for established vendor patterns
          * Can be learned from user feedback over time
    """
```

#### `merge_transaction_metadata()`
```python
def merge_transaction_metadata(
    primary_txn: pd.Series,
    enhancement_data: Dict[str, any],
    match_confidence: float
) -> pd.Series:
    """
    Safely merge financial transaction with vendor enhancement data
    
    Args:
        primary_txn: Original financial transaction (credit card/bank)
        enhancement_data: Vendor details to merge in
        match_confidence: Confidence score for this match
        
    Returns:
        Enhanced transaction with universal 14-column schema populated
        
    Enhancement Fields Populated:
        - details: Rich vendor-specific details (items, breakdown)
        - category/subcategory: Improved categorization from vendor data
        - enhancement_status: Set to "enhanced" 
        - original_sources: JSON array of contributing file sources
        - confidence_score: Match confidence (0.0-1.0)
        
    Data Safety:
        - Original transaction data never modified
        - All original fields preserved exactly
        - Enhancement fields only added/updated
        - Rollback information stored in original_sources
    """
```

#### `detect_enhancement_conflicts()`
```python
def detect_enhancement_conflicts(
    matches: List[EnhancementMatch],
    config: Optional[Dict] = None
) -> Tuple[List[EnhancementMatch], List[List[EnhancementMatch]]]:
    """
    Identify conflicting matches requiring human review
    
    Args:
        matches: List of potential matches from find_enhancement_matches()
        config: Optional configuration for conflict detection rules
        
    Returns:
        Tuple of (non_conflicting_matches, conflict_groups)
        
    Conflict Detection Logic:
        - Multiple vendor transactions match same financial transaction
        - Same-day transactions with similar amounts but different vendors
        - Confidence scores within threshold range (close call scenarios)
        - Date/amount combinations that could match multiple patterns
        
    Conflict Resolution Hints:
        - Rank by confidence score descending
        - Flag if top 2 matches within 0.1 confidence points
        - Consider payee similarity as tiebreaker
        - Mark for human review with context information
    """
```

#### `apply_enhancement_filters()`
```python
def apply_enhancement_filters(
    matches: List[EnhancementMatch],
    config: Optional[Dict] = None
) -> Dict[str, List[EnhancementMatch]]:
    """
    Categorize matches by confidence thresholds for processing workflow
    
    Args:
        matches: List of enhancement matches with confidence scores
        config: Optional configuration override
        
    Returns:
        Dictionary with categorized matches:
        {
            'auto_merge': [...],      # ≥90% confidence - process automatically
            'human_review': [...],    # 50-89% confidence - require review  
            'low_confidence': [...],  # <50% confidence - log but don't process
            'conflicts': [...]        # Multiple matches - require resolution
        }
        
    Processing Rules:
        - auto_merge_confidence = 0.90 (configurable)
        - human_review_confidence = 0.50 (configurable)
        - Conflicts always go to human review regardless of confidence
        - Quality checks applied before auto-merge approval
    """
```

---

## 📁 Module 2: Vendor Processor (`modules/vendor_processor.py`)

### Purpose
Handles vendor-specific file processing, format detection, and data normalization to universal schema. Designed for extensibility without hard-coded vendor rules.

### Dependencies
```python
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Union
from dataclasses import dataclass
import json
import logging
from datetime import datetime

from config.enhancement_rules import FILE_PATTERN_DETECTION, QUALITY_VALIDATION
from config.column_mappings import UNIVERSAL_SCHEMA, VENDOR_MAPPINGS
from modules.schema_normalizer import normalize_schema
```

### Data Classes

#### `VendorFileInfo`
```python
@dataclass
class VendorFileInfo:
    """Information about detected vendor file type and characteristics"""
    
    filename: str
    vendor_type: str                    # amazon, restaurant, gas_station, etc.
    confidence: float                   # 0.0-1.0 detection confidence
    detected_patterns: Dict[str, bool]  # Pattern indicators found
    record_count: int
    date_range: Tuple[datetime, datetime]
    amount_range: Tuple[float, float]
    key_columns: List[str]              # Important columns identified
    data_quality_score: float           # 0.0-1.0 data completeness/quality
```

#### `VendorProcessingResult`
```python
@dataclass
class VendorProcessingResult:
    """Results from vendor file processing"""
    
    normalized_df: pd.DataFrame         # Converted to universal 14-column schema
    vendor_info: VendorFileInfo
    processing_metadata: Dict[str, any]
    quality_warnings: List[str]
    suggested_mappings: Dict[str, str]  # Column mapping suggestions
    
    # Statistics
    records_processed: int
    records_skipped: int               # Due to data quality issues
    enhancement_readiness: float       # 0.0-1.0 ready for matching
```

### Core Functions

#### `detect_vendor_file_type()`
```python
def detect_vendor_file_type(
    df: pd.DataFrame,
    filename: str,
    config: Optional[Dict] = None
) -> VendorFileInfo:
    """
    Statistical analysis to identify vendor file type (NO hard-coded keywords)
    
    Args:
        df: Vendor transaction DataFrame to analyze
        filename: Original filename (for pattern hints)
        config: Optional detection rule overrides
        
    Returns:
        VendorFileInfo with detected type and confidence
        
    Detection Methodology:
        Uses statistical patterns rather than keyword matching:
        
        Amazon Orders Pattern:
        - High payee repetition (90%+ same vendor)
        - Detailed descriptions (>50 chars average)
        - Positive amounts only (purchase-only file)
        - Date clustering (orders grouped in time)
        - Order ID pattern detection
        
        Restaurant Receipt Pattern:
        - Moderate payee repetition (varied establishments)
        - Tax/tip calculation patterns
        - Item detail breakdown structure
        - Amount ranges typical for dining
        - Time clustering (meal time patterns)
        
        Gas Station Pattern:
        - Volume/gallons data presence
        - Price per unit calculations
        - Pump/location identifiers
        - Fuel type indicators
        - Loyalty program patterns
        
        Credit Card Statement Pattern:
        - Mixed amount signs (positive/negative)
        - Varied payees (many different merchants)
        - Generic descriptions (minimal detail)
        - Regular date distribution
        - Account/card identifiers
    """
```

#### `process_amazon_orders()`
```python
def process_amazon_orders(
    csv_file: Union[str, Path, pd.DataFrame],
    config: Optional[Dict] = None
) -> VendorProcessingResult:
    """
    Amazon-specific order history processing
    
    Args:
        csv_file: Path to Amazon order history CSV or DataFrame
        config: Optional processing configuration
        
    Returns:
        VendorProcessingResult with normalized Amazon data
        
    Amazon-Specific Processing:
        - Extract order IDs for transaction matching
        - Parse item details from order description
        - Handle tax, shipping, refund calculations
        - Normalize date formats (Amazon uses various formats)
        - Extract payment method information
        - Calculate total amounts including all fees
        - Generate meaningful transaction descriptions
        
    Universal Schema Mapping:
        - transaction_date: order date
        - payee_name: "Amazon" (standardized)
        - amount: total order amount (positive for purchases)
        - description: order summary with item count
        - details: full item breakdown with prices
        - transaction_type: "purchase"
        - category/subcategory: inferred from items
        - source_file: original filename
        - enhancement_status: "unenhanced" (ready for matching)
    """
```

#### `process_restaurant_receipts()`
```python
def process_restaurant_receipts(
    csv_file: Union[str, Path, pd.DataFrame],
    config: Optional[Dict] = None
) -> VendorProcessingResult:
    """
    Restaurant receipt processing with tax/tip breakdown
    
    Args:
        csv_file: Path to restaurant receipt CSV or DataFrame
        config: Optional processing configuration
        
    Returns:
        VendorProcessingResult with normalized restaurant data
        
    Restaurant-Specific Processing:
        - Parse itemized receipt details
        - Calculate subtotal + tax + tip = total
        - Extract restaurant name and location
        - Identify payment method used
        - Handle split bills and multiple items
        - Categorize by cuisine type if possible
        
    Universal Schema Mapping:
        - transaction_date: receipt date
        - payee_name: restaurant name (normalized)
        - amount: total including tax and tip
        - description: receipt summary
        - details: itemized breakdown with prices
        - transaction_type: "purchase"  
        - category: "Food & Dining"
        - subcategory: cuisine type or "Restaurant"
    """
```

#### `process_gas_station_purchases()`  
```python
def process_gas_station_purchases(
    csv_file: Union[str, Path, pd.DataFrame],
    config: Optional[Dict] = None
) -> VendorProcessingResult:
    """
    Gas station purchase processing with volume/pricing data
    
    Args:
        csv_file: Path to gas station CSV or DataFrame
        config: Optional processing configuration
        
    Returns:
        VendorProcessingResult with normalized gas purchase data
        
    Gas Station-Specific Processing:
        - Extract gallons purchased and price per gallon
        - Calculate total cost (gallons × price + tax)
        - Identify fuel type (regular, premium, diesel)
        - Extract pump number and station location
        - Handle loyalty program discounts
        - Normalize station brand names
        
    Universal Schema Mapping:
        - transaction_date: purchase date/time
        - payee_name: gas station brand (normalized)
        - amount: total purchase amount
        - description: fuel type and location summary
        - details: "X.XXX gallons @ $X.XX/gal = $XX.XX + tax"
        - transaction_type: "purchase"
        - category: "Auto & Transport"
        - subcategory: "Gas & Fuel"
    """
```

#### `extract_vendor_metadata()`
```python
def extract_vendor_metadata(
    df: pd.DataFrame,
    vendor_type: str,
    config: Optional[Dict] = None
) -> Dict[str, any]:
    """
    Extract rich metadata based on vendor type for enhanced descriptions
    
    Args:
        df: Vendor transaction DataFrame
        vendor_type: Detected vendor type
        config: Optional extraction rules
        
    Returns:
        Dictionary with vendor-specific metadata
        
    Metadata Extraction by Type:
        
        Amazon Orders:
        - item_count: number of items per order
        - item_categories: categories of purchased items
        - shipping_info: shipping costs and methods
        - payment_methods: cards used for payment
        - order_patterns: frequency and timing analysis
        
        Restaurant Receipts:
        - cuisine_types: detected cuisine categories
        - meal_times: breakfast/lunch/dinner classification
        - party_sizes: estimated from item quantities
        - tip_percentages: calculated tip rates
        - location_patterns: restaurant locations visited
        
        Gas Stations:
        - fuel_efficiency: gallons vs. frequency analysis
        - station_preferences: most visited stations
        - fuel_types: regular vs. premium usage
        - price_tracking: price per gallon trends
        - loyalty_savings: discount amounts tracked
    """
```

#### `validate_vendor_data_quality()`
```python
def validate_vendor_data_quality(
    df: pd.DataFrame,
    vendor_type: str,
    config: Optional[Dict] = None
) -> Tuple[float, List[str]]:
    """
    Assess data quality and completeness for enhancement readiness
    
    Args:
        df: Vendor transaction DataFrame
        vendor_type: Detected vendor type
        config: Optional quality thresholds
        
    Returns:
        Tuple of (quality_score_0_to_1, list_of_warnings)
        
    Quality Assessment Criteria:
        
        Data Completeness (40% of score):
        - Required fields populated (date, amount, payee)
        - Optional fields with data (descriptions, details)
        - Consistent data types and formats
        
        Data Consistency (30% of score):
        - Date ranges reasonable (not future dates)
        - Amount ranges realistic for vendor type
        - No duplicate transactions (same date/amount/payee)
        
        Enhancement Value (30% of score):
        - Rich details available for enhancement
        - Categorization information present
        - Unique identifiers for matching
        - Structured data vs. free text
        
    Quality Thresholds:
        - 0.8-1.0: Excellent - ready for auto-enhancement
        - 0.6-0.79: Good - suitable with minor warnings  
        - 0.4-0.59: Fair - usable but may need review
        - 0.0-0.39: Poor - significant data quality issues
    """
```

---

## 🔄 Module 3: Reconciliation Manager (`modules/reconciliation_manager.py`)

### Purpose
Manages enhancement workflow, status tracking, human review processes, and learning from user feedback to continuously improve matching accuracy.

### Dependencies
```python
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Union
from dataclasses import dataclass
import json
import logging
from pathlib import Path

from config.enhancement_rules import ENHANCEMENT_RULES, USER_LEARNING
from modules.file_ingestion import load_master_file, save_master_file
from utils.helpers import generate_unique_id
```

### Data Classes

#### `ReviewItem`
```python
@dataclass
class ReviewItem:
    """Item requiring human review in enhancement workflow"""
    
    review_id: str
    financial_transaction_id: str
    potential_matches: List[Dict[str, any]]
    conflict_type: str                  # multi_match, low_confidence, boundary_case
    priority_score: float               # 0.0-1.0 review priority
    created_date: datetime
    assigned_reviewer: Optional[str]
    review_deadline: Optional[datetime]
    context_info: Dict[str, any]        # Additional info for reviewer
```

#### `UserFeedback`
```python
@dataclass  
class UserFeedback:
    """User decision on enhancement match for learning system"""
    
    feedback_id: str
    review_item_id: str
    financial_transaction_id: str
    chosen_match_id: Optional[str]      # None if user rejected all matches
    user_action: str                    # accept, reject, modify, skip
    confidence_override: Optional[float] # User's confidence assessment
    feedback_timestamp: datetime
    learning_notes: Optional[str]       # User comments for system learning
```

#### `EnhancementStats`
```python
@dataclass
class EnhancementStats:
    """Enhancement processing statistics and quality metrics"""
    
    period_start: datetime
    period_end: datetime
    
    # Processing volumes
    transactions_processed: int
    enhancement_attempts: int
    successful_enhancements: int
    
    # Confidence distribution  
    auto_merge_count: int              # ≥90% confidence
    human_review_count: int            # 50-89% confidence
    low_confidence_count: int          # <50% confidence
    conflict_count: int                # Multiple matches
    
    # Quality metrics
    match_accuracy_rate: float         # Based on user feedback
    false_positive_rate: float         # Incorrect auto-merges
    human_review_approval_rate: float  # % of reviews approved
    
    # Performance metrics
    average_processing_time: float     # Seconds per transaction
    review_queue_size: int             # Pending human reviews
    system_learning_score: float       # Improvement over time
```

### Core Functions

#### `track_enhancement_status()`
```python
def track_enhancement_status(
    transaction_id: str,
    new_status: str,
    metadata: Optional[Dict] = None,
    master_file_path: Optional[str] = None
) -> bool:
    """
    Update enhancement status for a transaction in master file
    
    Args:
        transaction_id: Unique ID of transaction to update
        new_status: New enhancement status value
        metadata: Optional additional metadata to store
        master_file_path: Path to master transactions file
        
    Returns:
        Boolean success indicator
        
    Valid Status Values:
        - "unenhanced": Ready for enhancement processing
        - "enhanced": Successfully enhanced with vendor data
        - "conflict": Multiple matches found, needs human review
        - "reviewed": Human review completed
        - "rejected": Enhancement rejected by user
        - "error": Processing error occurred
        
    Status Transitions:
        unenhanced → enhanced (auto-merge ≥90% confidence)
        unenhanced → conflict (multiple matches found)
        unenhanced → error (processing failure)
        conflict → reviewed (human review completed)  
        conflict → rejected (user rejected all matches)
        reviewed → enhanced (user approved match)
        reviewed → rejected (user rejected match)
        
    Metadata Storage:
        - Stores timestamp of status change
        - Records confidence scores and match details
        - Tracks user decisions for learning system
        - Maintains audit trail of all status changes
    """
```

#### `manage_human_review_queue()`
```python
def manage_human_review_queue(
    max_queue_size: int = 100,
    priority_rules: Optional[Dict] = None
) -> Tuple[List[ReviewItem], Dict[str, int]]:
    """
    Manage and prioritize human review queue for enhancement conflicts
    
    Args:
        max_queue_size: Maximum items to keep in active review queue
        priority_rules: Optional custom priority scoring rules
        
    Returns:
        Tuple of (prioritized_review_items, queue_statistics)
        
    Priority Scoring Logic:
        High Priority (0.8-1.0):
        - Recent transactions (within 30 days)
        - High dollar amounts (>$100)
        - Close confidence scores (within 0.1 of threshold)
        - Frequently used merchants
        
        Medium Priority (0.5-0.79):
        - Moderate amounts ($25-$100)
        - Clear conflicts but lower impact
        - Less recent transactions (30-90 days)
        
        Low Priority (0.0-0.49):
        - Small amounts (<$25)
        - Old transactions (>90 days)
        - Very low confidence matches
        - Infrequent merchants
        
    Queue Management:
        - Automatically expires old items (>180 days)
        - Groups similar conflicts for batch review
        - Maintains FIFO within priority levels
        - Provides context for efficient review
    """
```

#### `generate_enhancement_reports()`
```python
def generate_enhancement_reports(
    period_days: int = 30,
    report_types: Optional[List[str]] = None
) -> Dict[str, Union[EnhancementStats, pd.DataFrame, Dict]]:
    """
    Generate comprehensive enhancement processing reports
    
    Args:
        period_days: Number of days to include in report period
        report_types: List of specific reports to generate
        
    Returns:
        Dictionary containing requested reports and statistics
        
    Available Report Types:
        
        'summary_stats': EnhancementStats object with key metrics
        - Processing volumes and success rates
        - Confidence distribution analysis
        - Quality metrics and accuracy rates
        - Performance benchmarks
        
        'match_accuracy': DataFrame with accuracy analysis
        - Confidence score vs. user approval rates
        - False positive/negative rates by vendor type
        - Trend analysis over time periods
        
        'vendor_performance': Dict with vendor-specific metrics
        - Match rates by vendor file type
        - Data quality scores by vendor
        - Processing time by vendor complexity
        
        'conflict_analysis': DataFrame with conflict patterns
        - Most common conflict scenarios
        - Resolution time by conflict type
        - User decision patterns
        
        'learning_metrics': Dict with system improvement data
        - Threshold adjustments over time
        - User feedback impact on accuracy
        - Recommendation effectiveness
        
        'queue_status': Current review queue analysis
        - Items by priority level and age
        - Average review time by item type
        - Bottleneck identification
    """
```

#### `update_confidence_thresholds()`
```python
def update_confidence_thresholds(
    user_feedback: List[UserFeedback],
    min_feedback_count: int = 10,
    adjustment_factor: float = 0.1
) -> Dict[str, float]:
    """
    Machine learning from user decisions to optimize confidence thresholds
    
    Args:
        user_feedback: List of user feedback items for learning
        min_feedback_count: Minimum feedback items before adjusting
        adjustment_factor: Maximum adjustment per learning cycle (0.0-1.0)
        
    Returns:
        Dictionary with updated confidence thresholds
        
    Learning Algorithm:
        
        Threshold Optimization:
        - Analyze user approval rates at different confidence levels
        - Identify optimal thresholds that minimize human review load
        - Balance auto-merge accuracy vs. review queue size
        
        Pattern Recognition:
        - Learn vendor-specific accuracy patterns
        - Adjust payee similarity weights based on user corrections
        - Identify date/amount tolerance sweet spots
        
        Feedback Analysis:
        - Track which matches users consistently approve/reject
        - Learn from user modifications to suggested matches
        - Adapt to user preferences over time
        
        Threshold Updates:
        auto_merge_confidence: Increase if high user approval rate
        human_review_confidence: Adjust based on review efficiency
        vendor_specific_adjustments: Per-vendor threshold tuning
        
    Safety Measures:
        - Maximum adjustment limited by adjustment_factor
        - Requires minimum feedback count before changes
        - Gradual adjustments to prevent system instability
        - Rollback capability if accuracy degrades
    """
```

#### `process_user_feedback()`
```python
def process_user_feedback(
    review_item_id: str,
    user_action: str,
    selected_match_id: Optional[str] = None,
    user_notes: Optional[str] = None,
    confidence_override: Optional[float] = None
) -> UserFeedback:
    """
    Process and store user feedback from enhancement review
    
    Args:
        review_item_id: ID of reviewed item
        user_action: User decision (accept, reject, modify, skip)
        selected_match_id: ID of chosen match (if accepted)
        user_notes: Optional user comments for learning
        confidence_override: User's assessment of match confidence
        
    Returns:
        UserFeedback object with processed feedback
        
    User Actions:
        
        'accept': User approves suggested match
        - Updates transaction with enhancement data
        - Sets enhancement_status to "enhanced"
        - Records positive feedback for learning system
        
        'reject': User rejects all suggested matches
        - Sets enhancement_status to "reviewed"
        - Records negative feedback for threshold learning
        - Removes from review queue
        
        'modify': User modifies match details
        - Updates transaction with user modifications
        - Records partial feedback (correct match, wrong details)
        - Learns from user corrections
        
        'skip': User postpones decision
        - Keeps item in review queue with lower priority
        - Records indecision for future learning
        - May suggest auto-skip similar cases
        
    Learning Integration:
        - Feeds back into confidence threshold optimization
        - Updates payee similarity scoring weights
        - Improves vendor-specific matching rules
        - Enhances conflict detection accuracy
    """
```

#### `generate_review_context()`
```python
def generate_review_context(
    financial_txn: pd.Series,
    potential_matches: List[Dict],
    conflict_type: str
) -> Dict[str, any]:
    """
    Generate rich context information for human review interface
    
    Args:
        financial_txn: Credit card/bank transaction needing review
        potential_matches: List of possible vendor matches
        conflict_type: Type of conflict requiring review
        
    Returns:
        Dictionary with context information for UI display
        
    Context Information:
        
        Transaction Context:
        - Original transaction details (date, amount, payee, description)
        - Historical transactions with same payee
        - Category suggestions based on similar transactions
        - Account and time period context
        
        Match Context:
        - Detailed match confidence breakdowns
        - Similarity scores for each component
        - Date/amount tolerance calculations
        - Vendor data quality assessment
        
        Conflict Context:
        - Explanation of why multiple matches found
        - Comparison table of competing matches
        - Recommendation for resolution
        - Similar past user decisions
        
        Decision Support:
        - Suggested action based on patterns
        - Impact assessment of different choices
        - Learning system confidence in suggestion
        - Links to related transactions or vendor data
    """
```

---

## 🔗 Integration Patterns

### Module Interaction Flow

```python
# Typical enhancement processing workflow:

# 1. Load and process vendor file
vendor_processor = VendorProcessor()
vendor_result = vendor_processor.process_amazon_orders("amazon_orders.csv")

# 2. Load financial transactions  
financial_df = load_master_file("master_transactions_2023.csv")
unenhanced_txns = financial_df[financial_df['enhancement_status'] == 'unenhanced']

# 3. Find potential matches
enhancement_engine = EnhancementEngine()
matches = enhancement_engine.find_enhancement_matches(
    unenhanced_txns, 
    vendor_result.normalized_df
)

# 4. Process matches by confidence
reconciliation_mgr = ReconciliationManager()

# Auto-merge high confidence matches
for match in matches.high_confidence_matches:
    enhanced_txn = enhancement_engine.merge_transaction_metadata(
        match.financial_transaction, 
        match.enhancement_data,
        match.confidence_score
    )
    reconciliation_mgr.track_enhancement_status(
        enhanced_txn['unique_id'], 
        'enhanced'
    )

# Queue medium confidence for human review
for match in matches.medium_confidence_matches:
    reconciliation_mgr.add_to_review_queue(match)

# 5. Generate reports and update learning system
stats = reconciliation_mgr.generate_enhancement_reports()
reconciliation_mgr.update_confidence_thresholds(recent_user_feedback)
```

### Error Handling Patterns

```python
# Graceful degradation and error recovery

try:
    matches = find_enhancement_matches(financial_df, vendor_df)
except ValueError as e:
    logger.warning(f"Schema validation failed: {e}")
    # Continue with original data, no enhancements
    return original_transactions
    
except Exception as e:
    logger.error(f"Enhancement processing failed: {e}")
    # Preserve original data, mark for manual review
    mark_for_manual_review(financial_df, error_reason=str(e))
    return original_transactions
```

### Configuration Integration

```python
# All modules use centralized configuration

from config.enhancement_rules import ENHANCEMENT_RULES, MATCHING_STRATEGY

# Override defaults for specific use cases
custom_config = ENHANCEMENT_RULES.copy()
custom_config['date_tolerance_days'] = 14  # More lenient for monthly statements
custom_config['auto_merge_confidence'] = 0.95  # More conservative auto-merge

matches = find_enhancement_matches(
    financial_df, 
    vendor_df, 
    config=custom_config
)
```

---

## 📊 Performance Specifications

### Expected Performance Benchmarks

| Dataset Size | Processing Time | Memory Usage | Success Rate |
|--------------|----------------|--------------|--------------|
| 100 transactions | <10 seconds | <100MB | >85% |
| 500 transactions | <30 seconds | <250MB | >80% |
| 1000 transactions | <60 seconds | <500MB | >75% |
| 5000 transactions | <300 seconds | <1GB | >70% |

### Scalability Considerations

- **Batch Processing:** Support for processing large datasets in configurable batches
- **Memory Management:** Efficient DataFrame operations with chunking for large files  
- **Caching:** Cache similarity scores and vendor patterns to avoid recomputation
- **Parallel Processing:** Multi-threading support for independent matching operations
- **Progress Tracking:** Real-time progress reporting for long-running operations

### Quality Metrics Targets

- **Match Accuracy:** >90% of auto-merged matches should be correct
- **False Positive Rate:** <5% of auto-merged matches should be incorrect  
- **Human Review Efficiency:** >80% of human reviews should result in approval
- **Processing Coverage:** >75% of transactions should find potential enhancement matches
- **System Learning:** Accuracy should improve by 5%+ per month with user feedback

---

## 🧪 Testing Requirements

### Unit Test Coverage
- **All public functions:** 100% test coverage required
- **Error conditions:** All exception paths tested
- **Edge cases:** Boundary conditions and invalid inputs
- **Configuration:** Different config combinations tested

### Integration Test Scenarios  
- **Real data processing:** Chase CC + Amazon order matching
- **Multi-vendor workflows:** Processing multiple vendor types simultaneously
- **Status transitions:** Complete enhancement workflow testing
- **UI integration:** Streamlit interface with API integration

### Performance Testing
- **Load testing:** Large dataset processing (1000+ transactions)
- **Memory profiling:** Ensure no memory leaks in batch processing
- **Concurrent usage:** Multiple users processing simultaneously
- **Error recovery:** System stability under failure conditions

---

**API Specifications Complete** ✅  
**Ready for Implementation** 🚀  
**All Integration Points Defined** 📋  

*Specifications prepared: August 5, 2025*  
*Phase 1 Compatible: 100%*  
*Test Data Ready: 100%*