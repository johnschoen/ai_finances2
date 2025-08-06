"""
Common utility functions for the financial deduplicator

File: utils/helpers.py
Path: financial_deduplicator/utils/helpers.py

This module contains common utility functions used across multiple modules
including text cleaning, date parsing, amount parsing, and other helper functions.
"""

import pandas as pd
import hashlib
import re
from typing import List, Dict, Any, Optional
from datetime import datetime
import uuid


def generate_unique_id(row_data: Dict[str, Any]) -> str:
    """
    Generate a unique ID for a transaction based on its key fields
    
    Args:
        row_data: Dictionary containing transaction data
        
    Returns:
        Unique string identifier
    """
    # Use key fields to create a hash
    key_fields = [
        str(row_data.get('transaction_date', '')),
        str(row_data.get('payee_name', '')).strip().lower(),
        str(row_data.get('amount', '')),
        str(row_data.get('description', '')).strip().lower()
    ]
    
    # Create hash from concatenated key fields
    hash_input = '|'.join(key_fields).encode('utf-8')
    hash_value = hashlib.md5(hash_input).hexdigest()
    
    return f"txn_{hash_value[:12]}"


def clean_text_field(text: str) -> str:
    """
    Clean and normalize text fields (payee names, descriptions)
    
    Args:
        text: Raw text to clean
        
    Returns:
        Cleaned text
    """
    if pd.isna(text) or text is None:
        return ""
    
    # Convert to string and strip whitespace
    cleaned = str(text).strip()
    
    # Remove multiple spaces
    cleaned = re.sub(r'\s+', ' ', cleaned)
    
    # Remove common prefixes/suffixes that don't add value
    prefixes_to_remove = ['THE ', 'A ', 'AN ']
    for prefix in prefixes_to_remove:
        if cleaned.upper().startswith(prefix):
            cleaned = cleaned[len(prefix):].strip()
    
    return cleaned


def normalize_payee_name(payee: str) -> str:
    """
    Normalize payee names for better matching
    
    Args:
        payee: Raw payee name
        
    Returns:
        Normalized payee name
    """
    if pd.isna(payee) or payee is None:
        return ""
    
    # Start with basic cleaning
    normalized = clean_text_field(payee)
    
    # Convert to uppercase for consistency
    normalized = normalized.upper()
    
    # Remove common business suffixes
    business_suffixes = [
        ' INC', ' INC.', ' LLC', ' LLC.', ' LTD', ' LTD.', 
        ' CORP', ' CORP.', ' CO', ' CO.', ' COMPANY'
    ]
    for suffix in business_suffixes:
        if normalized.endswith(suffix):
            normalized = normalized[:-len(suffix)].strip()
    
    # Normalize common abbreviations
    abbreviation_map = {
        '&': 'AND',
        '@': 'AT',
        '#': 'NUMBER',
        '%': 'PERCENT'
    }
    
    for char, replacement in abbreviation_map.items():
        normalized = normalized.replace(char, replacement)
    
    # Remove extra punctuation but keep important ones
    normalized = re.sub(r'[^\w\s\-\.]', '', normalized)
    
    # Remove multiple spaces again
    normalized = re.sub(r'\s+', ' ', normalized).strip()
    
    return normalized


def parse_amount_string(amount_str: str) -> Optional[float]:
    """
    Parse various amount string formats into float
    
    Args:
        amount_str: String representation of amount
        
    Returns:
        Float value or None if parsing fails
    """
    if pd.isna(amount_str) or amount_str is None:
        return None
    
    # Convert to string and clean
    amount_str = str(amount_str).strip()
    
    if not amount_str:
        return None
    
    # Remove currency symbols and commas
    amount_str = re.sub(r'[\$,]', '', amount_str)
    
    # Handle parentheses as negative (accounting format)
    if amount_str.startswith('(') and amount_str.endswith(')'):
        amount_str = '-' + amount_str[1:-1]
    
    try:
        return float(amount_str)
    except (ValueError, TypeError):
        return None


def standardize_date_format(date_str: str, date_formats: List[str] = None) -> Optional[pd.Timestamp]:
    """
    Parse various date string formats into standard datetime
    
    Args:
        date_str: String representation of date
        date_formats: List of date formats to try
        
    Returns:
        Pandas Timestamp or None if parsing fails
    """
    if pd.isna(date_str) or date_str is None:
        return None
    
    date_str = str(date_str).strip()
    
    if not date_str:
        return None
    
    # Default date formats to try
    if date_formats is None:
        date_formats = [
            '%Y-%m-%d',
            '%m/%d/%Y',
            '%m/%d/%y',
            '%d/%m/%Y',
            '%d/%m/%y',
            '%Y/%m/%d',
            '%B %d, %Y',
            '%b %d, %Y',
            '%d-%b-%Y',
            '%d-%B-%Y'
        ]
    
    # Try pandas automatic parsing first
    try:
        return pd.to_datetime(date_str, infer_datetime_format=True)
    except:
        pass
    
    # Try specific formats
    for fmt in date_formats:
        try:
            return pd.to_datetime(date_str, format=fmt)
        except:
            continue
    
    return None


