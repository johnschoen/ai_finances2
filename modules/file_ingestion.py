"""
File ingestion module for reading and validating CSV files

File: modules/file_ingestion.py
Path: financial_deduplicator/modules/file_ingestion.py

This module handles the initial ingestion of CSV files including encoding detection,
file validation, and basic data reading with comprehensive error handling.
Enhanced with master file management for incremental transaction processing.
"""

import os
import pandas as pd
import chardet
from pathlib import Path
from typing import Tuple, Dict, Optional, List
import logging
import shutil
from datetime import datetime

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


# ========================================
# NEW MASTER FILE MANAGEMENT FUNCTIONS
# ========================================

def detect_transaction_year(df: pd.DataFrame, date_column: str = 'transaction_date') -> int:
    """
    Detect the primary year for transactions in a DataFrame
    
    Args:
        df: DataFrame with transactions
        date_column: Name of the date column
        
    Returns:
        Most common year in the transactions
        
    Raises:
        FileIngestionError: If year cannot be determined
    """
    try:
        # Ensure date column exists
        if date_column not in df.columns:
            # Try common date column variations
            date_candidates = ['Date', 'date', 'Transaction Date', 'trans_date', 'posting_date']
            for candidate in date_candidates:
                if candidate in df.columns:
                    date_column = candidate
                    break
            else:
                raise FileIngestionError(f"No date column found. Tried: {[date_column] + date_candidates}")
        
        # Convert to datetime if not already
        dates = pd.to_datetime(df[date_column], infer_datetime_format=True, errors='coerce')
        
        # Remove invalid dates
        valid_dates = dates.dropna()
        
        if len(valid_dates) == 0:
            raise FileIngestionError("No valid dates found in transaction data")
        
        # Get the most common year
        years = valid_dates.dt.year.value_counts()
        most_common_year = years.index[0]
        
        logger.info(f"Detected transaction year: {most_common_year} ({years.iloc[0]} transactions)")
        
        return int(most_common_year)
        
    except Exception as e:
        logger.error(f"Error detecting transaction year: {str(e)}")
        raise FileIngestionError(f"Could not detect transaction year: {str(e)}")


def get_master_file_path(year: int, data_directory: str = "data") -> str:
    """
    Get the path to the master file for a given year
    
    Args:
        year: Year for the master file
        data_directory: Base data directory
        
    Returns:
        Path to master file
    """
    data_path = Path(data_directory)
    year_path = data_path / str(year)
    master_file = year_path / f"master_transactions_{year}.csv"
    
    return str(master_file)


def get_backup_directory(year: int, data_directory: str = "data") -> str:
    """
    Get the backup directory path for a given year
    
    Args:
        year: Year for the backup directory
        data_directory: Base data directory
        
    Returns:
        Path to backup directory
    """
    data_path = Path(data_directory)
    year_path = data_path / str(year)
    backup_path = year_path / "backup"
    
    return str(backup_path)


def ensure_master_file_structure(year: int, data_directory: str = "data") -> Dict[str, str]:
    """
    Ensure the master file directory structure exists
    
    Args:
        year: Year to create structure for
        data_directory: Base data directory
        
    Returns:
        Dictionary with paths created
    """
    data_path = Path(data_directory)
    year_path = data_path / str(year)
    backup_path = year_path / "backup"
    
    # Create directories if they don't exist
    year_path.mkdir(parents=True, exist_ok=True)
    backup_path.mkdir(parents=True, exist_ok=True)
    
    paths = {
        'data_directory': str(data_path),
        'year_directory': str(year_path),
        'backup_directory': str(backup_path),
        'master_file_path': get_master_file_path(year, data_directory)
    }
    
    logger.info(f"Ensured directory structure for year {year}")
    
    return paths


