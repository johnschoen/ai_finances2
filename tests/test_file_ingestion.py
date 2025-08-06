"""
Unit tests for file_ingestion module
"""

import pytest
import pandas as pd
import os
import tempfile
from pathlib import Path
import sys

# Add the project root to the path
sys.path.insert(0, str(Path(__file__).parent.parent))

from modules.file_ingestion import (
    detect_encoding,
    validate_csv_file,
    read_csv_with_encoding_detection,
    extract_metadata,
    ingest_csv_file,
    FileIngestionError
)


class TestFileIngestion:
    
    @pytest.fixture
    def sample_csv_content(self):
        """Sample CSV content for testing"""
        return """Date,Description,Amount,Account
2024-01-15,Grocery Store,-45.67,Checking
2024-01-16,Salary Deposit,2500.00,Checking
2024-01-17,Gas Station,-32.18,Credit Card"""

    @pytest.fixture
    def sample_csv_file(self, sample_csv_content):
        """Create a temporary CSV file for testing"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            f.write(sample_csv_content)
            temp_file_path = f.name
        
        yield temp_file_path
        
        # Cleanup
        if os.path.exists(temp_file_path):
            os.unlink(temp_file_path)

    @pytest.fixture
    def empty_csv_file(self):
        """Create an empty CSV file for testing"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            temp_file_path = f.name
        
        yield temp_file_path
        
        # Cleanup
        if os.path.exists(temp_file_path):
            os.unlink(temp_file_path)

    def test_detect_encoding_valid_file(self, sample_csv_file):
        """Test encoding detection on a valid file"""
        encoding = detect_encoding(sample_csv_file)
        assert encoding is not None
        assert isinstance(encoding, str)

    def test_detect_encoding_nonexistent_file(self):
        """Test encoding detection on a non-existent file"""
        with pytest.raises(FileIngestionError):
            detect_encoding("nonexistent_file.csv")

    def test_validate_csv_file_valid(self, sample_csv_file):
        """Test validation of a valid CSV file"""
        result = validate_csv_file(sample_csv_file)
        
        assert result['is_valid'] is True
        assert result['file_size_bytes'] > 0
        assert result['file_size_kb'] > 0
        assert 'validation_timestamp' in result

    def test_validate_csv_file_nonexistent(self):
        """Test validation of a non-existent file"""
        with pytest.raises(FileIngestionError, match="File does not exist"):
            validate_csv_file("nonexistent_file.csv")

    def test_validate_csv_file_not_csv(self):
        """Test validation of a non-CSV file"""
        with tempfile.NamedTemporaryFile(suffix='.txt', delete=False) as f:
            temp_file = f.name
        
        try:
            with pytest.raises(FileIngestionError, match="File is not a CSV"):
                validate_csv_file(temp_file)
        finally:
            os.unlink(temp_file)

    def test_validate_csv_file_empty(self, empty_csv_file):
        """Test validation of an empty CSV file"""
        with pytest.raises(FileIngestionError, match="File is empty"):
            validate_csv_file(empty_csv_file)

    def test_read_csv_with_encoding_detection_valid(self, sample_csv_file):
        """Test reading a valid CSV file"""
        df = read_csv_with_encoding_detection(sample_csv_file)
        
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 3  # Should have 3 rows of data
        assert len(df.columns) == 4  # Should have 4 columns
        assert 'Date' in df.columns
        assert 'Description' in df.columns
        assert 'Amount' in df.columns
        assert 'Account' in df.columns

    def test_read_csv_with_encoding_detection_empty(self, empty_csv_file):
        """Test reading an empty CSV file"""
        with pytest.raises(FileIngestionError, match="CSV file is empty"):
            read_csv_with_encoding_detection(empty_csv_file)

    def test_extract_metadata(self, sample_csv_file):
        """Test metadata extraction"""
        metadata = extract_metadata(sample_csv_file)
        
        assert 'filename' in metadata
        assert 'file_stem' in metadata
        assert 'file_extension' in metadata
        assert metadata['file_extension'] == '.csv'
        assert 'full_path' in metadata
        assert 'file_size_bytes' in metadata
        assert metadata['file_size_bytes'] > 0
        assert 'created_timestamp' in metadata
        assert 'modified_timestamp' in metadata
        assert 'ingestion_timestamp' in metadata

    def test_ingest_csv_file_complete_pipeline(self, sample_csv_file):
        """Test the complete ingestion pipeline"""
        df, metadata = ingest_csv_file(sample_csv_file)
        
        # Test DataFrame
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 3
        assert len(df.columns) == 4
        
        # Test metadata
        assert metadata['is_valid'] is True
        assert metadata['row_count'] == 3
        assert metadata['column_count'] == 4
        assert len(metadata['column_names']) == 4
        assert 'Date' in metadata['column_names']

    def test_malformed_csv_handling(self):
        """Test handling of malformed CSV data"""
        malformed_csv = """Date,Description,Amount
2024-01-15,Test,100
2024-01-16,Test with "unmatched quote,200
2024-01-17,Normal,300"""
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            f.write(malformed_csv)
            temp_file_path = f.name
        
        try:
            # This should handle the malformed CSV gracefully
            df = read_csv_with_encoding_detection(temp_file_path)
            assert isinstance(df, pd.DataFrame)
            # The exact behavior depends on pandas version, but it should not crash
        except FileIngestionError:
            # It's also acceptable to raise a FileIngestionError for malformed data
            pass
        finally:
            os.unlink(temp_file_path)

    def test_different_csv_formats(self):
        """Test handling of different CSV formats"""
        # Test with semicolon separator
        semicolon_csv = """Date;Description;Amount
2024-01-15;Test;100.50
2024-01-16;Another Test;-25.00"""
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            f.write(semicolon_csv)
            temp_file_path = f.name
        
        try:
            df = read_csv_with_encoding_detection(temp_file_path, sep=';')
            assert len(df) == 2
            assert len(df.columns) == 3
        finally:
            os.unlink(temp_file_path)


if __name__ == "__main__":
    # Run tests directly
    pytest.main([__file__, "-v"])