def calculate_similarity_score(str1: str, str2: str) -> float:
    """
    Calculate similarity score between two strings using simple ratio
    
    Args:
        str1: First string
        str2: Second string
        
    Returns:
        Similarity score between 0 and 1
    """
    if not str1 or not str2:
        return 0.0
    
    # Normalize strings
    s1 = normalize_payee_name(str1)
    s2 = normalize_payee_name(str2)
    
    if s1 == s2:
        return 1.0
    
    # Simple character-based similarity
    # This is a basic implementation - we'll use fuzzywuzzy for more sophisticated matching
    longer = s1 if len(s1) > len(s2) else s2
    shorter = s2 if len(s1) > len(s2) else s1
    
    if len(longer) == 0:
        return 1.0
    
    # Count matching characters
    matches = sum(1 for a, b in zip(longer, shorter) if a == b)
    return matches / len(longer)


def create_backup_filename(original_filename: str) -> str:
    """
    Create a timestamped backup filename
    
    Args:
        original_filename: Original file name
        
    Returns:
        Backup filename with timestamp
    """
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    name, ext = original_filename.rsplit('.', 1) if '.' in original_filename else (original_filename, '')
    
    backup_name = f"{name}_backup_{timestamp}"
    if ext:
        backup_name += f".{ext}"
    
    return backup_name


def validate_required_columns(df: pd.DataFrame, required_columns: List[str]) -> List[str]:
    """
    Check if DataFrame has all required columns
    
    Args:
        df: DataFrame to check
        required_columns: List of required column names
        
    Returns:
        List of missing columns (empty if all present)
    """
    missing_columns = []
    
    for col in required_columns:
        if col not in df.columns:
            missing_columns.append(col)
    
    return missing_columns


def safe_get_column_value(row: pd.Series, column: str, default_value: Any = None) -> Any:
    """
    Safely get a column value from a pandas Series
    
    Args:
        row: Pandas Series (DataFrame row)
        column: Column name to retrieve
        default_value: Value to return if column doesn't exist or is NaN
        
    Returns:
        Column value or default value
    """
    try:
        if column in row.index:
            value = row[column]
            if pd.isna(value):
                return default_value
            return value
        else:
            return default_value
    except:
        return default_value


def format_currency(amount: float, currency_symbol: str = '$') -> str:
    """
    Format a float amount as currency string
    
    Args:
        amount: Numeric amount
        currency_symbol: Currency symbol to use
        
    Returns:
        Formatted currency string
    """
    if pd.isna(amount):
        return f"{currency_symbol}0.00"
    
    return f"{currency_symbol}{amount:,.2f}"


def get_file_hash(file_path: str) -> str:
    """
    Get MD5 hash of a file for change detection
    
    Args:
        file_path: Path to file
        
    Returns:
        MD5 hash string
    """
    hash_md5 = hashlib.md5()
    try:
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    except:
        return ""

        # ADD THESE FUNCTIONS TO THE END OF utils/helpers.py

def add_processing_metadata(df: pd.DataFrame, 
                          source_filename: str,
                          processing_batch_id: Optional[str] = None) -> pd.DataFrame:
    """
    Add processing metadata columns to a DataFrame
    
    Args:
        df: DataFrame to add metadata to
        source_filename: Name of source file
        processing_batch_id: Optional batch ID for tracking
        
    Returns:
        DataFrame with metadata columns added
    """
    enhanced_df = df.copy()
    
    # Add metadata columns
    enhanced_df['date_added'] = pd.Timestamp.now()
    enhanced_df['source_file'] = source_filename
    enhanced_df['last_updated'] = pd.Timestamp.now()
    
    if processing_batch_id:
        enhanced_df['processing_batch_id'] = processing_batch_id
    else:
        # Generate a unique batch ID
        enhanced_df['processing_batch_id'] = f"batch_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    return enhanced_df


def extract_year_from_filename(filename: str) -> Optional[int]:
    """
    Try to extract year from filename patterns
    
    Args:
        filename: Filename to analyze
        
    Returns:
        Extracted year or None if not found
    """
    import re
    
    # Look for 4-digit years in filename
    year_pattern = r'20\d{2}'
    matches = re.findall(year_pattern, filename)
    
    if matches:
        # Return the most recent year found
        years = [int(match) for match in matches]
        return max(years)
    
    return None


