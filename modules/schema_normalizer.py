"""
Schema normalization module for standardizing column names and structure

File: modules/schema_normalizer.py
Path: financial_deduplicator/modules/schema_normalizer.py

This module handles the standardization of column names from various CSV formats
into a consistent schema that can be used throughout the application.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional
import logging
from fuzzywuzzy import fuzz

# Import configuration
from config.column_mappings import (
    STANDARD_COLUMNS, COLUMN_MAPPINGS, REQUIRED_COLUMNS, 
    OPTIONAL_COLUMNS, COLUMN_DTYPES
)

logger = logging.getLogger(__name__)


class SchemaNormalizationError(Exception):
    """Custom exception for schema normalization errors"""
    pass


def detect_column_mappings(df: pd.DataFrame, similarity_threshold: int = 80) -> Dict[str, str]:
    """
    Automatically detect which columns in the DataFrame map to standard columns
    
    Args:
        df: Input DataFrame
        similarity_threshold: Minimum similarity score for fuzzy matching (0-100)
        
    Returns:
        Dictionary mapping original column names to standard column names
        
    Raises:
        SchemaNormalizationError: If column detection fails
    """
    if df.empty:
        raise SchemaNormalizationError("Cannot detect column mappings on empty DataFrame")
    
    column_mappings = {}
    available_columns = df.columns.tolist()
    
    logger.info(f"Detecting column mappings for: {available_columns}")
    
    # First pass: exact matches (prioritize in order of importance)
    # Process in priority order to avoid conflicts - enhanced with new universal schema columns
    priority_order = [
        'transaction_date', 'payee_name', 'amount', 
        'description', 'details', 'transaction_type',
        'category', 'account_name', 'debit', 'credit'
    ]
    
    for standard_col in priority_order:
        if standard_col in COLUMN_MAPPINGS:
            variations = COLUMN_MAPPINGS[standard_col]
            for original_col in available_columns:
                # Skip if this original column is already mapped
                if original_col in column_mappings:
                    continue
                    
                if original_col in variations:
                    column_mappings[original_col] = standard_col
                    logger.info(f"Exact match: '{original_col}' -> '{standard_col}'")
                    break  # Move to next standard column
    
    # Second pass: fuzzy matching for unmapped columns
    unmapped_columns = [col for col in available_columns if col not in column_mappings]
    
    for original_col in unmapped_columns:
        best_match = None
        best_score = 0
        
        # Again, use priority order for fuzzy matching
        for standard_col in priority_order:
            # Skip if we already mapped this standard column
            if standard_col in column_mappings.values():
                continue
                
            if standard_col in COLUMN_MAPPINGS:
                variations = COLUMN_MAPPINGS[standard_col]
                for variation in variations:
                    score = fuzz.ratio(original_col.lower(), variation.lower())
                    if score > best_score and score >= similarity_threshold:
                        best_score = score
                        best_match = standard_col
        
        if best_match:
            column_mappings[original_col] = best_match
            logger.info(f"Fuzzy match: '{original_col}' -> '{best_match}' (score: {best_score})")
    
    # Log unmapped columns
    final_unmapped = [col for col in available_columns if col not in column_mappings]
    if final_unmapped:
        logger.warning(f"Unmapped columns: {final_unmapped}")
    
    return column_mappings


def apply_column_mappings(df: pd.DataFrame, column_mappings: Dict[str, str]) -> pd.DataFrame:
    """
    Apply column mappings to rename DataFrame columns
    
    Args:
        df: Input DataFrame
        column_mappings: Dictionary mapping original names to standard names
        
    Returns:
        DataFrame with renamed columns
    """
    # Create a copy to avoid modifying the original
    normalized_df = df.copy()
    
    # Apply the mappings
    rename_dict = {}
    for original_col, standard_col in column_mappings.items():
        if original_col in normalized_df.columns:
            # Handle multiple columns mapping to the same standard column
            if standard_col in rename_dict.values():
                logger.warning(f"Multiple columns mapping to '{standard_col}'. Using first occurrence.")
                continue
            rename_dict[original_col] = standard_col
    
    normalized_df = normalized_df.rename(columns=rename_dict)
    
    logger.info(f"Applied column mappings: {rename_dict}")
    
    return normalized_df


def add_missing_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add missing optional columns with default values
    
    Args:
        df: Input DataFrame
        
    Returns:
        DataFrame with all standard columns present
    """
    normalized_df = df.copy()
    
    # Add missing optional columns
    for col_name, default_value in OPTIONAL_COLUMNS.items():
        if col_name not in normalized_df.columns:
            normalized_df[col_name] = default_value
            logger.info(f"Added missing column '{col_name}' with default value: '{default_value}'")
    
    return normalized_df