def load_master_file(year: int, data_directory: str = "data") -> Tuple[Optional[pd.DataFrame], Dict[str, any]]:
    """
    Load the master file for a given year
    
    Args:
        year: Year to load master file for
        data_directory: Base data directory
        
    Returns:
        Tuple of (DataFrame or None, metadata dict)
    """
    master_file_path = get_master_file_path(year, data_directory)
    
    load_info = {
        'master_file_path': master_file_path,
        'file_exists': False,
        'row_count': 0,
        'load_successful': False,
        'load_timestamp': pd.Timestamp.now()
    }
    
    try:
        if not os.path.exists(master_file_path):
            logger.info(f"Master file does not exist: {master_file_path}")
            load_info['file_exists'] = False
            return None, load_info
        
        # Load the master file
        master_df = pd.read_csv(master_file_path)
        
        load_info.update({
            'file_exists': True,
            'row_count': len(master_df),
            'column_count': len(master_df.columns),
            'column_names': master_df.columns.tolist(),
            'load_successful': True
        })
        
        logger.info(f"Loaded master file: {master_file_path} ({len(master_df)} transactions)")
        
        return master_df, load_info
        
    except Exception as e:
        error_msg = f"Error loading master file {master_file_path}: {str(e)}"
        logger.error(error_msg)
        load_info['error'] = error_msg
        return None, load_info


def backup_master_file(year: int, data_directory: str = "data") -> Optional[str]:
    """
    Create a backup of the master file before updating
    
    Args:
        year: Year of master file to backup
        data_directory: Base data directory
        
    Returns:
        Path to backup file or None if no master file exists
        
    Raises:
        FileIngestionError: If backup fails
    """
    master_file_path = get_master_file_path(year, data_directory)
    
    if not os.path.exists(master_file_path):
        logger.info(f"No master file to backup: {master_file_path}")
        return None
    
    try:
        # Ensure backup directory exists
        backup_dir = get_backup_directory(year, data_directory)
        Path(backup_dir).mkdir(parents=True, exist_ok=True)
        
        # Create timestamped backup filename
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_filename = f"master_transactions_{year}_backup_{timestamp}.csv"
        backup_path = os.path.join(backup_dir, backup_filename)
        
        # Copy the file
        shutil.copy2(master_file_path, backup_path)
        
        logger.info(f"Created backup: {backup_path}")
        
        # Clean up old backups (keep only last 5)
        cleanup_old_backups(year, data_directory, keep_count=5)
        
        return backup_path
        
    except Exception as e:
        error_msg = f"Failed to backup master file: {str(e)}"
        logger.error(error_msg)
        raise FileIngestionError(error_msg)


def cleanup_old_backups(year: int, data_directory: str = "data", keep_count: int = 5):
    """
    Clean up old backup files, keeping only the most recent ones
    
    Args:
        year: Year to clean up backups for
        data_directory: Base data directory
        keep_count: Number of backups to keep
    """
    try:
        backup_dir = Path(get_backup_directory(year, data_directory))
        
        if not backup_dir.exists():
            return
        
        # Find all backup files for this year
        pattern = f"master_transactions_{year}_backup_*.csv"
        backup_files = list(backup_dir.glob(pattern))
        
        if len(backup_files) <= keep_count:
            return
        
        # Sort by modification time (newest first)
        backup_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
        
        # Remove oldest files
        files_to_remove = backup_files[keep_count:]
        
        for file_path in files_to_remove:
            file_path.unlink()
            logger.info(f"Removed old backup: {file_path.name}")
        
        logger.info(f"Cleaned up {len(files_to_remove)} old backup files")
        
    except Exception as e:
        logger.warning(f"Error cleaning up old backups: {str(e)}")


