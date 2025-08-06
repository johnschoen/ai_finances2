"""
Deduplication engine module - orchestrates the complete deduplication pipeline

File: modules/deduplication_engine.py
Path: financial_deduplicator/modules/deduplication_engine.py

This module coordinates all other modules to provide a complete financial transaction
deduplication and consolidation system. Enhanced for master file workflow with
incremental transaction processing.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Tuple, Optional, Any, Set
from datetime import datetime, timedelta
from pathlib import Path
import uuid
from collections import defaultdict

from modules.file_ingestion import (
    ingest_csv_file, detect_transaction_year, load_master_file,
    save_master_file, merge_with_master_file, get_master_file_info
)
from modules.schema_normalizer import normalize_schema
from modules.amount_normalizer import normalize_amounts
from modules.payee_consolidator import consolidate_payees
from modules.ai_assistant import create_ai_assistant
from modules.category_manager import CategoryManager
from utils.helpers import generate_unique_id, add_processing_metadata

import os
from pathlib import Path

logger = logging.getLogger(__name__)

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # If python-dotenv is not installed, try manual loading
    env_file = Path('.env')
    if env_file.exists():
        with open(env_file) as f:
            for line in f:
                if '=' in line and not line.startswith('#'):
                    key, value = line.strip().split('=', 1)
                    os.environ[key] = value

class DeduplicationEngineError(Exception):
    """Custom exception for deduplication engine errors"""
    pass


class DeduplicationResult:
    """Container for deduplication results - Enhanced for master file workflow"""
    
    def __init__(self):
        self.processed_file = None  # Single file instead of multiple
        self.source_filename = ""
        self.detected_year = None
        self.master_file_existed = False
        self.total_original_transactions = 0
        self.total_new_transactions = 0
        self.total_master_transactions = 0
        self.total_final_transactions = 0
        self.duplicates_found = []
        self.duplicates_removed = 0
        self.payees_consolidated = 0
        self.transactions_categorized = 0
        self.transactions_auto_categorized = 0
        self.processing_steps = []
        self.errors = []
        self.warnings = []
        self.processing_time = 0.0
        self.final_dataframe = None
        self.backup_created = False
        self.backup_path = None
        
    def add_step(self, step_name: str, details: Dict[str, Any]):
        """Add a processing step with details"""
        self.processing_steps.append({
            'step': step_name,
            'timestamp': datetime.now().isoformat(),
            'details': details
        })
        
    def add_error(self, error_message: str, step: str = None):
        """Add an error message"""
        self.errors.append({
            'message': error_message,
            'step': step,
            'timestamp': datetime.now().isoformat()
        })
        
    def add_warning(self, warning_message: str, step: str = None):
        """Add a warning message"""
        self.warnings.append({
            'message': warning_message,
            'step': step,
            'timestamp': datetime.now().isoformat()
        })
        
    def get_summary(self) -> Dict[str, Any]:
        """Get a summary of the deduplication results"""
        return {
            'source_file': self.source_filename,
            'detected_year': self.detected_year,
            'master_file_existed': self.master_file_existed,
            'new_transactions_added': self.total_new_transactions,
            'total_master_transactions': self.total_master_transactions,
            'final_transactions': self.total_final_transactions,
            'duplicates_removed': self.duplicates_removed,
            'payees_consolidated': self.payees_consolidated,
            'transactions_categorized': self.transactions_categorized,
            'auto_categorized': self.transactions_auto_categorized,
            'processing_time_seconds': self.processing_time,
            'steps_completed': len(self.processing_steps),
            'errors': len(self.errors),
            'warnings': len(self.warnings),
            'backup_created': self.backup_created,
            'success': len(self.errors) == 0 and self.final_dataframe is not None
        }


class DeduplicationEngine:
    """Main deduplication engine class - Enhanced for master file workflow"""
    
    def __init__(self, 
                 data_directory: str = "data",
                 ai_provider: str = None,
                 enable_ai: bool = True):
        """
        Initialize the deduplication engine
        
        Args:
            data_directory: Directory for data storage
            ai_provider: AI provider ('anthropic' or 'openai')
            enable_ai: Whether to enable AI assistance
        """
        self.data_directory = Path(data_directory)
        self.data_directory.mkdir(exist_ok=True)
        
        self.enable_ai = enable_ai
        self.ai_assistant = None
        
        # Initialize AI assistant if enabled
        if enable_ai:
            try:
                self.ai_assistant = create_ai_assistant(provider=ai_provider)
                logger.info(f"AI assistant initialized: {self.ai_assistant.provider}")
            except Exception as e:
                logger.warning(f"Failed to initialize AI assistant: {str(e)}")
                self.enable_ai = False
        
        # Initialize category manager
        self.category_manager = CategoryManager(
            data_directory=str(self.data_directory),
            ai_assistant=self.ai_assistant
        )
        
        logger.info("Deduplication engine initialized for master file workflow")
    
    def process_single_file_update(self, 
                                  file_path: str,
                                  duplicate_detection_config: Optional[Dict[str, Any]] = None) -> DeduplicationResult:
        """
        Process a single CSV file and update the master file
        
        Args:
            file_path: Path to CSV file to process
            duplicate_detection_config: Configuration for duplicate detection
            
        Returns:
            DeduplicationResult with complete processing results
        """
        start_time = datetime.now()
        result = DeduplicationResult()
        
        logger.info(f"Starting single file processing: {file_path}")
        
        try:
            # Step 1: Load and validate the file
            try:
                new_df, file_metadata = ingest_csv_file(file_path)
                result.processed_file = file_metadata
                result.source_filename = file_metadata['filename']
                result.total_new_transactions = len(new_df)
                
                logger.info(f"Loaded file: {result.source_filename} ({len(new_df)} transactions)")
                
            except Exception as e:
                error_msg = f"Failed to load file {file_path}: {str(e)}"
                result.add_error(error_msg, "file_ingestion")
                logger.error(error_msg)
                result.processing_time = (datetime.now() - start_time).total_seconds()
                return result
            
            result.add_step("file_ingestion", {
                "filename": result.source_filename,
                "rows_loaded": len(new_df),
                "columns": new_df.columns.tolist()
            })
            

            # Step 2: Detect transaction year (use original column names)
            try:
                detected_year = detect_transaction_year(new_df)
                result.detected_year = detected_year
                
                result.add_step("year_detection", {
                    "detected_year": detected_year
                })
                
            except Exception as e:
                error_msg = f"Failed to detect transaction year: {str(e)}"
                result.add_error(error_msg, "year_detection")
                logger.error(error_msg)
                result.processing_time = (datetime.now() - start_time).total_seconds()
                return result  
              # Step 3: Load existing master file
            try:
                master_df, load_info = load_master_file(detected_year, str(self.data_directory))
                
                if master_df is not None:
                    result.master_file_existed = True
                    result.total_master_transactions = len(master_df)
                    logger.info(f"Loaded existing master file: {len(master_df)} transactions")
                else:
                    result.master_file_existed = False
                    result.total_master_transactions = 0
                    logger.info("No existing master file found - will create new one")
                
                result.add_step("master_file_loading", {
                    "master_existed": result.master_file_existed,
                    "master_transactions": result.total_master_transactions,
                    "master_file_path": load_info.get('master_file_path')
                })
                
            except Exception as e:
                error_msg = f"Failed to load master file: {str(e)}"
                result.add_error(error_msg, "master_file_loading")
                logger.error(error_msg)
                result.processing_time = (datetime.now() - start_time).total_seconds()
                return result
            
            # Step 4: Schema normalization
            try:
                normalized_df, norm_report = normalize_schema(new_df)
                
                if not norm_report['normalization_successful']:
                    result.add_warning("Schema normalization issues", "schema_normalization")
                
                result.add_step("schema_normalization", {
                    "normalization_successful": norm_report['normalization_successful'],
                    "column_mappings": norm_report.get('column_mappings_applied', {})
                })
                
                # NOW do multi-year analysis (after column is renamed to 'transaction_date')
                if 'transaction_date' in normalized_df.columns:
                    normalized_df['transaction_date'] = pd.to_datetime(normalized_df['transaction_date'], errors='coerce')
                    valid_dates = normalized_df['transaction_date'].dropna()
                    
                    if len(valid_dates) > 0:
                        years_in_data = valid_dates.dt.year.value_counts().sort_index()
                        
                        if len(years_in_data) > 1:
                            result.add_warning(
                                f"Multiple years detected: {dict(years_in_data)}. All transactions saved to {result.detected_year} master file.", 
                                "multi_year_analysis"
                            )
                            logger.warning(f"Multi-year file: {dict(years_in_data)} -> using {result.detected_year} master")
                
            except Exception as e:
                error_msg = f"Schema normalization failed: {str(e)}"
                result.add_error(error_msg, "schema_normalization")
                logger.error(error_msg)
                result.processing_time = (datetime.now() - start_time).total_seconds()
                return result
            
            # Step 5: Amount normalization
            try:
                amount_normalized_df, amount_report = normalize_amounts(normalized_df)
                
                if not amount_report['normalization_successful']:
                    result.add_warning("Amount normalization issues", "amount_normalization")
                
                result.add_step("amount_normalization", {
                    "normalization_successful": amount_report['normalization_successful']
                })
                
            except Exception as e:
                error_msg = f"Amount normalization failed: {str(e)}"
                result.add_error(error_msg, "amount_normalization")
                logger.error(error_msg)
                result.processing_time = (datetime.now() - start_time).total_seconds()
                return result
            
            # Step 6: Add processing metadata
            processed_df = add_processing_metadata(
                amount_normalized_df, 
                result.source_filename
            )
            
            # Step 7: Merge with master file (if exists)
            try:
                if master_df is not None:
                    # Combine for duplicate detection - include recent master transactions
                    days_back = 90  # Look back 90 days for duplicates
                    cutoff_date = pd.Timestamp.now() - pd.Timedelta(days=days_back)
                    
                    if 'transaction_date' in master_df.columns:
                        master_df['transaction_date'] = pd.to_datetime(master_df['transaction_date'], errors='coerce')
                        processed_df['transaction_date'] = pd.to_datetime(processed_df['transaction_date'], errors='coerce')
                        recent_master = master_df[master_df['transaction_date'] >= cutoff_date]
                    else:
                        recent_master = master_df  # Use all if no date column
                    
                    # Combine for duplicate detection
                    combined_for_dupes = pd.concat([recent_master, processed_df], ignore_index=True)
                    
                    logger.info(f"Combined {len(processed_df)} new + {len(recent_master)} recent master transactions for duplicate detection")
                else:
                    combined_for_dupes = processed_df.copy()
                    logger.info("No master file - checking duplicates within new transactions only")
                
                result.add_step("data_preparation", {
                    "transactions_for_duplicate_detection": len(combined_for_dupes),
                    "new_transactions": len(processed_df),
                    "recent_master_transactions": len(recent_master) if master_df is not None else 0
                })
                
            except Exception as e:
                error_msg = f"Failed to prepare data for duplicate detection: {str(e)}"
                result.add_error(error_msg, "data_preparation")
                logger.error(error_msg)
                result.processing_time = (datetime.now() - start_time).total_seconds()
                return result
            
            # Step 8: Payee consolidation (on combined data)
            try:
                consolidated_df, payee_report = consolidate_payees(combined_for_dupes)
                result.payees_consolidated = payee_report.get('payees_consolidated', 0)
                
                result.add_step("payee_consolidation", {
                    "original_payees": payee_report.get('original_unique_payees', 0),
                    "final_payees": payee_report.get('final_unique_payees', 0),
                    "payees_consolidated": result.payees_consolidated
                })
                
            except Exception as e:
                error_msg = f"Payee consolidation failed: {str(e)}"
                result.add_error(error_msg, "payee_consolidation")
                consolidated_df = combined_for_dupes.copy()
            
            # Step 9: Generate unique IDs
            consolidated_df['unique_id'] = consolidated_df.apply(
                lambda row: generate_unique_id(row.to_dict()), axis=1
            )
            
            # Step 10: AI-powered duplicate detection
            duplicates_found = self._find_duplicates_with_ai(
                consolidated_df, 
                duplicate_detection_config or {},
                master_existed=master_df is not None
            )
            
            result.duplicates_found = duplicates_found
            result.add_step("duplicate_detection", {
                "potential_duplicate_groups": len(duplicates_found),
                "ai_enabled": self.enable_ai,
                "detection_method": "ai_batch" if self.enable_ai else "rule_based"
            })
            
            # Step 11: Mark duplicates (don't remove yet - let user review)
            final_df = consolidated_df.copy()
            final_df['is_potential_duplicate'] = False
            final_df['duplicate_group_id'] = None
            
            # Mark potential duplicates
            for i, duplicate_group in enumerate(duplicates_found):
                for dup_info in duplicate_group.get('transactions', []):
                    if 'index' in dup_info:
                        final_df.at[dup_info['index'], 'is_potential_duplicate'] = True
                        final_df.at[dup_info['index'], 'duplicate_group_id'] = f"group_{i+1}"
            
            # Step 12: Categorization (using learning system)
            try:
                categorized_df = self.category_manager.bulk_categorize_transactions(
                    final_df,
                    use_ai=False
                )
                
                # Count auto-categorized vs uncategorized
                auto_categorized = len(categorized_df[categorized_df['category_source'] == 'learned_mapping'])
                result.transactions_auto_categorized = auto_categorized
                result.transactions_categorized = len(categorized_df)
                
                result.add_step("categorization", {
                    "total_transactions": result.transactions_categorized,
                    "auto_categorized": result.transactions_auto_categorized,
                    "uncategorized": result.transactions_categorized - result.transactions_auto_categorized,
                    "ai_enabled": False  # We're using human learning system
                })
                
                final_df = categorized_df
                
            except Exception as e:
                error_msg = f"Categorization failed: {str(e)}"
                result.add_error(error_msg, "categorization")
                # Continue without categorization
            
            # Step 13: Separate new transactions from master for final merge
            if master_df is not None:
                # Final_df contains both master and new - separate them
                new_transaction_mask = final_df['source_file'] == result.source_filename
                new_transactions_processed = final_df[new_transaction_mask].copy()
                
                # Merge properly with original master
                final_merged_df, merge_report = merge_with_master_file(
                    new_transactions_processed, 
                    detected_year, 
                    str(self.data_directory),
                    result.source_filename
                )
                
                result.add_step("final_merge", {
                    "new_transactions_added": len(new_transactions_processed),
                    "final_total": len(final_merged_df)
                })
                
                final_df = final_merged_df
            
            # Step 14: Save to master file
            try:
                save_info = save_master_file(
                    final_df, 
                    detected_year, 
                    str(self.data_directory), 
                    create_backup=result.master_file_existed
                )
                
                result.backup_created = save_info.get('backup_created', False)
                result.backup_path = save_info.get('backup_path')
                
                result.add_step("master_file_save", {
                    "save_successful": save_info['save_successful'],
                    "backup_created": result.backup_created,
                    "final_row_count": save_info['row_count']
                })
                
            except Exception as e:
                error_msg = f"Failed to save master file: {str(e)}"
                result.add_error(error_msg, "master_file_save")
                logger.error(error_msg)
            
            # Step 15: Final cleanup and validation
            final_df = self._final_cleanup(final_df)
            result.total_final_transactions = len(final_df)
            result.final_dataframe = final_df
            
            result.add_step("final_cleanup", {
                "final_transaction_count": result.total_final_transactions
            })
            
            # Calculate processing time
            end_time = datetime.now()
            result.processing_time = (end_time - start_time).total_seconds()
            
            logger.info(f"Single file processing completed in {result.processing_time:.2f} seconds")
            logger.info(f"Added {result.total_new_transactions} new transactions to master file")
            
            return result
            
        except Exception as e:
            error_msg = f"Single file processing failed: {str(e)}"
            result.add_error(error_msg, "pipeline")
            logger.error(error_msg)
            
            # Calculate partial processing time
            end_time = datetime.now()
            result.processing_time = (end_time - start_time).total_seconds()
            
            return result
    
    def _find_duplicates_with_ai(self, 
                                df: pd.DataFrame, 
                                config: Dict[str, Any],
                                master_existed: bool = False) -> List[Dict[str, Any]]:
        """
        Find potential duplicate transactions using AI (single batch approach)
        
        Args:
            df: DataFrame with all transactions (master + new)
            config: Duplicate detection configuration
            master_existed: Whether a master file existed (affects strategy)
            
        Returns:
            List of potential duplicate groups
        """
        duplicates = []
        
        logger.info(f"Starting AI duplicate detection on {len(df)} transactions")
        
        # Use AI for intelligent duplicate detection if available
        if self.enable_ai and self.ai_assistant:
            try:
                # Convert DataFrame to list of dictionaries for AI
                transactions_list = df.to_dict('records')
                
                # Single batch AI call for all transactions
                ai_duplicates = self.ai_assistant.identify_potential_duplicates(transactions_list)
                
                for ai_duplicate in ai_duplicates:
                    if ai_duplicate.confidence > 0.7:  # High confidence threshold
                        duplicate_info = {
                            'type': 'ai_detected',
                            'confidence': ai_duplicate.confidence,
                            'reasoning': ai_duplicate.reasoning,
                            'transactions': ai_duplicate.metadata.get('transactions', []),
                            'detection_method': 'ai_batch_processing'
                        }
                        duplicates.append(duplicate_info)
                        
                logger.info(f"AI identified {len(duplicates)} potential duplicate groups")
                        
            except Exception as e:
                logger.warning(f"AI duplicate detection failed: {str(e)}")
                # Fall back to rule-based detection
                duplicates = self._find_rule_based_duplicates(df, config)
        else:
            # Use rule-based duplicate detection
            duplicates = self._find_rule_based_duplicates(df, config)
        
        return duplicates
    
    def _find_rule_based_duplicates(self, 
                                   df: pd.DataFrame, 
                                   config: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Find duplicates using rule-based logic (fallback method)
        
        Args:
            df: DataFrame with transactions
            config: Duplicate detection configuration
            
        Returns:
            List of duplicate groups found by rules
        """
        duplicates = []
        
        # Configuration defaults
        date_tolerance_days = config.get('date_tolerance_days', 1)
        amount_tolerance = config.get('amount_tolerance', 0.01)
        payee_similarity_threshold = config.get('payee_similarity_threshold', 0.85)
        
        logger.info(f"Using rule-based duplicate detection")
        
        # Group by similar amounts first for efficiency
        amount_groups = df.groupby(df['amount'].round(2))
        
        for amount, amount_group in amount_groups:
            if len(amount_group) < 2:
                continue
            
            # Find rule-based duplicates within this amount group
            group_duplicates = self._find_duplicates_in_group(
                amount_group, 
                date_tolerance_days, 
                amount_tolerance, 
                payee_similarity_threshold
            )
            
            duplicates.extend(group_duplicates)
        
        logger.info(f"Rule-based detection found {len(duplicates)} potential duplicate groups")
        
        return duplicates
    
    def _find_duplicates_in_group(self, 
                                 amount_group: pd.DataFrame,
                                 date_tolerance_days: int,
                                 amount_tolerance: float,
                                 payee_similarity_threshold: float) -> List[Dict[str, Any]]:
        """
        Find duplicates within a group of similar-amount transactions
        
        Args:
            amount_group: Group of transactions with similar amounts
            date_tolerance_days: Days tolerance for date matching
            amount_tolerance: Amount tolerance for matching
            payee_similarity_threshold: Payee name similarity threshold
            
        Returns:
            List of duplicate groups found by rules
        """
        duplicates = []
        processed_indices = set()
        
        for i, row1 in amount_group.iterrows():
            if i in processed_indices:
                continue
                
            potential_group = [{'index': i, 'transaction': row1.to_dict()}]
            
            for j, row2 in amount_group.iterrows():
                if j <= i or j in processed_indices:
                    continue
                
                # Check if transactions are similar enough to be duplicates
                if self._transactions_are_similar(
                    row1, row2, 
                    date_tolerance_days, 
                    amount_tolerance, 
                    payee_similarity_threshold
                ):
                    potential_group.append({'index': j, 'transaction': row2.to_dict()})
                    processed_indices.add(j)
            
            if len(potential_group) > 1:
                duplicate_info = {
                    'type': 'rule_based',
                    'confidence': 0.8,  # Medium confidence for rule-based
                    'reasoning': 'Similar date, amount, and payee detected by rules',
                    'transactions': potential_group,
                    'detection_method': 'rule_based_similarity'
                }
                duplicates.append(duplicate_info)
                processed_indices.add(i)
        
        return duplicates
    
    def _transactions_are_similar(self, 
                                row1: pd.Series, 
                                row2: pd.Series,
                                date_tolerance_days: int,
                                amount_tolerance: float,
                                payee_similarity_threshold: float) -> bool:
        """
        Check if two transactions are similar enough to be potential duplicates
        
        Args:
            row1: First transaction
            row2: Second transaction
            date_tolerance_days: Date tolerance
            amount_tolerance: Amount tolerance
            payee_similarity_threshold: Payee similarity threshold
            
        Returns:
            True if transactions are similar
        """
        # Amount check
        amount_diff = abs(row1['amount'] - row2['amount'])
        if amount_diff > amount_tolerance:
            return False
        
        # Date check
        try:
            date1 = pd.to_datetime(row1['transaction_date'])
            date2 = pd.to_datetime(row2['transaction_date'])
            date_diff = abs((date1 - date2).days)
            if date_diff > date_tolerance_days:
                return False
        except:
            # If date parsing fails, assume they're different
            return False
        
        # Payee similarity check
        from modules.payee_consolidator import calculate_payee_similarity
        similarity = calculate_payee_similarity(
            str(row1.get('payee_name', '')), 
            str(row2.get('payee_name', ''))
        )
        max_similarity = max(similarity.values()) / 100.0  # Convert to 0-1 scale
        
        if max_similarity < payee_similarity_threshold:
            return False
        
        return True
    
    def _final_cleanup(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Perform final cleanup on the processed DataFrame
        
        Args:
            df: DataFrame to clean up
            
        Returns:
            Cleaned DataFrame
        """
        cleaned_df = df.copy()
        
        # Remove any rows with missing required data
        required_columns = ['transaction_date', 'payee_name', 'amount']
        for col in required_columns:
            if col in cleaned_df.columns:
                cleaned_df = cleaned_df.dropna(subset=[col])
        
        # Sort by date
        if 'transaction_date' in cleaned_df.columns:
            cleaned_df['transaction_date'] = pd.to_datetime(cleaned_df['transaction_date'], errors='coerce')
            cleaned_df = cleaned_df.sort_values('transaction_date')
                
        # Reset index
        cleaned_df = cleaned_df.reset_index(drop=True)
        
        # Ensure consistent data types
        if 'amount' in cleaned_df.columns:
            cleaned_df['amount'] = pd.to_numeric(cleaned_df['amount'], errors='coerce')
        
        if 'transaction_date' in cleaned_df.columns:
            cleaned_df['transaction_date'] = pd.to_datetime(cleaned_df['transaction_date'], errors='coerce')
        
        return cleaned_df
    
    def get_master_file_summary(self, year: int) -> Dict[str, Any]:
        """
        Get summary information about a master file
        
        Args:
            year: Year to get summary for
            
        Returns:
            Dictionary with master file summary
        """
        try:
            info = get_master_file_info(year, str(self.data_directory))
            
            if info['exists']:
                # Load and analyze the master file
                master_df, load_info = load_master_file(year, str(self.data_directory))
                
                if master_df is not None:
                    # Get categorization stats
                    cat_stats = self.category_manager.get_categorization_stats()
                    
                    summary = {
                        'year': year,
                        'total_transactions': len(master_df),
                        'file_size_kb': info['file_size_kb'],
                        'last_modified': info['modified_timestamp'],
                        'backup_count': info['backup_count'],
                        'unique_payees': master_df['payee_name'].nunique() if 'payee_name' in master_df.columns else 0,
                        'date_range': {
                            'earliest': master_df['transaction_date'].min() if 'transaction_date' in master_df.columns else None,
                            'latest': master_df['transaction_date'].max() if 'transaction_date' in master_df.columns else None
                        },
                        'categories': {
                            'total_categorized': len(master_df[master_df['category'] != 'Uncategorized']) if 'category' in master_df.columns else 0,
                            'learned_mappings': cat_stats.get('total_learned_mappings', 0)
                        },
                        'source_files': master_df['source_file'].nunique() if 'source_file' in master_df.columns else 0
                    }
                    
                    return summary
            
            return {
                'year': year,
                'exists': False,
                'message': 'No master file found for this year'
            }
            
        except Exception as e:
            return {
                'year': year,
                'error': str(e),
                'message': 'Error getting master file summary'
            }


# Convenience functions for the new workflow
def process_single_file(file_path: str, 
                       data_directory: str = "data",
                       ai_provider: str = None,
                       enable_ai: bool = True) -> DeduplicationResult:
    """
    Convenience function to process a single file through the complete pipeline
    
    Args:
        file_path: Path to CSV file to process
        data_directory: Data directory for master files
        ai_provider: AI provider to use
        enable_ai: Whether to enable AI features
        
    Returns:
        DeduplicationResult
    """
    engine = DeduplicationEngine(
        data_directory=data_directory,
        ai_provider=ai_provider, 
        enable_ai=enable_ai
    )
    result = engine.process_single_file_update(file_path)
    
    return result


def create_deduplication_engine(data_directory: str = "data", 
                              ai_provider: str = None,
                              enable_ai: bool = True) -> DeduplicationEngine:
    """Factory function to create a deduplication engine"""
    return DeduplicationEngine(
        data_directory=data_directory,
        ai_provider=ai_provider,
        enable_ai=enable_ai
    )