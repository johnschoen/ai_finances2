"""
File ingestion module for reading and validating CSV files

File: modules/file_ingestion.py
Path: financial_deduplicator/modules/file_ingestion.py

This module handles the initial ingestion of CSV files including encoding detection,
file validation, and basic data reading with comprehensive error handling.
"""

import os
import pandas as pd
import chardet
from pathlib import Path
from typing import Tuple, Dict, Optional
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class FileIngestionError(Exception):
    """Custom exception for file ingestion errors"""
    pass


def detect_encoding(file_path: str) -> str:
    """
    Detect the encoding of a file using chardet
    
    Args:
        file_path: Path to the file
        
    Returns:
        Detected encoding string
        
    Raises:
        FileIngestionError: If encoding detection fails
    """
    try:
        with open(file_path, 'rb') as file:
            raw_data = file.read()
            result = chardet.detect(raw_data)
            encoding = result['encoding']
            confidence = result['confidence']
            
            logger.info(f"Detected encoding: {encoding} (confidence: {confidence:.2f})")
            
            # Fallback to utf-8 if confidence is too low
            if confidence < 0.7:
                logger.warning(f"Low confidence encoding detection. Falling back to utf-8")
                return 'utf-8'
                
            return encoding
            
    except Exception as e:
        logger.error(f"Error detecting encoding for {file_path}: {str(e)}")
        raise FileIngestionError(f"Could not detect file encoding: {str(e)}")


def validate_csv_file(file_path: str) -> Dict[str, any]:
    """
    Perform basic validation on a CSV file
    
    Args:
        file_path: Path to the CSV file
        
    Returns:
        Dictionary with validation results
        
    Raises:
        FileIngestionError: If file validation fails
    """
    if not os.path.exists(file_path):
        raise FileIngestionError(f"File does not exist: {file_path}")
        
    if not file_path.lower().endswith('.csv'):
        raise FileIngestionError(f"File is not a CSV: {file_path}")
        
    file_stats = os.stat(file_path)
    file_size = file_stats.st_size
    
    # Check if file is empty
    if file_size == 0:
        raise FileIngestionError(f"File is empty: {file_path}")
        
    # Check if file is too large (>10MB)
    if file_size > 10 * 1024 * 1024:
        raise FileIngestionError(f"File is too large (>10MB): {file_path}")
        
    validation_result = {
        'file_path': file_path,
        'file_size_bytes': file_size,
        'file_size_kb': round(file_size / 1024, 2),
        'is_valid': True,
        'validation_timestamp': pd.Timestamp.now()
    }
    
    logger.info(f"File validation passed: {file_path} ({validation_result['file_size_kb']} KB)")
    
    return validation_result


def read_csv_with_encoding_detection(file_path: str, **kwargs) -> pd.DataFrame:
    """
    Read a CSV file with automatic encoding detection
    
    Args:
        file_path: Path to the CSV file
        **kwargs: Additional arguments to pass to pd.read_csv
        
    Returns:
        DataFrame with the CSV data
        
    Raises:
        FileIngestionError: If file reading fails
    """
    try:
        # First, detect the encoding
        encoding = detect_encoding(file_path)
        
        # Default pandas read_csv parameters
        default_params = {
            'encoding': encoding,
            'skipinitialspace': True,
            'na_values': ['', 'N/A', 'NULL', 'null', 'None'],
            'keep_default_na': True
        }
        
        # Merge with user-provided parameters
        params = {**default_params, **kwargs}
        
        # Read the CSV
        df = pd.read_csv(file_path, **params)
        
        # Basic validation of the dataframe
        if df.empty:
            raise FileIngestionError(f"CSV file contains no data: {file_path}")
            
        logger.info(f"Successfully read CSV: {file_path} ({len(df)} rows, {len(df.columns)} columns)")
        
        return df
        
    except pd.errors.EmptyDataError:
        raise FileIngestionError(f"CSV file is empty or contains no valid data: {file_path}")
    except pd.errors.ParserError as e:
        raise FileIngestionError(f"Error parsing CSV file {file_path}: {str(e)}")
    except Exception as e:
        raise FileIngestionError(f"Unexpected error reading CSV file {file_path}: {str(e)}")


def extract_metadata(file_path: str) -> Dict[str, any]:
    """
    Extract metadata from a file
    
    Args:
        file_path: Path to the file
        
    Returns:
        Dictionary with file metadata
    """
    path_obj = Path(file_path)
    file_stats = os.stat(file_path)
    
    metadata = {
        'filename': path_obj.name,
        'file_stem': path_obj.stem,
        'file_extension': path_obj.suffix,
        'full_path': str(path_obj.absolute()),
        'file_size_bytes': file_stats.st_size,
        'created_timestamp': pd.Timestamp.fromtimestamp(file_stats.st_ctime),
        'modified_timestamp': pd.Timestamp.fromtimestamp(file_stats.st_mtime),
        'ingestion_timestamp': pd.Timestamp.now()
    }
    
    return metadata


def ingest_csv_file(file_path: str, **kwargs) -> Tuple[pd.DataFrame, Dict[str, any]]:
    """
    Complete ingestion pipeline for a CSV file
    
    Args:
        file_path: Path to the CSV file
        **kwargs: Additional arguments to pass to pd.read_csv
        
    Returns:
        Tuple of (DataFrame, metadata_dict)
        
    Raises:
        FileIngestionError: If any step in the ingestion process fails
    """
    try:
        # Step 1: Validate the file
        validation_result = validate_csv_file(file_path)
        
        # Step 2: Extract metadata
        metadata = extract_metadata(file_path)
        
        # Step 3: Read the CSV data
        df = read_csv_with_encoding_detection(file_path, **kwargs)
        
        # Step 4: Add source file information to metadata
        metadata.update(validation_result)
        metadata['row_count'] = len(df)
        metadata['column_count'] = len(df.columns)
        metadata['column_names'] = df.columns.tolist()
        
        logger.info(f"File ingestion completed successfully: {file_path}")
        
        return df, metadata
        
    except Exception as e:
        logger.error(f"File ingestion failed for {file_path}: {str(e)}")
        raise


# Convenience function for batch processing
def ingest_multiple_csv_files(file_paths: list, **kwargs) -> Dict[str, Tuple[pd.DataFrame, Dict[str, any]]]:
    """
    Ingest multiple CSV files
    
    Args:
        file_paths: List of file paths
        **kwargs: Additional arguments to pass to pd.read_csv
        
    Returns:
        Dictionary mapping file paths to (DataFrame, metadata) tuples
    """
    results = {}
    failed_files = []
    
    for file_path in file_paths:
        try:
            df, metadata = ingest_csv_file(file_path, **kwargs)
            results[file_path] = (df, metadata)
        except FileIngestionError as e:
            logger.error(f"Failed to ingest {file_path}: {str(e)}")
            failed_files.append((file_path, str(e)))
    
    if failed_files:
        logger.warning(f"Failed to ingest {len(failed_files)} files out of {len(file_paths)}")
        
    return results