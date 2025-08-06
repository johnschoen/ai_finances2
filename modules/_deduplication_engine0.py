"""
Deduplication engine module - orchestrates the complete deduplication pipeline

File: modules/deduplication_engine.py
Path: financial_deduplicator/modules/deduplication_engine.py

This module coordinates all other modules to provide a complete financial transaction
deduplication and consolidation system. It handles the end-to-end process from
raw CSV files to clean, categorized, deduplicated transaction data.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Tuple, Optional, Any, Set
from datetime import datetime, timedelta
from pathlib import Path
import uuid
from collections import defaultdict

from modules.file_ingestion import ingest_csv_file
from modules.schema_normalizer import normalize_schema
from modules.amount_normalizer import normalize_amounts
from modules.payee_consolidator import consolidate_payees
from modules.ai_assistant import create_ai_assistant
from modules.category_manager import CategoryManager
from utils.helpers import generate_unique_id

logger = logging.getLogger(__name__)


class DeduplicationEngineError(Exception):
    """Custom exception for deduplication engine errors"""
    pass


class DeduplicationResult:
    """Container for deduplication results"""
    
    def __init__(self):
        self.processed_files = []
        self.total_original_transactions = 0
        self.total_final_transactions = 0
        self.duplicates_found = []
        self.duplicates_removed = 0
        self.payees_consolidated = 0
        self.transactions_categorized = 0
        self.processing_steps = []
        self.errors = []
        self.warnings = []
        self.processing_time = 0.0
        self.final_dataframe = None
        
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
            'files_processed': len(self.processed_files),
            'original_transactions': self.total_original_transactions,
            'final_transactions': self.total_final_transactions,
            'duplicates_removed': self.duplicates_removed,
            'payees_consolidated': self.payees_consolidated,
            'transactions_categorized': self.transactions_categorized,
            'processing_time_seconds': self.processing_time,
            'steps_completed': len(self.processing_steps),
            'errors': len(self.errors),
            'warnings': len(self.warnings),
            'success': len(self.errors) == 0 and self.final_dataframe is not None
        }


class DeduplicationEngine:
    """Main deduplication engine class"""
    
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
        
        logger.info("Deduplication engine initialized")
    
    def process_csv_files(self, 
                         file_paths: List[str],
                         master_file_path: Optional[str] = None,
                         duplicate_detection_config: Optional[Dict[str, Any]] = None) -> DeduplicationResult:
        """
        Process multiple CSV files through the complete deduplication pipeline
        
        Args:
            file_paths: List of CSV file paths to process
            master_file_path: Optional path to existing master file to append to
            duplicate_detection_config: Configuration for duplicate detection
            
        Returns:
            DeduplicationResult with complete processing results
        """
        start_time = datetime.now()
        result = DeduplicationResult()
        
        logger.info(f"Starting deduplication pipeline for {len(file_paths)} files")
        
        try:
            # Step 1: Load and validate all files
            all_dataframes = []
            
            for file_path in file_paths:
                try:
                    df, metadata = ingest_csv_file(file_path)
                    df['source_file'] = metadata['filename']
                    all_dataframes.append(df)
                    result.processed_files.append(metadata)
                    
                    logger.info(f"Loaded {metadata['filename']}: {metadata['row_count']} rows")
                    
                except Exception as e:
                    error_msg = f"Failed to load {file_path}: {str(e)}"
                    result.add_error(error_msg, "file_ingestion")
                    logger.error(error_msg)
            
            if not all_dataframes:
                raise DeduplicationEngineError("No files were successfully loaded")
            
            result.add_step("file_ingestion", {
                "files_loaded": len(all_dataframes),
                "total_rows": sum(len(df) for df in all_dataframes)
            })
            
            # Step 2: Schema normalization
            normalized_dataframes = []
            
            for i, df in enumerate(all_dataframes):
                try:
                    normalized_df, norm_report = normalize_schema(df)
                    normalized_dataframes.append(normalized_df)
                    
                    if not norm_report['normalization_successful']:
                        result.add_warning(f"Schema normalization issues in file {i+1}", "schema_normalization")
                        
                except Exception as e:
                    error_msg = f"Schema normalization failed for file {i+1}: {str(e)}"
                    result.add_error(error_msg, "schema_normalization")
                    logger.error(error_msg)
                    continue
            
            if not normalized_dataframes:
                raise DeduplicationEngineError("Schema normalization failed for all files")
            
            result.add_step("schema_normalization", {
                "files_normalized": len(normalized_dataframes),
                "standard_columns_applied": True
            })
            
            # Step 3: Amount normalization
            amount_normalized_dataframes = []
            
            for i, df in enumerate(normalized_dataframes):
                try:
                    amount_normalized_df, amount_report = normalize_amounts(df)
                    amount_normalized_dataframes.append(amount_normalized_df)
                    
                    if not amount_report['normalization_successful']:
                        result.add_warning(f"Amount normalization issues in file {i+1}", "amount_normalization")
                        
                except Exception as e:
                    error_msg = f"Amount normalization failed for file {i+1}: {str(e)}"
                    result.add_error(error_msg, "amount_normalization")
                    logger.error(error_msg)
                    continue
            
            result.add_step("amount_normalization", {
                "files_processed": len(amount_normalized_dataframes)
            })
            
            # Step 4: Combine all data
            if len(amount_normalized_dataframes) > 1:
                combined_df = pd.concat(amount_normalized_dataframes, ignore_index=True)
            else:
                combined_df = amount_normalized_dataframes[0].copy()
            
            result.total_original_transactions = len(combined_df)
            
            # Load existing master file if specified
            if master_file_path and Path(master_file_path).exists():
                try:
                    master_df = pd.read_csv(master_file_path)
                    combined_df = pd.concat([master_df, combined_df], ignore_index=True)
                    logger.info(f"Loaded existing master file: {len(master_df)} transactions")
                except Exception as e:
                    result.add_warning(f"Failed to load master file: {str(e)}", "master_file_loading")
            
            result.add_step("data_combination", {
                "total_transactions": len(combined_df),
                "files_combined": len(amount_normalized_dataframes)
            })
            
            # Step 5: Payee consolidation
            try:
                consolidated_df, payee_report = consolidate_payees(combined_df)
                result.payees_consolidated = payee_report.get('payees_consolidated', 0)
                
                result.add_step("payee_consolidation", {
                    "original_payees": payee_report.get('original_unique_payees', 0),
                    "final_payees": payee_report.get('final_unique_payees', 0),
                    "payees_consolidated": result.payees_consolidated
                })
                
            except Exception as e:
                error_msg = f"Payee consolidation failed: {str(e)}"
                result.add_error(error_msg, "payee_consolidation")
                consolidated_df = combined_df.copy()
            
            # Step 6: Generate unique IDs
            consolidated_df['unique_id'] = consolidated_df.apply(
                lambda row: generate_unique_id(row.to_dict()), axis=1
            )
            
            # Step 7: Duplicate detection
            duplicates_found = self._find_duplicates(
                consolidated_df, 
                duplicate_detection_config or {}
            )
            
            result.duplicates_found = duplicates_found
            result.add_step("duplicate_detection", {
                "potential_duplicates": len(duplicates_found),
                "ai_enabled": self.enable_ai
            })
            
            # Step 8: Remove confirmed duplicates (for now, keep all and flag)
            # In a real implementation, this would involve human review
            final_df = consolidated_df.copy()
            final_df['is_potential_duplicate'] = False
            
            # Mark potential duplicates
            for duplicate_group in duplicates_found:
                for dup_info in duplicate_group.get('transactions', []):
                    if 'index' in dup_info:
                        final_df.at[dup_info['index'], 'is_potential_duplicate'] = True
            
            # Step 9: Categorization
            try:
                categorized_df = self.category_manager.bulk_categorize_transactions(final_df)
                result.transactions_categorized = len(categorized_df)
                
                result.add_step("categorization", {
                    "transactions_categorized": result.transactions_categorized,
                    "ai_enabled": self.enable_ai
                })
                
                final_df = categorized_df
                
            except Exception as e:
                error_msg = f"Categorization failed: {str(e)}"
                result.add_error(error_msg, "categorization")
                # Continue without categorization
            
            # Step 10: Final cleanup and validation
            final_df = self._final_cleanup(final_df)
            result.total_final_transactions = len(final_df)
            result.final_dataframe = final_df
            
            result.add_step("final_cleanup", {
                "final_transaction_count": result.total_final_transactions
            })
            
            # Calculate processing time
            end_time = datetime.now()
            result.processing_time = (end_time - start_time).total_seconds()
            
            logger.info(f"Deduplication pipeline completed in {result.processing_time:.2f} seconds")
            logger.info(f"Processed {result.total_original_transactions} -> {result.total_final_transactions} transactions")
            
            return result
            
        except Exception as e:
            error_msg = f"Deduplication pipeline failed: {str(e)}"
            result.add_error(error_msg, "pipeline")
            logger.error(error_msg)
            
            # Calculate partial processing time
            end_time = datetime.now()
            result.processing_time = (end_time - start_time).total_seconds()
            
            return result
    
    def _find_duplicates(self, 
                        df: pd.DataFrame, 
                        config: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Find potential duplicate transactions
        
        Args:
            df: DataFrame with transactions
            config: Duplicate detection configuration
            
        Returns:
            List of potential duplicate groups
        """
        duplicates = []
        
        # Configuration defaults
        date_tolerance_days = config.get('date_tolerance_days', 1)
        amount_tolerance = config.get('amount_tolerance', 0.01)
        payee_similarity_threshold = config.get('payee_similarity_threshold', 0.85)
        
        # Group by similar amounts first for efficiency
        amount_groups = df.groupby(df['amount'].round(2))
        
        for amount, amount_group in amount_groups:
            if len(amount_group) < 2:
                continue
            
            # Within each amount group, look for potential duplicates
            amount_list = amount_group.to_dict('records')
            
            # Use AI for intelligent duplicate detection if available
            if self.enable_ai and self.ai_assistant and len(amount_list) <= 10:
                try:
                    ai_duplicates = self.ai_assistant.identify_potential_duplicates(amount_list)
                    
                    for ai_duplicate in ai_duplicates:
                        if ai_duplicate.confidence > 0.7:  # High confidence threshold
                            duplicate_info = {
                                'type': 'ai_detected',
                                'confidence': ai_duplicate.confidence,
                                'reasoning': ai_duplicate.reasoning,
                                'transactions': ai_duplicate.metadata.get('transactions', []),
                                'amount': float(amount)
                            }
                            duplicates.append(duplicate_info)
                            
                except Exception as e:
                    logger.warning(f"AI duplicate detection failed for amount {amount}: {str(e)}")
            
            # Fallback to rule-based duplicate detection
            rule_based_duplicates = self._find_rule_based_duplicates(
                amount_group, 
                date_tolerance_days, 
                amount_tolerance, 
                payee_similarity_threshold
            )
            
            duplicates.extend(rule_based_duplicates)
        
        return duplicates
    
    def _find_rule_based_duplicates(self, 
                                   df_group: pd.DataFrame,
                                   date_tolerance_days: int,
                                   amount_tolerance: float,
                                   payee_similarity_threshold: float) -> List[Dict[str, Any]]:
        """
        Find duplicates using rule-based logic
        
        Args:
            df_group: Group of transactions with similar amounts
            date_tolerance_days: Days tolerance for date matching
            amount_tolerance: Amount tolerance for matching
            payee_similarity_threshold: Payee name similarity threshold
            
        Returns:
            List of duplicate groups found by rules
        """
        duplicates = []
        processed_indices = set()
        
        for i, row1 in df_group.iterrows():
            if i in processed_indices:
                continue
                
            potential_group = [{'index': i, 'transaction': row1.to_dict()}]
            
            for j, row2 in df_group.iterrows():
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
                    'amount': float(row1['amount'])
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
            cleaned_df = cleaned_df.sort_values('transaction_date')
        
        # Reset index
        cleaned_df = cleaned_df.reset_index(drop=True)
        
        # Ensure consistent data types
        if 'amount' in cleaned_df.columns:
            cleaned_df['amount'] = pd.to_numeric(cleaned_df['amount'], errors='coerce')
        
        if 'transaction_date' in cleaned_df.columns:
            cleaned_df['transaction_date'] = pd.to_datetime(cleaned_df['transaction_date'], errors='coerce')
        
        return cleaned_df
    
    def save_results(self, 
                    result: DeduplicationResult, 
                    output_file: str,
                    include_metadata: bool = True) -> None:
        """
        Save deduplication results to file
        
        Args:
            result: DeduplicationResult to save
            output_file: Output file path
            include_metadata: Whether to include processing metadata
        """
        try:
            if result.final_dataframe is None:
                raise DeduplicationEngineError("No processed data to save")
            
            # Save the main results
            result.final_dataframe.to_csv(output_file, index=False)
            logger.info(f"Saved {len(result.final_dataframe)} transactions to {output_file}")
            
            # Save metadata if requested
            if include_metadata:
                metadata_file = output_file.replace('.csv', '_metadata.json')
                import json
                
                metadata = {
                    'summary': result.get_summary(),
                    'processing_steps': result.processing_steps,
                    'errors': result.errors,
                    'warnings': result.warnings,
                    'processed_files': result.processed_files
                }
                
                with open(metadata_file, 'w') as f:
                    json.dump(metadata, f, indent=2, default=str)
                
                logger.info(f"Saved processing metadata to {metadata_file}")
                
        except Exception as e:
            error_msg = f"Failed to save results: {str(e)}"
            logger.error(error_msg)
            raise DeduplicationEngineError(error_msg)


# Convenience functions
def process_files(file_paths: List[str], 
                 output_file: str = None,
                 ai_provider: str = None,
                 enable_ai: bool = True) -> DeduplicationResult:
    """
    Convenience function to process files through the complete pipeline
    
    Args:
        file_paths: List of CSV files to process
        output_file: Optional output file path
        ai_provider: AI provider to use
        enable_ai: Whether to enable AI features
        
    Returns:
        DeduplicationResult
    """
    engine = DeduplicationEngine(ai_provider=ai_provider, enable_ai=enable_ai)
    result = engine.process_csv_files(file_paths)
    
    if output_file and result.final_dataframe is not None:
        engine.save_results(result, output_file)
    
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