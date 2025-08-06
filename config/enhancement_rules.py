"""
Enhancement rules configuration for transaction enhancement system

File: config/enhancement_rules.py
Path: financial_deduplicator/config/enhancement_rules.py

This configuration uses minimal hard-coded rules and relies on data-driven
pattern recognition and user feedback for flexible matching.
"""

import pandas as pd

# Minimal core matching parameters
ENHANCEMENT_RULES = {
    # Basic matching tolerances
    'date_tolerance_days': 7,      # Maximum days apart for matching
    'amount_tolerance_pct': 0.10,  # 10% amount variance allowed
    
    # Confidence thresholds (will be adjusted based on user feedback)
    'auto_merge_confidence': 0.90,     # Auto-merge high confidence matches
    'human_review_confidence': 0.50,   # Require human review below this
    
    # Learning parameters
    'learn_from_feedback': True,       # Adjust thresholds based on user actions
    'track_match_success': True,       # Track successful match patterns
    'adapt_tolerances': True           # Dynamically adjust tolerances
}

# File type detection based on data patterns, not keywords
FILE_PATTERN_DETECTION = {
    # Statistical patterns to identify file types
    'vendor_file_indicators': {
        'high_payee_repetition': True,     # Same payee appears frequently
        'detailed_descriptions': True,     # Rich details column
        'positive_amounts_only': True,     # Only positive amounts (purchases)
        'narrow_date_range': True         # Orders clustered in time
    },
    
    'credit_card_indicators': {
        'mixed_amount_signs': True,        # Both positive and negative amounts
        'varied_payees': True,             # Many different payees
        'minimal_descriptions': True,      # Generic descriptions
        'monthly_date_range': True         # About a month of transactions
    },
    
    'bank_account_indicators': {
        'large_amounts': True,             # Larger transaction amounts
        'payment_patterns': True,          # Regular payment amounts
        'transfer_language': True          # Transfer/payment descriptions
    }
}

# Common merchant patterns for payee matching (configurable, not hardcoded in logic)
COMMON_MERCHANT_PATTERNS = {
    'amazon': ['amazon', 'amzn', 'amz'],
    'walmart': ['walmart', 'wal-mart', 'wmt'],
    'target': ['target', 'tgt'],
    'starbucks': ['starbucks', 'sbux'],
    'costco': ['costco', 'wholesale'],
    'home_depot': ['home depot', 'homedepot', 'hd'],
    'macdonalds': ['mcdonalds', 'mcd', "mcdonald's"],
    'shell': ['shell', 'shell oil'],
    'exxon': ['exxon', 'esso', 'mobil'],
    'bp': ['bp', 'british petroleum'],
    'chevron': ['chevron', 'texaco'],
    'whole_foods': ['whole foods', 'wholefoods', 'wfm'],
    'trader_joes': ['trader joes', "trader joe's", 'tj'],
    'best_buy': ['best buy', 'bestbuy', 'bby']
}

# Dynamic matching logic - learns from data
MATCHING_STRATEGY = {
    # Primary matching method
    'primary_key': ['date', 'amount'],    # Core matching fields
    
    # Secondary validation
    'validation_fields': ['payee_similarity', 'account_consistency'],
    
    # Payee matching configuration
    'payee_matching': {
        'use_common_patterns': True,       # Check common patterns first
        'pattern_match_confidence': 0.95,  # Confidence boost for pattern matches
        'fuzzy_matching_threshold': 0.80,  # Minimum fuzzy score for good matches
        'fallback_to_statistical': True,   # Use statistical analysis as fallback
        'learn_new_patterns': True         # Track successful fuzzy matches for future patterns
    },
    
    # Confidence calculation weights (adjustable)
    'confidence_weights': {
        'exact_date_amount': 0.6,         # Exact date+amount match
        'payee_similarity': 0.2,          # Similar payee names  
        'data_completeness': 0.1,         # Quality of enhancement data
        'file_reliability': 0.1           # Historical file accuracy
    },
    
    # Adaptive thresholds
    'adaptive_thresholds': {
        'payee_similarity_min': 0.6,      # Minimum payee similarity
        'adjust_based_on_success': True,   # Lower threshold if matches are good
        'adjust_based_on_conflicts': True  # Raise threshold if too many conflicts
    }
}

