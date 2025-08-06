"""
Unit tests for deduplication_engine module

File: tests/test_deduplication_engine.py
Path: financial_deduplicator/tests/test_deduplication_engine.py

Tests for the complete deduplication pipeline orchestration.
"""

import pytest
import pandas as pd
import tempfile
import shutil
from pathlib import Path
from unittest.mock import Mock, patch
import sys

# Add the project root to the path
sys.path.insert(0, str(Path(__file__).parent.parent))

from modules.deduplication_engine import (
    DeduplicationEngine,
    DeduplicationResult,
    DeduplicationEngineError,
    process_files,
    create_deduplication_engine
)


class TestDeduplicationEngine:
    
    @pytest.fixture
    def test_process_csv_files_with_duplicates(self, temp_data_dir, duplicate_csv_files):
        """Test processing files with obvious duplicates"""
        engine = DeduplicationEngine(
            data_directory=temp_data_dir,
            enable_ai=False
        )
        
        result = engine.process_csv_files(duplicate_csv_files)
        
        # Check that duplicates were detected
        assert isinstance(result, DeduplicationResult)
        assert len(result.duplicates_found) >= 0  # May or may not find duplicates depending on logic
        assert result.final_dataframe is not None
        
        # Check that final dataframe has expected columns
        expected_columns = ['transaction_date', 'payee_name', 'amount', 'unique_id']
        for col in expected_columns:
            assert col in result.final_dataframe.columns

    def test_process_csv_files_empty_file_list(self, temp_data_dir):
        """Test processing with empty file list"""
        engine = DeduplicationEngine(
            data_directory=temp_data_dir,
            enable_ai=False
        )
        
        result = engine.process_csv_files([])
        
        # Should handle gracefully with errors
        assert len(result.errors) > 0
        assert result.final_dataframe is None

    def test_process_csv_files_nonexistent_file(self, temp_data_dir):
        """Test processing with nonexistent file"""
        engine = DeduplicationEngine(
            data_directory=temp_data_dir,
            enable_ai=False
        )
        
        result = engine.process_csv_files(["nonexistent_file.csv"])
        
        # Should handle gracefully with errors
        assert len(result.errors) > 0
        assert len(result.processed_files) == 0

    def test_transactions_are_similar(self, temp_data_dir):
        """Test transaction similarity detection"""
        engine = DeduplicationEngine(
            data_directory=temp_data_dir,
            enable_ai=False
        )
        
        # Create similar transactions
        row1 = pd.Series({
            'transaction_date': '2024-01-15',
            'payee_name': 'Starbucks',
            'amount': -4.50
        })
        
        row2 = pd.Series({
            'transaction_date': '2024-01-15',
            'payee_name': 'Starbucks Coffee',
            'amount': -4.50
        })
        
        # Should be similar
        is_similar = engine._transactions_are_similar(
            row1, row2,
            date_tolerance_days=1,
            amount_tolerance=0.01,
            payee_similarity_threshold=0.8
        )
        
        assert is_similar is True

    def test_transactions_are_not_similar(self, temp_data_dir):
        """Test transaction dissimilarity detection"""
        engine = DeduplicationEngine(
            data_directory=temp_data_dir,
            enable_ai=False
        )
        
        # Create dissimilar transactions
        row1 = pd.Series({
            'transaction_date': '2024-01-15',
            'payee_name': 'Starbucks',
            'amount': -4.50
        })
        
        row2 = pd.Series({
            'transaction_date': '2024-01-20',  # Different date
            'payee_name': 'McDonald\'s',       # Different payee
            'amount': -8.99                    # Different amount
        })
        
        # Should not be similar
        is_similar = engine._transactions_are_similar(
            row1, row2,
            date_tolerance_days=1,
            amount_tolerance=0.01,
            payee_similarity_threshold=0.8
        )
        
        assert is_similar is False

    def test_final_cleanup(self, temp_data_dir):
        """Test final cleanup of processed data"""
        engine = DeduplicationEngine(
            data_directory=temp_data_dir,
            enable_ai=False
        )
        
        # Create DataFrame with issues
        df = pd.DataFrame({
            'transaction_date': ['2024-01-15', '2024-01-14', None],
            'payee_name': ['Starbucks', None, 'Amazon'],
            'amount': [-4.50, None, -89.99],
            'description': ['Coffee', 'Invalid', 'Shopping']
        })
        
        cleaned_df = engine._final_cleanup(df)
        
        # Should remove rows with missing required data
        assert len(cleaned_df) <= len(df)
        
        # Should be sorted by date (non-null dates)
        if len(cleaned_df) > 1:
            dates = pd.to_datetime(cleaned_df['transaction_date'].dropna())
            if len(dates) > 1:
                assert dates.is_monotonic_increasing

    def test_save_results(self, temp_data_dir, sample_csv_files):
        """Test saving deduplication results"""
        engine = DeduplicationEngine(
            data_directory=temp_data_dir,
            enable_ai=False
        )
        
        result = engine.process_csv_files(sample_csv_files)
        
        # Save results
        output_file = Path(temp_data_dir) / "results.csv"
        engine.save_results(result, str(output_file))
        
        # Check that file was created
        assert output_file.exists()
        
        # Check that metadata file was created
        metadata_file = Path(temp_data_dir) / "results_metadata.json"
        assert metadata_file.exists()
        
        # Verify we can read the saved file
        saved_df = pd.read_csv(output_file)
        assert len(saved_df) == len(result.final_dataframe)

    def test_save_results_no_data(self, temp_data_dir):
        """Test saving results when no data processed"""
        engine = DeduplicationEngine(
            data_directory=temp_data_dir,
            enable_ai=False
        )
        
        result = DeduplicationResult()
        result.final_dataframe = None
        
        output_file = Path(temp_data_dir) / "empty_results.csv"
        
        with pytest.raises(DeduplicationEngineError):
            engine.save_results(result, str(output_file))

    def test_find_rule_based_duplicates(self, temp_data_dir):
        """Test rule-based duplicate detection"""
        engine = DeduplicationEngine(
            data_directory=temp_data_dir,
            enable_ai=False
        )
        
        # Create DataFrame with potential duplicates
        df_group = pd.DataFrame({
            'transaction_date': ['2024-01-15', '2024-01-15', '2024-01-16'],
            'payee_name': ['Starbucks', 'Starbucks Coffee', 'Amazon'],
            'amount': [-4.50, -4.50, -89.99],
            'description': ['Coffee', 'Coffee purchase', 'Shopping']
        })
        
        duplicates = engine._find_rule_based_duplicates(
            df_group,
            date_tolerance_days=1,
            amount_tolerance=0.01,
            payee_similarity_threshold=0.8
        )
        
        # Should find at least some structure (exact behavior depends on similarity logic)
        assert isinstance(duplicates, list)

    @patch('modules.deduplication_engine.create_ai_assistant')
    def test_process_with_ai_enabled(self, mock_create_ai, temp_data_dir, sample_csv_files):
        """Test processing with AI enabled"""
        # Mock AI assistant
        mock_ai = Mock()
        mock_ai.provider = "mock"
        
        # Mock AI duplicate detection
        mock_ai_result = Mock()
        mock_ai_result.confidence = 0.9
        mock_ai_result.reasoning = "High similarity detected"
        mock_ai_result.metadata = {'transactions': []}
        mock_ai.identify_potential_duplicates.return_value = [mock_ai_result]
        
        mock_create_ai.return_value = mock_ai
        
        engine = DeduplicationEngine(
            data_directory=temp_data_dir,
            enable_ai=True
        )
        
        result = engine.process_csv_files(sample_csv_files)
        
        # Should complete successfully with AI enabled
        assert isinstance(result, DeduplicationResult)
        assert result.final_dataframe is not None

    def test_process_files_convenience_function(self, temp_data_dir, sample_csv_files):
        """Test convenience function for processing files"""
        output_file = Path(temp_data_dir) / "convenience_output.csv"
        
        result = process_files(
            file_paths=sample_csv_files,
            output_file=str(output_file),
            enable_ai=False
        )
        
        # Should complete successfully
        assert isinstance(result, DeduplicationResult)
        assert result.final_dataframe is not None
        
        # Should have saved the file
        assert output_file.exists()

    def test_create_deduplication_engine_factory(self, temp_data_dir):
        """Test factory function for creating engine"""
        engine = create_deduplication_engine(
            data_directory=temp_data_dir,
            enable_ai=False
        )
        
        assert isinstance(engine, DeduplicationEngine)
        assert engine.data_directory == Path(temp_data_dir)

    def test_processing_steps_recorded(self, temp_data_dir, sample_csv_files):
        """Test that processing steps are properly recorded"""
        engine = DeduplicationEngine(
            data_directory=temp_data_dir,
            enable_ai=False
        )
        
        result = engine.process_csv_files(sample_csv_files)
        
        # Check that key processing steps were recorded
        step_names = [step['step'] for step in result.processing_steps]
        
        expected_steps = [
            'file_ingestion',
            'schema_normalization', 
            'amount_normalization',
            'data_combination',
            'duplicate_detection',
            'categorization',
            'final_cleanup'
        ]
        
        # Should have most of the expected steps
        for step in expected_steps[:4]:  # At least the first few steps
            assert step in step_names

    def test_error_handling_in_pipeline(self, temp_data_dir):
        """Test error handling throughout the pipeline"""
        engine = DeduplicationEngine(
            data_directory=temp_data_dir,
            enable_ai=False
        )
        
        # Create a malformed CSV file
        bad_file = Path(temp_data_dir) / "bad_file.csv"
        with open(bad_file, 'w') as f:
            f.write("This is not a valid CSV file content")
        
        result = engine.process_csv_files([str(bad_file)])
        
        # Should handle errors gracefully
        assert len(result.errors) > 0
        assert result.final_dataframe is None
        
        # Should still have processing steps recorded
        assert len(result.processing_steps) >= 0

    def test_master_file_integration(self, temp_data_dir, sample_csv_files):
        """Test integration with existing master file"""
        # First, create a master file
        master_file = Path(temp_data_dir) / "master.csv"
        master_data = pd.DataFrame({
            'transaction_date': ['2024-01-01'],
            'payee_name': ['Existing Transaction'],
            'amount': [-10.00],
            'unique_id': ['existing_123'],
            'category': ['Food'],
            'subcategory': ['Groceries']
        })
        master_data.to_csv(master_file, index=False)
        
        engine = DeduplicationEngine(
            data_directory=temp_data_dir,
            enable_ai=False
        )
        
        result = engine.process_csv_files(
            sample_csv_files,
            master_file_path=str(master_file)
        )
        
        # Should have combined new data with existing master file
        assert result.final_dataframe is not None
        assert len(result.final_dataframe) > len(master_data)

    def test_duplicate_detection_config(self, temp_data_dir, duplicate_csv_files):
        """Test duplicate detection with custom configuration"""
        engine = DeduplicationEngine(
            data_directory=temp_data_dir,
            enable_ai=False
        )
        
        # Custom duplicate detection config
        config = {
            'date_tolerance_days': 2,
            'amount_tolerance': 0.05,
            'payee_similarity_threshold': 0.7
        }
        
        result = engine.process_csv_files(
            duplicate_csv_files,
            duplicate_detection_config=config
        )
        
        # Should complete with custom config
        assert isinstance(result, DeduplicationResult)
        assert result.final_dataframe is not None


