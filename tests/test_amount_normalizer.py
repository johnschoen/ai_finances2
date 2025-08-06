"""
Unit tests for amount_normalizer module
"""

import pytest
import pandas as pd
import numpy as np
import sys
from pathlib import Path

# Add the project root to the path
sys.path.insert(0, str(Path(__file__).parent.parent))

from modules.amount_normalizer import (
    detect_amount_format,
    clean_amount_value,
    normalize_single_amount_column,
    normalize_debit_credit_columns,
    validate_amount_data,
    apply_amount_corrections,
    normalize_amounts,
    AmountNormalizationError
)


class TestAmountNormalizer:
    
    @pytest.fixture
    def single_amount_df(self):
        """DataFrame with single amount column"""
        return pd.DataFrame({
            'date': ['2024-01-15', '2024-01-16', '2024-01-17'],
            'description': ['Store A', 'Store B', 'Store C'],
            'amount': ['-45.67', '2500.00', '($32.18)'],  # Note: mixed formats
            'account': ['Checking', 'Checking', 'Credit']
        })
    
    @pytest.fixture
    def debit_credit_df(self):
        """DataFrame with separate debit/credit columns"""
        return pd.DataFrame({
            'date': ['2024-01-15', '2024-01-16', '2024-01-17', '2024-01-18'],
            'description': ['Electric Bill', 'Salary', 'Coffee', 'ATM'],
            'debit': [120.50, '', 4.75, 60.00],
            'credit': ['', 3200.00, '', ''],
            'account': ['Checking', 'Checking', 'Checking', 'Checking']
        })
    
    @pytest.fixture
    def currency_symbols_df(self):
        """DataFrame with various currency symbols"""
        return pd.DataFrame({
            'date': ['2024-01-15', '2024-01-16'],
            'description': ['Purchase A', 'Purchase B'],
            'Amount $': ['$45.67', '($32.18)'],
            'account': ['Credit', 'Credit']
        })

    def test_detect_amount_format_single_column(self, single_amount_df):
        """Test detection of single amount column"""
        format_info = detect_amount_format(single_amount_df)
        
        assert format_info['format_type'] == 'single_column'
        assert format_info['amount_column'] == 'amount'
        assert format_info['has_signed_amounts'] is True
        assert format_info['parentheses_for_negative'] is True

    def test_detect_amount_format_debit_credit(self, debit_credit_df):
        """Test detection of debit/credit columns"""
        format_info = detect_amount_format(debit_credit_df)
        
        assert format_info['format_type'] == 'debit_credit_columns'
        assert format_info['debit_column'] == 'debit'
        assert format_info['credit_column'] == 'credit'

    def test_detect_amount_format_with_currency(self, currency_symbols_df):
        """Test detection with currency symbols"""
        format_info = detect_amount_format(currency_symbols_df)
        
        assert format_info['format_type'] == 'single_column'
        assert format_info['amount_column'] == 'Amount $'
        assert '$' in format_info['currency_symbols_found']

    def test_detect_amount_format_no_amount_columns(self):
        """Test error when no amount columns are found"""
        df_no_amounts = pd.DataFrame({
            'date': ['2024-01-15'],
            'description': ['Test'],
            'category': ['Food']
        })
        
        with pytest.raises(AmountNormalizationError):
            detect_amount_format(df_no_amounts)

    def test_clean_amount_value_basic(self):
        """Test basic amount value cleaning"""
        assert clean_amount_value('45.67') == 45.67
        assert clean_amount_value('-32.18') == -32.18
        assert clean_amount_value('(25.50)') == -25.50
        assert clean_amount_value('$1,234.56') == 1234.56

    def test_clean_amount_value_edge_cases(self):
        """Test edge cases in amount cleaning"""
        assert clean_amount_value('') is None
        assert clean_amount_value(None) is None
        assert clean_amount_value(np.nan) is None
        assert clean_amount_value('invalid') is None
        assert clean_amount_value(0) == 0.0
        assert clean_amount_value('0.00') == 0.0

    def test_clean_amount_value_currency_symbols(self):
        """Test cleaning with various currency symbols"""
        assert clean_amount_value('$45.67') == 45.67
        assert clean_amount_value('£32.18') == 32.18
        assert clean_amount_value('€25.50') == 25.50
        assert clean_amount_value('¥1000') == 1000.0

    def test_normalize_single_amount_column(self, single_amount_df):
        """Test normalization of single amount column"""
        normalized_df = normalize_single_amount_column(single_amount_df, 'amount')
        
        assert 'amount' in normalized_df.columns
        assert len(normalized_df) == len(single_amount_df)
        
        # Check specific values
        amounts = normalized_df['amount'].tolist()
        assert amounts[0] == -45.67  # '-45.67'
        assert amounts[1] == 2500.00  # '2500.00'
        assert amounts[2] == -32.18   # '($32.18)'

    def test_normalize_debit_credit_columns(self, debit_credit_df):
        """Test normalization of debit/credit columns"""
        normalized_df = normalize_debit_credit_columns(debit_credit_df, 'debit', 'credit')
        
        assert 'amount' in normalized_df.columns
        assert 'debit' not in normalized_df.columns
        assert 'credit' not in normalized_df.columns
        
        # Check specific values
        amounts = normalized_df['amount'].tolist()
        assert amounts[0] == -120.50   # Debit becomes negative
        assert amounts[1] == 3200.00   # Credit stays positive
        assert amounts[2] == -4.75     # Debit becomes negative
        assert amounts[3] == -60.00    # Debit becomes negative

    def test_validate_amount_data_good_data(self):
        """Test validation with good amount data"""
        df = pd.DataFrame({
            'amount': [100.0, -50.0, 75.25, -25.75, 0.0]
        })
        
        validation = validate_amount_data(df)
        
        assert validation['validation_passed'] is True
        assert validation['valid_amounts'] == 5
        assert validation['null_amounts'] == 0
        assert validation['positive_amounts'] == 2
        assert validation['negative_amounts'] == 2
        assert validation['zero_amounts'] == 1

    def test_validate_amount_data_with_issues(self):
        """Test validation with problematic data"""
        df = pd.DataFrame({
            'amount': [100.0, None, None, None, 0.0]  # 60% null values
        })
        
        validation = validate_amount_data(df)
        
        assert validation['validation_passed'] is False
        assert validation['null_amounts'] == 3
        assert len(validation['issues']) > 0

    def test_validate_amount_data_unusual_values(self):
        """Test detection of unusual values"""
        df = pd.DataFrame({
            'amount': [100000.0, 0.001, -200000.0, 50.0]  # Very large and very small values
        })
        
        validation = validate_amount_data(df)
        
        assert len(validation['unusual_values']) > 0

    def test_apply_amount_corrections_cents_to_dollars(self):
        """Test cents to dollars conversion"""
        df = pd.DataFrame({
            'amount': [4567.0, 12500.0, 3218.0]  # Values that look like cents
        })
        
        corrections = {'convert_cents_to_dollars': True}
        corrected_df = apply_amount_corrections(df, corrections)
        
        # Values should be divided by 100
        expected_amounts = [45.67, 125.00, 32.18]
        actual_amounts = corrected_df['amount'].tolist()
        
        for expected, actual in zip(expected_amounts, actual_amounts):
            assert abs(expected - actual) < 0.001

    def test_apply_amount_corrections_flip_signs(self):
        """Test sign flipping correction"""
        df = pd.DataFrame({
            'amount': [45.67, -32.18, 0.0]
        })
        
        corrections = {'flip_signs': True}
        corrected_df = apply_amount_corrections(df, corrections)
        
        # Signs should be flipped
        expected_amounts = [-45.67, 32.18, 0.0]
        actual_amounts = corrected_df['amount'].tolist()
        
        for expected, actual in zip(expected_amounts, actual_amounts):
            assert abs(expected - actual) < 0.001

    def test_apply_amount_corrections_value_replacements(self):
        """Test specific value replacements"""
        df = pd.DataFrame({
            'amount': [100.0, 999.99, 50.0, 999.99]
        })
        
        corrections = {
            'value_replacements': {999.99: 0.0}
        }
        corrected_df = apply_amount_corrections(df, corrections)
        
        # 999.99 values should be replaced with 0.0
        expected_amounts = [100.0, 0.0, 50.0, 0.0]
        actual_amounts = corrected_df['amount'].tolist()
        
        assert actual_amounts == expected_amounts

    def test_normalize_amounts_single_column_pipeline(self, single_amount_df):
        """Test complete normalization pipeline with single amount column"""
        normalized_df, report = normalize_amounts(single_amount_df)
        
        assert report['normalization_successful'] is True
        assert report['format_detected']['format_type'] == 'single_column'
        assert 'amount' in normalized_df.columns
        assert len(normalized_df) == len(single_amount_df)
        
        # Check that values were properly normalized
        amounts = normalized_df['amount'].dropna().tolist()
        assert -45.67 in amounts
        assert 2500.00 in amounts
        assert -32.18 in amounts

    def test_normalize_amounts_debit_credit_pipeline(self, debit_credit_df):
        """Test complete normalization pipeline with debit/credit columns"""
        normalized_df, report = normalize_amounts(debit_credit_df)
        
        assert report['normalization_successful'] is True
        assert report['format_detected']['format_type'] == 'debit_credit_columns'
        assert 'amount' in normalized_df.columns
        assert 'debit' not in normalized_df.columns
        assert 'credit' not in normalized_df.columns

    def test_normalize_amounts_with_corrections(self, single_amount_df):
        """Test normalization with corrections applied"""
        corrections = {'flip_signs': True}
        normalized_df, report = normalize_amounts(single_amount_df, corrections=corrections)
        
        assert report['normalization_successful'] is True
        assert 'corrections_applied' in report['steps_completed']
        assert report['corrections_applied'] == corrections

    def test_normalize_amounts_custom_format(self, single_amount_df):
        """Test normalization with custom format specification"""
        custom_format = {
            'format_type': 'single_column',
            'amount_column': 'amount'
        }
        
        normalized_df, report = normalize_amounts(single_amount_df, custom_format=custom_format)
        
        assert report['normalization_successful'] is True
        assert report['format_detected'] == custom_format

    def test_normalize_amounts_no_amount_columns(self):
        """Test normalization failure when no amount columns exist"""
        df_no_amounts = pd.DataFrame({
            'date': ['2024-01-15'],
            'description': ['Test'],
            'category': ['Food']
        })
        
        with pytest.raises(AmountNormalizationError):
            normalize_amounts(df_no_amounts)

    def test_mixed_debit_credit_values(self):
        """Test handling of rows with both debit and credit values"""
        df = pd.DataFrame({
            'date': ['2024-01-15', '2024-01-16'],
            'description': ['Transaction 1', 'Transaction 2'],
            'debit': [100.0, 50.0],
            'credit': [25.0, 75.0],  # Both columns have values
            'account': ['Checking', 'Checking']
        })
        
        normalized_df = normalize_debit_credit_columns(df, 'debit', 'credit')
        
        # Should calculate credit - debit when both are present
        amounts = normalized_df['amount'].tolist()
        assert amounts[0] == -75.0  # 25 - 100
        assert amounts[1] == 25.0   # 75 - 50

    def test_accounting_format_parentheses(self):
        """Test handling of accounting format with parentheses for negatives"""
        df = pd.DataFrame({
            'amount': ['100.00', '(50.25)', '75.50', '(125.75)']
        })
        
        normalized_df = normalize_single_amount_column(df, 'amount')
        amounts = normalized_df['amount'].tolist()
        
        assert amounts[0] == 100.00
        assert amounts[1] == -50.25
        assert amounts[2] == 75.50
        assert amounts[3] == -125.75

    def test_comma_separated_thousands(self):
        """Test handling of comma-separated thousands"""
        test_values = ['1,234.56', '(2,500.00)', '$10,000.75', '500.25']
        expected_values = [1234.56, -2500.00, 10000.75, 500.25]
        
        for test_val, expected in zip(test_values, expected_values):
            result = clean_amount_value(test_val)
            assert abs(result - expected) < 0.001

    def test_validation_amount_range(self):
        """Test validation amount range calculation"""
        df = pd.DataFrame({
            'amount': [-1000.0, 500.0, -250.75, 1250.25, 0.0]
        })
        
        validation = validate_amount_data(df)
        
        assert validation['amount_range']['min'] == -1000.0
        assert validation['amount_range']['max'] == 1250.25

    def test_empty_dataframe_validation(self):
        """Test validation with empty DataFrame"""
        df = pd.DataFrame({'amount': []})
        
        validation = validate_amount_data(df)
        
        assert validation['total_rows'] == 0
        assert validation['valid_amounts'] == 0
        assert validation['amount_range']['min'] is None

    def test_all_null_amounts(self):
        """Test handling of DataFrame with all null amounts"""
        df = pd.DataFrame({
            'amount': [None, np.nan, '', None]
        })
        
        validation = validate_amount_data(df)
        
        assert validation['null_amounts'] == 4
        assert validation['valid_amounts'] == 0
        assert validation['validation_passed'] is False


if __name__ == "__main__":
    # Run tests directly
    pytest.main([__file__, "-v"])