# Conflict resolution without hard-coded rules
CONFLICT_RESOLUTION = {
    # When multiple matches found
    'multiple_matches': {
        'strategy': 'confidence_ranking',  # Rank by confidence score
        'max_auto_resolve': 1,            # Only auto-resolve if 1 clear winner
        'flag_close_scores': True         # Flag if top scores are close
    },
    
    # Learning from user decisions
    'user_feedback': {
        'store_decisions': True,          # Remember user choices
        'apply_similar_cases': True,      # Apply patterns to similar cases
        'confidence_adjustment': 0.1      # Adjust confidence based on feedback
    }
}

# Quality validation without keyword lists
QUALITY_VALIDATION = {
    # Data completeness checks
    'required_data': {
        'non_empty_date': True,           # Date field must have value
        'non_zero_amount': True,          # Amount must be non-zero
        'min_payee_length': 2             # Payee must have at least 2 characters
    },
    
    # Consistency checks
    'consistency': {
        'validate_amount_signs': False,    # Don't enforce amount sign rules
        'validate_date_order': True,       # Dates should be reasonable
        'validate_amount_range': True      # Amounts should be in reasonable range
    },
    
    # Enhancement quality
    'enhancement_quality': {
        'details_adds_value': True,        # Details should add new information
        'category_improves_existing': True, # Category should be better than current
        'avoid_duplicate_info': True       # Don't duplicate existing data
    }
}

# User interaction for learning
USER_LEARNING = {
    # Initial setup
    'initial_classification': {
        'sample_size': 3,                 # Show 3 sample records per file
        'ask_file_type': True,            # Ask user to classify file type
        'ask_key_columns': True,          # Ask user to identify key columns
        'store_preferences': True         # Remember user's preferences
    },
    
    # Ongoing learning
    'feedback_collection': {
        'confirm_high_confidence': False,  # Don't bother user with obvious matches
        'review_medium_confidence': True,  # Ask about uncertain matches
        'learn_from_rejections': True,     # Learn when user rejects matches
        'periodic_accuracy_check': True    # Occasionally verify system accuracy
    }
}

# Performance and reliability
SYSTEM_BEHAVIOR = {
    # Processing approach
    'processing': {
        'batch_size': 1000,               # Records per batch
        'fail_gracefully': True,          # Continue processing if some records fail
        'preserve_original_data': True,    # Never modify original data
        'detailed_logging': True          # Log decisions for review
    },
    
    # Memory and caching
    'optimization': {
        'cache_similarity_scores': True,   # Cache payee similarity calculations
        'reuse_file_classifications': True, # Remember file type classifications
        'cleanup_after_processing': True   # Clean up temporary data
    }
}

# Validation functions (pattern-based, not keyword-based)
def is_date_column(series):
    """Check if a pandas Series contains dates by attempting conversion"""
    try:
        pd.to_datetime(series.dropna().head(10))
        return True
    except:
        return False

def is_amount_column(series):
    """Check if a pandas Series contains financial amounts"""
    try:
        numeric_series = pd.to_numeric(series.dropna(), errors='coerce')
        # Has both positive and negative values, or all positive with decimals
        has_negatives = (numeric_series < 0).any()
        has_decimals = (numeric_series % 1 != 0).any()
        return has_negatives or has_decimals
    except:
        return False

def is_payee_column(series):
    """Check if a pandas Series contains payee names"""
    # Reasonable number of unique values, mostly text, reasonable length
    unique_ratio = series.nunique() / len(series)
    avg_length = series.astype(str).str.len().mean()
    return 0.1 < unique_ratio < 0.9 and 3 < avg_length < 50