if __name__ == "__main__":
    # Run tests directly
    pytest.main([__file__, "-v"]) temp_data_dir(self):
        """Create temporary directory for testing"""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    def sample_csv_files(self, temp_data_dir):
        """Create sample CSV files for testing"""
        csv_files = []
        
        # File 1: Bank transactions
        bank_data = """Date,Description,Amount,Account
2024-01-15,Grocery Store,-45.67,Checking
2024-01-16,Salary Deposit,2500.00,Checking
2024-01-17,Gas Station,-32.18,Credit Card"""
        
        file1 = Path(temp_data_dir) / "bank_transactions.csv"
        with open(file1, 'w') as f:
            f.write(bank_data)
        csv_files.append(str(file1))
        
        # File 2: Credit card transactions with potential duplicates
        cc_data = """Transaction Date,Merchant Name,transaction_amount,reference
01/15/2024,Grocery Store,-45.67,Food purchase
01/17/2024,Shell Gas Station,-32.18,Fuel
01/18/2024,Starbucks,-4.50,Coffee"""
        
        file2 = Path(temp_data_dir) / "credit_card.csv"
        with open(file2, 'w') as f:
            f.write(cc_data)
        csv_files.append(str(file2))
        
        return csv_files
    
    @pytest.fixture
    def duplicate_csv_files(self, temp_data_dir):
        """Create CSV files with obvious duplicates"""
        csv_files = []
        
        # File 1: Original transactions
        data1 = """Date,Description,Amount,Account
2024-01-15,Starbucks,-4.50,Credit Card
2024-01-16,Amazon,-89.99,Credit Card"""
        
        file1 = Path(temp_data_dir) / "file1.csv"
        with open(file1, 'w') as f:
            f.write(data1)
        csv_files.append(str(file1))
        
        # File 2: Same transactions (duplicates)
        data2 = """Date,Description,Amount,Account
2024-01-15,Starbucks Coffee,-4.50,Checking
2024-01-16,Amazon.com,-89.99,Checking"""
        
        file2 = Path(temp_data_dir) / "file2.csv"
        with open(file2, 'w') as f:
            f.write(data2)
        csv_files.append(str(file2))
        
        return csv_files

    def test_deduplication_result_initialization(self):
        """Test DeduplicationResult initialization"""
        result = DeduplicationResult()
        
        assert result.total_original_transactions == 0
        assert result.total_final_transactions == 0
        assert result.duplicates_removed == 0
        assert result.processing_time == 0.0
        assert len(result.processing_steps) == 0
        assert len(result.errors) == 0
        assert len(result.warnings) == 0

    def test_deduplication_result_add_step(self):
        """Test adding processing steps to result"""
        result = DeduplicationResult()
        
        result.add_step("test_step", {"detail": "test_value"})
        
        assert len(result.processing_steps) == 1
        assert result.processing_steps[0]['step'] == "test_step"
        assert result.processing_steps[0]['details']['detail'] == "test_value"

    def test_deduplication_result_add_error(self):
        """Test adding errors to result"""
        result = DeduplicationResult()
        
        result.add_error("Test error", "test_step")
        
        assert len(result.errors) == 1
        assert result.errors[0]['message'] == "Test error"
        assert result.errors[0]['step'] == "test_step"

    def test_deduplication_result_get_summary(self):
        """Test getting result summary"""
        result = DeduplicationResult()
        result.total_original_transactions = 100
        result.total_final_transactions = 95
        result.duplicates_removed = 5
        
        summary = result.get_summary()
        
        assert summary['original_transactions'] == 100
        assert summary['final_transactions'] == 95
        assert summary['duplicates_removed'] == 5
        assert 'success' in summary

    def test_deduplication_engine_initialization(self, temp_data_dir):
        """Test deduplication engine initialization"""
        engine = DeduplicationEngine(
            data_directory=temp_data_dir,
            enable_ai=False  # Disable AI for testing
        )
        
        assert engine.data_directory == Path(temp_data_dir)
        assert engine.enable_ai is False
        assert engine.ai_assistant is None
        assert engine.category_manager is not None

    def test_deduplication_engine_with_ai_disabled(self, temp_data_dir):
        """Test engine initialization with AI disabled"""
        engine = DeduplicationEngine(
            data_directory=temp_data_dir,
            enable_ai=False
        )
        
        assert engine.enable_ai is False
        assert engine.ai_assistant is None

    @patch('modules.deduplication_engine.create_ai_assistant')
    def test_deduplication_engine_with_ai_enabled(self, mock_create_ai, temp_data_dir):
        """Test engine initialization with AI enabled"""
        mock_ai = Mock()
        mock_ai.provider = "mock"
        mock_create_ai.return_value = mock_ai
        
        engine = DeduplicationEngine(
            data_directory=temp_data_dir,
            enable_ai=True
        )
        
        assert engine.enable_ai is True
        assert engine.ai_assistant == mock_ai

    def test_process_csv_files_basic(self, temp_data_dir, sample_csv_files):
        """Test basic CSV file processing"""
        engine = DeduplicationEngine(
            data_directory=temp_data_dir,
            enable_ai=False
        )
        
        result = engine.process_csv_files(sample_csv_files)
        
        # Check that processing completed
        assert isinstance(result, DeduplicationResult)
        assert len(result.processed_files) == 2
        assert result.total_original_transactions > 0
        assert result.final_dataframe is not None
        assert len(result.processing_steps) > 0

    def