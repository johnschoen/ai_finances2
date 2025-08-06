"""
Amount normalization module for consolidating different amount field formats

File: modules/amount_normalizer.py  
Path: financial_deduplicator/modules/amount_normalizer.py

This module handles the complex task of normalizing amount fields which can come
in various formats: single signed columns, separate debit/credit columns,
different currency symbols, accounting formats with parentheses, etc.
"""

import pandas as pd
import numpy as np
import re
from typing import Dict, List, Tuple, Optional, Union
import logging

logger = logging.getLogger(__name__)


class AmountNormalizationError(Exception):
    """Custom exception for amount normalization errors"""
    pass


def detect_amount_format(df: pd.DataFrame) -> Dict[str, any]:
    """
    Analyze DataFrame to detect the amount column format
    
    Args:
        df: Input DataFrame
        
    Returns:
        Dictionary with format detection results
        
    Raises:
        AmountNormalizationError: If no amount columns are detected
    """
    format_info = {
        'format_type': None,
        'amount_column': None,
        'debit_column': None,
        'credit_column': None,
        'has_signed_amounts': False,
        'currency_symbols_found': [],
        'parentheses_for_negative': False,
        'sample_values': []
    }
    
    # Look for single amount column first
    amount_candidates = ['amount', 'transaction_amount', 'net_amount', 'Amount', 'Amount $']
    
    for candidate in amount_candidates:
        if candidate in df.columns:
            format_info['format_type'] = 'single_column'
            format_info['amount_column'] = candidate
            
            # Analyze the values in this column
            sample_values = df[candidate].dropna().head(10).astype(str).tolist()
            format_info['sample_values'] = sample_values
            
            # Check for signed amounts (negative values)
            for value in sample_values:
                if str(value).strip().startswith('-'):
                    format_info['has_signed_amounts'] = True
                    break
            
            # Check for parentheses indicating negative amounts
            for value in sample_values:
                if '(' in str(value) and ')' in str(value):
                    format_info['parentheses_for_negative'] = True
                    break
            
            # Check for currency symbols
            currency_symbols = ['$', '£', '€', '¥']
            for symbol in currency_symbols:
                for value in sample_values:
                    if symbol in str(value):
                        format_info['currency_symbols_found'].append(symbol)
                        break
            
            logger.info(f"Detected single amount column: {candidate}")
            return format_info
    
    # Look for separate debit/credit columns
    debit_candidates = ['debit', 'Debit', 'withdrawal', 'Withdrawal', 'out', 'Out']
    credit_candidates = ['credit', 'Credit', 'deposit', 'Deposit', 'in', 'In']
    
    debit_col = None
    credit_col = None
    
    for candidate in debit_candidates:
        if candidate in df.columns:
            debit_col = candidate
            break
    
    for candidate in credit_candidates:
        if candidate in df.columns:
            credit_col = candidate
            break
    
    if debit_col and credit_col:
        format_info['format_type'] = 'debit_credit_columns'
        format_info['debit_column'] = debit_col
        format_info['credit_column'] = credit_col
        
        # Sample values from both columns
        debit_samples = df[debit_col].dropna().head(5).astype(str).tolist()
        credit_samples = df[credit_col].dropna().head(5).astype(str).tolist()
        format_info['sample_values'] = {
            'debit': debit_samples,
            'credit': credit_samples
        }
        
        logger.info(f"Detected debit/credit columns: {debit_col}, {credit_col}")
        return format_info
    
    # If we get here, we couldn't detect a clear amount format
    available_columns = df.columns.tolist()
    raise AmountNormalizationError(
        f"Could not detect amount column format. Available columns: {available_columns}"
    )


def clean_amount_value(value: Union[str, float, int]) -> Optional[float]:
    """
    Clean and parse a single amount value
    
    Args:
        value: Raw amount value
        
    Returns:
        Cleaned float value or None if parsing fails
    """
    if pd.isna(value) or value is None or value == '':
        return None
    
    # Convert to string for processing
    value_str = str(value).strip()
    
    if not value_str or value_str.lower() in ['nan', 'null', 'none']:
        return None
    
    try:
        # Remove currency symbols and commas
        cleaned = re.sub(r'[\$£€¥,]', '', value_str)
        
        # Handle parentheses as negative (accounting format)
        is_negative = False
        if cleaned.startswith('(') and cleaned.endswith(')'):
            cleaned = cleaned[1:-1]
            is_negative = True
        
        # Handle negative sign
        if cleaned.startswith('-'):
            is_negative = True
            cleaned = cleaned[1:]
        elif cleaned.startswith('+'):
            cleaned = cleaned[1:]
        
        # Parse the number
        parsed_value = float(cleaned)
        
        # Apply negative sign if needed
        if is_negative:
            parsed_value = -parsed_value
        
        return parsed_value
        
    except (ValueError, TypeError) as e:
        logger.warning(f"Could not parse amount value '{value}': {str(e)}")
        return None