def detect_file_type_from_content(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Analyze DataFrame to detect what type of financial file it is
    
    Args:
        df: DataFrame to analyze
        
    Returns:
        Dictionary with file type information
    """
    analysis = {
        'likely_file_type': 'unknown',
        'confidence': 0.0,
        'indicators': [],
        'account_type': 'unknown'
    }
    
    column_names = [col.lower() for col in df.columns]
    
    # Check for bank statement indicators
    bank_indicators = ['balance', 'running_balance', 'account_number', 'routing']
    bank_score = sum(1 for indicator in bank_indicators if any(indicator in col for col in column_names))
    
    # Check for credit card indicators  
    cc_indicators = ['merchant', 'card_number', 'reference_number', 'transaction_type']
    cc_score = sum(1 for indicator in cc_indicators if any(indicator in col for col in column_names))
    
    # Check for investment indicators
    investment_indicators = ['symbol', 'shares', 'price', 'dividend', 'capital_gain']
    investment_score = sum(1 for indicator in investment_indicators if any(indicator in col for col in column_names))
    
    # Determine most likely type
    if bank_score > cc_score and bank_score > investment_score:
        analysis.update({
            'likely_file_type': 'bank_statement',
            'confidence': min(0.9, bank_score * 0.3),
            'account_type': 'banking'
        })
        analysis['indicators'].extend(['balance_tracking', 'account_info'])
    elif cc_score > investment_score:
        analysis.update({
            'likely_file_type': 'credit_card',
            'confidence': min(0.8, cc_score * 0.4),
            'account_type': 'credit'
        })
        analysis['indicators'].extend(['merchant_details', 'card_info'])
    elif investment_score > 0:
        analysis.update({
            'likely_file_type': 'investment',
            'confidence': min(0.7, investment_score * 0.35),
            'account_type': 'investment'
        })
        analysis['indicators'].extend(['securities_data', 'portfolio_info'])
    
    return analysis


def validate_master_file_compatibility(new_df: pd.DataFrame, 
                                     master_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Check if new DataFrame is compatible with existing master file
    
    Args:
        new_df: New DataFrame to check
        master_df: Existing master DataFrame
        
    Returns:
        Dictionary with compatibility results
    """
    compatibility = {
        'is_compatible': True,
        'issues': [],
        'warnings': [],
        'required_columns_missing': [],
        'extra_columns': [],
        'data_type_mismatches': []
    }
    
    # Check for required columns in master
    master_columns = set(master_df.columns)
    new_columns = set(new_df.columns)
    
    # Core columns that should always be present
    core_columns = {'transaction_date', 'payee_name', 'amount'}
    
    missing_core = core_columns - new_columns
    if missing_core:
        compatibility['required_columns_missing'].extend(missing_core)
        compatibility['issues'].append(f"Missing core columns: {missing_core}")
        compatibility['is_compatible'] = False
    
    # Check for columns in master but not in new data
    missing_in_new = master_columns - new_columns
    if missing_in_new:
        # Filter out metadata columns that are added automatically
        auto_columns = {'date_added', 'source_file', 'last_updated', 'processing_batch_id', 'unique_id'}
        significant_missing = missing_in_new - auto_columns
        
        if significant_missing:
            compatibility['warnings'].append(f"New data missing columns from master: {significant_missing}")
    
    # Check for extra columns in new data
    extra_in_new = new_columns - master_columns
    if extra_in_new:
        compatibility['extra_columns'].extend(extra_in_new)
        compatibility['warnings'].append(f"New data has extra columns: {extra_in_new}")
    
    # Check data types for common columns
    common_columns = master_columns & new_columns
    for col in common_columns:
        if col in core_columns:  # Only check core columns for data type compatibility
            master_dtype = str(master_df[col].dtype)
            new_dtype = str(new_df[col].dtype)
            
            if master_dtype != new_dtype:
                compatibility['data_type_mismatches'].append({
                    'column': col,
                    'master_dtype': master_dtype,
                    'new_dtype': new_dtype
                })
                compatibility['warnings'].append(f"Data type mismatch in {col}: {master_dtype} vs {new_dtype}")
    
    return compatibility


def create_processing_summary(original_count: int,
                            final_count: int,
                            duplicates_found: int = 0,
                            payees_consolidated: int = 0,
                            transactions_categorized: int = 0,
                            processing_time: float = 0.0) -> Dict[str, Any]:
    """
    Create a standardized processing summary
    
    Args:
        original_count: Number of original transactions
        final_count: Number of final transactions
        duplicates_found: Number of duplicates identified
        payees_consolidated: Number of payees consolidated
        transactions_categorized: Number of transactions categorized
        processing_time: Processing time in seconds
        
    Returns:
        Dictionary with processing summary
    """
    summary = {
        'processing_stats': {
            'original_transactions': original_count,
            'final_transactions': final_count,
            'transactions_added': final_count - original_count if final_count > original_count else 0,
            'duplicates_found': duplicates_found,
            'payees_consolidated': payees_consolidated,
            'transactions_categorized': transactions_categorized,
            'processing_time_seconds': processing_time
        },
        'efficiency_metrics': {
            'duplicate_rate': (duplicates_found / original_count * 100) if original_count > 0 else 0,
            'categorization_rate': (transactions_categorized / final_count * 100) if final_count > 0 else 0,
            'consolidation_rate': (payees_consolidated / original_count * 100) if original_count > 0 else 0
        },
        'summary_text': f"Processed {original_count} transactions → {final_count} final transactions in {processing_time:.1f}s"
    }
    
    return summary