def save_master_file(df: pd.DataFrame, year: int, data_directory: str = "data", create_backup: bool = True) -> Dict[str, any]:
    """
    Save DataFrame as the master file for a given year
    
    Args:
        df: DataFrame to save
        year: Year for the master file
        data_directory: Base data directory
        create_backup: Whether to backup existing master file first
        
    Returns:
        Dictionary with save operation details
        
    Raises:
        FileIngestionError: If save fails
    """
    try:
        # Ensure directory structure exists
        paths = ensure_master_file_structure(year, data_directory)
        master_file_path = paths['master_file_path']
        
        save_info = {
            'master_file_path': master_file_path,
            'backup_created': False,
            'backup_path': None,
            'save_successful': False,
            'row_count': len(df),
            'save_timestamp': pd.Timestamp.now()
        }
        
        # Create backup if requested and master file exists
        if create_backup:
            backup_path = backup_master_file(year, data_directory)
            if backup_path:
                save_info['backup_created'] = True
                save_info['backup_path'] = backup_path
        
        # Add metadata columns if not present
        if 'date_added' not in df.columns:
            df['date_added'] = pd.Timestamp.now()
        
        if 'last_updated' not in df.columns:
            df['last_updated'] = pd.Timestamp.now()
        
        # Save the DataFrame
        df.to_csv(master_file_path, index=False)
        
        save_info['save_successful'] = True
        
        logger.info(f"Saved master file: {master_file_path} ({len(df)} transactions)")
        
        return save_info
        
    except Exception as e:
        error_msg = f"Failed to save master file: {str(e)}"
        logger.error(error_msg)
        raise FileIngestionError(error_msg)


def merge_with_master_file(new_df: pd.DataFrame, 
                          year: int, 
                          data_directory: str = "data",
                          source_filename: str = "unknown") -> Tuple[pd.DataFrame, Dict[str, any]]:
    """
    Merge new transactions with existing master file
    
    Args:
        new_df: DataFrame with new transactions
        year: Year for the master file
        data_directory: Base data directory
        source_filename: Name of source file for tracking
        
    Returns:
        Tuple of (merged_df, merge_report)
    """
    try:
        merge_report = {
            'new_transactions': len(new_df),
            'existing_transactions': 0,
            'final_transactions': 0,
            'master_file_existed': False,
            'source_filename': source_filename,
            'merge_timestamp': pd.Timestamp.now()
        }
        
        # Load existing master file
        master_df, load_info = load_master_file(year, data_directory)
        
        if master_df is not None:
            merge_report['master_file_existed'] = True
            merge_report['existing_transactions'] = len(master_df)
            
            # Add source file tracking to new transactions
            if 'source_file' not in new_df.columns:
                new_df['source_file'] = source_filename
            
            # Combine dataframes
            merged_df = pd.concat([master_df, new_df], ignore_index=True)
            
            logger.info(f"Merged {len(new_df)} new transactions with {len(master_df)} existing")
            
        else:
            # No existing master file, new_df becomes the master
            merged_df = new_df.copy()
            if 'source_file' not in merged_df.columns:
                merged_df['source_file'] = source_filename
            
            logger.info(f"Created new master file with {len(new_df)} transactions")
        
        merge_report['final_transactions'] = len(merged_df)
        
        return merged_df, merge_report
        
    except Exception as e:
        error_msg = f"Failed to merge with master file: {str(e)}"
        logger.error(error_msg)
        raise FileIngestionError(error_msg)


def get_master_file_info(year: int, data_directory: str = "data") -> Dict[str, any]:
    """
    Get information about a master file without loading it
    
    Args:
        year: Year to get info for
        data_directory: Base data directory
        
    Returns:
        Dictionary with master file information
    """
    master_file_path = get_master_file_path(year, data_directory)
    
    info = {
        'year': year,
        'master_file_path': master_file_path,
        'exists': False,
        'file_size_bytes': 0,
        'file_size_kb': 0,
        'modified_timestamp': None,
        'backup_count': 0
    }
    
    try:
        if os.path.exists(master_file_path):
            stat_info = os.stat(master_file_path)
            info.update({
                'exists': True,
                'file_size_bytes': stat_info.st_size,
                'file_size_kb': round(stat_info.st_size / 1024, 2),
                'modified_timestamp': pd.Timestamp.fromtimestamp(stat_info.st_mtime)
            })
        
        # Count backup files
        backup_dir = Path(get_backup_directory(year, data_directory))
        if backup_dir.exists():
            pattern = f"master_transactions_{year}_backup_*.csv"
            backup_files = list(backup_dir.glob(pattern))
            info['backup_count'] = len(backup_files)
        
    except Exception as e:
        logger.warning(f"Error getting master file info: {str(e)}")
        info['error'] = str(e)
    
    return info