def normalize_single_amount_column(df: pd.DataFrame, amount_column: str) -> pd.DataFrame:
    """
    Normalize a DataFrame with a single amount column
    
    Args:
        df: Input DataFrame
        amount_column: Name of the amount column
        
    Returns:
        DataFrame with normalized amount column
    """
    normalized_df = df.copy()
    
    # Clean all values in the amount column
    normalized_df['amount'] = normalized_df[amount_column].apply(clean_amount_value)
    
    # Remove the original column if it has a different name
    if amount_column != 'amount':
        normalized_df = normalized_df.drop(columns=[amount_column])
    
    # Log statistics
    total_values = len(df)
    valid_values = normalized_df['amount'].notna().sum()
    logger.info(f"Normalized single amount column: {valid_values}/{total_values} valid values")
    
    return normalized_df


def normalize_debit_credit_columns(df: pd.DataFrame, debit_column: str, credit_column: str) -> pd.DataFrame:
    """
    Normalize a DataFrame with separate debit and credit columns
    
    Args:
        df: Input DataFrame
        debit_column: Name of the debit column
        credit_column: Name of the credit column
        
    Returns:
        DataFrame with consolidated amount column
    """
    normalized_df = df.copy()
    
    # Clean debit and credit values
    debit_values = normalized_df[debit_column].apply(clean_amount_value)
    credit_values = normalized_df[credit_column].apply(clean_amount_value)
    
    # Create consolidated amount column
    # Debits are negative, credits are positive
    normalized_df['amount'] = np.where(
        debit_values.notna(),
        -debit_values,  # Debits become negative
        credit_values   # Credits stay positive
    )
    
    # Handle rows where both debit and credit have values (shouldn't happen but just in case)
    both_present = debit_values.notna() & credit_values.notna()
    if both_present.any():
        logger.warning(f"Found {both_present.sum()} rows with both debit and credit values")
        # In this case, use credit - debit
        normalized_df.loc[both_present, 'amount'] = (
            credit_values.loc[both_present] - debit_values.loc[both_present]
        )
    
    # Remove the original debit/credit columns
    columns_to_drop = [col for col in [debit_column, credit_column] if col in normalized_df.columns]
    normalized_df = normalized_df.drop(columns=columns_to_drop)
    
    # Log statistics
    total_values = len(df)
    valid_values = normalized_df['amount'].notna().sum()
    debit_count = debit_values.notna().sum()
    credit_count = credit_values.notna().sum()
    
    logger.info(f"Normalized debit/credit columns: {valid_values}/{total_values} valid amounts")
    logger.info(f"  - Debit entries: {debit_count}")
    logger.info(f"  - Credit entries: {credit_count}")
    
    return normalized_df


def validate_amount_data(df: pd.DataFrame) -> Dict[str, any]:
    """
    Validate the normalized amount data
    
    Args:
        df: DataFrame with normalized amount column
        
    Returns:
        Dictionary with validation results
    """
    validation = {
        'total_rows': len(df),
        'valid_amounts': 0,
        'null_amounts': 0,
        'zero_amounts': 0,
        'positive_amounts': 0,
        'negative_amounts': 0,
        'amount_range': {'min': None, 'max': None},
        'unusual_values': [],
        'validation_passed': True,
        'issues': []
    }
    
    if 'amount' not in df.columns:
        validation['validation_passed'] = False
        validation['issues'].append("No 'amount' column found")
        return validation
    
    amounts = df['amount']
    
    # Basic statistics
    validation['valid_amounts'] = amounts.notna().sum()
    validation['null_amounts'] = amounts.isna().sum()
    validation['zero_amounts'] = (amounts == 0).sum()
    validation['positive_amounts'] = (amounts > 0).sum()
    validation['negative_amounts'] = (amounts < 0).sum()
    
    # Amount range
    if validation['valid_amounts'] > 0:
        validation['amount_range']['min'] = float(amounts.min())
        validation['amount_range']['max'] = float(amounts.max())
    
    # Check for unusual values
    valid_amounts = amounts.dropna()
    if len(valid_amounts) > 0:
        # Very large amounts (potential data entry errors)
        large_threshold = 100000  # $100,000
        large_amounts = valid_amounts[abs(valid_amounts) > large_threshold]
        if len(large_amounts) > 0:
            validation['unusual_values'].extend([
                f"Very large amount: ${amount:,.2f}" for amount in large_amounts.head(5)
            ])
        
        # Very small amounts (potential cents vs dollars issues)
        small_threshold = 0.01
        tiny_amounts = valid_amounts[(abs(valid_amounts) > 0) & (abs(valid_amounts) < small_threshold)]
        if len(tiny_amounts) > 0:
            validation['unusual_values'].extend([
                f"Very small amount: ${amount:,.4f}" for amount in tiny_amounts.head(5)
            ])
    
    # Check for issues
    if validation['null_amounts'] > validation['total_rows'] * 0.5:
        validation['issues'].append(f"High number of null amounts: {validation['null_amounts']}")
        validation['validation_passed'] = False
    
    if validation['zero_amounts'] > validation['total_rows'] * 0.3:
        validation['issues'].append(f"High number of zero amounts: {validation['zero_amounts']}")
    
    return validation