def validate_required_columns(df: pd.DataFrame) -> List[str]:
    """
    Check if all required columns are present after normalization
    
    Args:
        df: DataFrame to validate
        
    Returns:
        List of missing required columns (empty if all present)
    """
    missing_columns = []
    
    for required_col in REQUIRED_COLUMNS:
        if required_col not in df.columns:
            missing_columns.append(required_col)
    
    if missing_columns:
        logger.error(f"Missing required columns: {missing_columns}")
    else:
        logger.info("All required columns are present")
    
    return missing_columns


def reorder_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Reorder columns to match standard schema order
    
    Args:
        df: Input DataFrame
        
    Returns:
        DataFrame with columns in standard order
    """
    # Define the preferred column order - enhanced with universal schema
    preferred_order = [
        'unique_id',
        'transaction_date', 
        'payee_name', 
        'amount', 
        'description',
        'details',                # NEW: Detailed transaction information
        'account_name',
        'transaction_type',       # NEW: Transaction type
        'category',
        'subcategory',
        'source_file',
        # Enhancement tracking columns
        'enhancement_status',     # NEW: Enhancement status
        'original_sources',       # NEW: Original source files
        'confidence_score'        # NEW: Enhancement confidence
    ]
    
    # Get columns that exist in the DataFrame
    existing_columns = [col for col in preferred_order if col in df.columns]
    
    # Add any additional columns that aren't in the preferred order
    additional_columns = [col for col in df.columns if col not in preferred_order]
    
    final_order = existing_columns + additional_columns
    
    reordered_df = df[final_order]
    
    logger.info(f"Reordered columns to: {final_order}")
    
    return reordered_df


def convert_column_types(df: pd.DataFrame) -> pd.DataFrame:
    """
    Convert columns to appropriate data types based on schema
    
    Args:
        df: Input DataFrame
        
    Returns:
        DataFrame with converted data types
    """
    converted_df = df.copy()
    conversion_log = []
    
    for col_name, target_dtype in COLUMN_DTYPES.items():
        if col_name in converted_df.columns:
            try:
                original_dtype = converted_df[col_name].dtype
                
                if target_dtype == 'datetime64[ns]':
                    # Special handling for dates
                    converted_df[col_name] = pd.to_datetime(
                        converted_df[col_name], 
                        infer_datetime_format=True,
                        errors='coerce'
                    )
                elif target_dtype == 'float64':
                    # Special handling for amounts
                    converted_df[col_name] = pd.to_numeric(
                        converted_df[col_name], 
                        errors='coerce'
                    )
                elif target_dtype == 'string':
                    # Convert to string, handling NaN values
                    converted_df[col_name] = converted_df[col_name].astype('string')
                
                conversion_log.append(f"'{col_name}': {original_dtype} -> {converted_df[col_name].dtype}")
                
            except Exception as e:
                logger.warning(f"Failed to convert column '{col_name}' to {target_dtype}: {str(e)}")
    
    if conversion_log:
        logger.info(f"Column type conversions: {conversion_log}")
    
    return converted_df


def validate_data_quality(df: pd.DataFrame) -> Dict[str, any]:
    """
    Validate data quality after normalization
    
    Args:
        df: Normalized DataFrame
        
    Returns:
        Dictionary with validation results
    """
    validation_results = {
        'total_rows': len(df),
        'issues': [],
        'warnings': []
    }
    
    # Check for required columns with null values
    for required_col in REQUIRED_COLUMNS:
        if required_col in df.columns:
            null_count = df[required_col].isnull().sum()
            if null_count > 0:
                issue = f"Column '{required_col}' has {null_count} null values"
                validation_results['issues'].append(issue)
                logger.warning(issue)
    
    # Check date column
    if 'transaction_date' in df.columns:
        invalid_dates = df['transaction_date'].isnull().sum()
        if invalid_dates > 0:
            warning = f"Found {invalid_dates} invalid/unparseable dates"
            validation_results['warnings'].append(warning)
            logger.warning(warning)
    
    # Check amount column
    if 'amount' in df.columns:
        non_numeric_amounts = df['amount'].isnull().sum()
        if non_numeric_amounts > 0:
            warning = f"Found {non_numeric_amounts} non-numeric amounts"
            validation_results['warnings'].append(warning)
            logger.warning(warning)
        
        # Check for zero amounts
        zero_amounts = (df['amount'] == 0).sum()
        if zero_amounts > 0:
            warning = f"Found {zero_amounts} transactions with zero amount"
            validation_results['warnings'].append(warning)
    
    # Summary
    validation_results['has_critical_issues'] = len(validation_results['issues']) > 0
    validation_results['has_warnings'] = len(validation_results['warnings']) > 0
    
    return validation_results


def normalize_schema(df: pd.DataFrame, 
                    custom_mappings: Optional[Dict[str, str]] = None,
                    similarity_threshold: int = 80) -> Tuple[pd.DataFrame, Dict[str, any]]:
    """
    Complete schema normalization pipeline
    
    Args:
        df: Input DataFrame
        custom_mappings: Optional custom column mappings to override detection
        similarity_threshold: Minimum similarity score for fuzzy matching
        
    Returns:
        Tuple of (normalized_df, normalization_report)
        
    Raises:
        SchemaNormalizationError: If normalization fails
    """
    try:
        logger.info("Starting schema normalization pipeline")
        
        normalization_report = {
            'original_columns': df.columns.tolist(),
            'original_row_count': len(df),
            'steps_completed': [],
            'column_mappings_applied': {},
            'missing_required_columns': [],
            'data_quality': {}
        }
        
        # Step 1: Detect column mappings
        if custom_mappings:
            column_mappings = custom_mappings
            logger.info("Using custom column mappings")
        else:
            column_mappings = detect_column_mappings(df, similarity_threshold)
        
        normalization_report['column_mappings_applied'] = column_mappings
        normalization_report['steps_completed'].append('column_mapping_detection')
        
        # Step 2: Apply column mappings
        normalized_df = apply_column_mappings(df, column_mappings)
        normalization_report['steps_completed'].append('column_mapping_application')
        
        # Step 3: Add missing optional columns
        normalized_df = add_missing_columns(normalized_df)
        normalization_report['steps_completed'].append('missing_columns_added')
        
        # Step 4: Validate required columns
        missing_required = validate_required_columns(normalized_df)
        normalization_report['missing_required_columns'] = missing_required
        
        if missing_required:
            raise SchemaNormalizationError(
                f"Missing required columns after normalization: {missing_required}"
            )
        
        normalization_report['steps_completed'].append('required_columns_validated')
        
        # Step 5: Convert data types
        normalized_df = convert_column_types(normalized_df)
        normalization_report['steps_completed'].append('data_types_converted')
        
        # Step 6: Reorder columns
        normalized_df = reorder_columns(normalized_df)
        normalization_report['steps_completed'].append('columns_reordered')
        
        # Step 7: Validate data quality
        data_quality = validate_data_quality(normalized_df)
        normalization_report['data_quality'] = data_quality
        normalization_report['steps_completed'].append('data_quality_validated')
        
        # Final report
        normalization_report['final_columns'] = normalized_df.columns.tolist()
        normalization_report['final_row_count'] = len(normalized_df)
        normalization_report['normalization_successful'] = True
        
        logger.info("Schema normalization completed successfully")
        
        return normalized_df, normalization_report
        
    except Exception as e:
        logger.error(f"Schema normalization failed: {str(e)}")
        raise SchemaNormalizationError(f"Schema normalization failed: {str(e)}")