def apply_amount_corrections(df: pd.DataFrame, corrections: Dict[str, any]) -> pd.DataFrame:
    """
    Apply manual corrections to amount data
    
    Args:
        df: DataFrame with amount column
        corrections: Dictionary with correction rules
        
    Returns:
        DataFrame with corrections applied
    """
    corrected_df = df.copy()
    
    # Handle cents vs dollars conversion if needed
    if corrections.get('convert_cents_to_dollars', False):
        # If amounts look like they're in cents (all integers > 100), convert to dollars
        amounts = corrected_df['amount'].dropna()
        if len(amounts) > 0:
            # Check if most amounts are integers and relatively large
            int_amounts = amounts[amounts == amounts.astype(int)]
            if len(int_amounts) > len(amounts) * 0.8 and int_amounts.median() > 100:
                corrected_df['amount'] = corrected_df['amount'] / 100
                logger.info("Applied cents-to-dollars conversion")
    
    # Handle sign correction if needed
    if corrections.get('flip_signs', False):
        corrected_df['amount'] = -corrected_df['amount']
        logger.info("Applied sign flip correction")
    
    # Handle specific value replacements
    if 'value_replacements' in corrections:
        for old_value, new_value in corrections['value_replacements'].items():
            mask = corrected_df['amount'] == old_value
            corrected_df.loc[mask, 'amount'] = new_value
            if mask.any():
                logger.info(f"Replaced {mask.sum()} instances of {old_value} with {new_value}")
    
    return corrected_df


def normalize_amounts(df: pd.DataFrame, 
                     custom_format: Optional[Dict[str, str]] = None,
                     corrections: Optional[Dict[str, any]] = None) -> Tuple[pd.DataFrame, Dict[str, any]]:
    """
    Complete amount normalization pipeline
    
    Args:
        df: Input DataFrame
        custom_format: Optional custom format specification
        corrections: Optional correction rules to apply
        
    Returns:
        Tuple of (normalized_df, normalization_report)
        
    Raises:
        AmountNormalizationError: If normalization fails
    """
    try:
        logger.info("Starting amount normalization pipeline")
        
        normalization_report = {
            'original_row_count': len(df),
            'format_detected': {},
            'normalization_successful': False,
            'validation_results': {},
            'corrections_applied': corrections or {},
            'steps_completed': []
        }
        
        # Step 1: Detect amount format
        if custom_format:
            format_info = custom_format
            logger.info("Using custom format specification")
        else:
            format_info = detect_amount_format(df)
        
        normalization_report['format_detected'] = format_info
        normalization_report['steps_completed'].append('format_detection')
        
        # Step 2: Normalize based on detected format
        if format_info['format_type'] == 'single_column':
            normalized_df = normalize_single_amount_column(df, format_info['amount_column'])
        elif format_info['format_type'] == 'debit_credit_columns':
            normalized_df = normalize_debit_credit_columns(
                df, format_info['debit_column'], format_info['credit_column']
            )
        else:
            raise AmountNormalizationError(f"Unsupported format type: {format_info['format_type']}")
        
        normalization_report['steps_completed'].append('amount_normalization')
        
        # Step 3: Apply corrections if specified
        if corrections:
            normalized_df = apply_amount_corrections(normalized_df, corrections)
            normalization_report['steps_completed'].append('corrections_applied')
        
        # Step 4: Validate the results
        validation_results = validate_amount_data(normalized_df)
        normalization_report['validation_results'] = validation_results
        normalization_report['steps_completed'].append('validation_completed')
        
        # Final status
        normalization_report['normalization_successful'] = validation_results['validation_passed']
        normalization_report['final_row_count'] = len(normalized_df)
        
        if normalization_report['normalization_successful']:
            logger.info("Amount normalization completed successfully")
        else:
            logger.warning(f"Amount normalization completed with issues: {validation_results['issues']}")
        
        return normalized_df, normalization_report
        
    except Exception as e:
        logger.error(f"Amount normalization failed: {str(e)}")
        raise AmountNormalizationError(f"Amount normalization failed: {str(e)}")