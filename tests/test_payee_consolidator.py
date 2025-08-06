"""
Unit tests for payee_consolidator module

File: tests/test_payee_consolidator.py
Path: financial_deduplicator/tests/test_payee_consolidator.py

Tests for payee name normalization, similarity matching, and consolidation logic.
"""

import pytest
import pandas as pd
import numpy as np
import sys
from pathlib import Path

# Add the project root to the path
sys.path.insert(0, str(Path(__file__).parent.parent))

from modules.payee_consolidator import (
    normalize_payee_name,
    calculate_payee_similarity,
    find_similar_payees,
    suggest_canonical_payee_name,
    build_payee_mapping_dict,
    apply_payee_mapping,
    extract_payee_variations,
    consolidate_payees,
    generate_payee_consolidation_suggestions,
    PayeeConsolidationError
)


class TestPayeeConsolidator:
    
    @pytest.fixture
    def sample_payee_df(self):
        """DataFrame with various payee name variations"""
        return pd.DataFrame({
            'transaction_date': pd.date_range('2024-01-01', periods=10),
            'payee_name': [
                'ATT Mobile',
                'AT&T Wireless', 
                'AT & T',
                'Starbucks #1234',
                'STARBUCKS COFFEE',
                'Starbucks',
                'Amazon.com',
                'AMAZON',
                'Walmart Supercenter',
                'Walmart'
            ],
            'amount': [-85.50, -85.50, -85.50, -4.50, -5.25, -4.75, -89.99, -45.67, -123.45, -67.89],
            'account_name': ['Credit Card'] * 10
        })
    
    @pytest.fixture
    def business_suffix_payees(self):
        """Payee names with business suffixes"""
        return [
            'Apple Inc.',
            'Apple Inc',
            'APPLE INCORPORATED',
            'Microsoft Corp.',
            'Microsoft Corporation',
            'MICROSOFT CORP'
        ]

    def test_normalize_payee_name_basic(self):
        """Test basic payee name normalization"""
        test_cases = [
            ('ATT Mobile', 'ATT MOBILE'),
            ('AT&T Wireless', 'ATANDT WIRELESS'),
            ('Starbucks #1234', 'STARBUCKS'),
            ('THE Home Depot', 'HOME DEPOT'),
            ('Apple Inc.', 'APPLE'),
            ('  Extra   Spaces  ', 'EXTRA SPACES'),
        ]
        
        for input_name, expected in test_cases:
            result = normalize_payee_name(input_name)
            assert result == expected, f"Expected '{expected}', got '{result}' for input '{input_name}'"

    def test_normalize_payee_name_edge_cases(self):
        """Test edge cases in payee name normalization"""
        assert normalize_payee_name(None) == ""
        assert normalize_payee_name("") == ""
        assert normalize_payee_name("   ") == ""
        assert normalize_payee_name(np.nan) == ""

    def test_calculate_payee_similarity_identical(self):
        """Test similarity calculation for identical payees"""
        similarity = calculate_payee_similarity('ATT Mobile', 'ATT MOBILE')
        
        # Should be perfect match after normalization
        assert similarity['ratio'] == 100.0
        assert similarity['token_set_ratio'] == 100.0

    def test_calculate_payee_similarity_similar(self):
        """Test similarity calculation for similar payees"""
        similarity = calculate_payee_similarity('ATT Mobile', 'AT&T Wireless')
        
        # Should have high similarity scores
        assert similarity['ratio'] > 70
        assert similarity['token_set_ratio'] > 70

    def test_calculate_payee_similarity_different(self):
        """Test similarity calculation for different payees"""
        similarity = calculate_payee_similarity('Starbucks', 'McDonald\'s')
        
        # Should have low similarity scores
        assert similarity['ratio'] < 50
        assert all(score < 50 for score in similarity.values())

    def test_find_similar_payees_basic(self):
        """Test finding similar payees with basic cases"""
        payee_list = ['ATT Mobile', 'AT&T Wireless', 'Starbucks', 'STARBUCKS COFFEE', 'Amazon']
        
        groups = find_similar_payees(payee_list, similarity_threshold=80.0)
        
        # Should group ATT variations together and Starbucks variations together
        att_group = None
        starbucks_group = None
        
        for group in groups:
            if 'ATT Mobile' in group or 'AT&T Wireless' in group:
                att_group = group
            if 'Starbucks' in group or 'STARBUCKS COFFEE' in group:
                starbucks_group = group
        
        assert att_group is not None, "Should find ATT group"
        assert len(att_group) >= 2, "ATT group should have multiple variations"
        
        assert starbucks_group is not None, "Should find Starbucks group"
        assert len(starbucks_group) >= 2, "Starbucks group should have multiple variations"

    def test_find_similar_payees_empty_list(self):
        """Test finding similar payees with empty list"""
        groups = find_similar_payees([])
        assert groups == []

    def test_find_similar_payees_single_item(self):
        """Test finding similar payees with single item"""
        groups = find_similar_payees(['Starbucks'])
        assert len(groups) == 1
        assert groups[0] == ['Starbucks']

    def test_suggest_canonical_payee_name(self):
        """Test canonical payee name suggestion"""
        # Test with duplicates - should prefer most common
        group1 = ['ATT Mobile', 'AT&T Wireless', 'ATT Mobile']
        canonical1 = suggest_canonical_payee_name(group1)
        assert canonical1 == 'ATT Mobile'  # Most common
        
        # Test with tie - should prefer longest
        group2 = ['ATT', 'AT&T Wireless Services']
        canonical2 = suggest_canonical_payee_name(group2)
        assert canonical2 == 'AT&T Wireless Services'  # Longest

    def test_suggest_canonical_payee_name_edge_cases(self):
        """Test edge cases for canonical name suggestion"""
        assert suggest_canonical_payee_name([]) == ""
        assert suggest_canonical_payee_name(['Single']) == 'Single'

    def test_build_payee_mapping_dict(self):
        """Test building payee mapping dictionary"""
        similar_groups = [
            ['ATT Mobile', 'AT&T Wireless'],
            ['Starbucks', 'STARBUCKS COFFEE'],
            ['Amazon']  # Single item group
        ]
        
        mapping = build_payee_mapping_dict(similar_groups)
        
        # Check that similar payees map to the same canonical name
        att_canonical = mapping.get('ATT Mobile')
        assert mapping.get('AT&T Wireless') == att_canonical
        
        starbucks_canonical = mapping.get('Starbucks')
        assert mapping.get('STARBUCKS COFFEE') == starbucks_canonical
        
        # Single item should map to itself
        assert mapping.get('Amazon') == 'Amazon'

    def test_apply_payee_mapping(self, sample_payee_df):
        """Test applying payee mapping to DataFrame"""
        mapping_dict = {
            'ATT Mobile': 'AT&T',
            'AT&T Wireless': 'AT&T',
            'AT & T': 'AT&T',
            'STARBUCKS COFFEE': 'Starbucks',
            'Amazon.com': 'Amazon',
            'AMAZON': 'Amazon'
        }
        
        result_df = apply_payee_mapping(sample_payee_df, mapping_dict)
        
        # Check that mappings were applied
        assert 'AT&T' in result_df['payee_name'].values
        assert 'Amazon' in result_df['payee_name'].values
        
        # Check that unmapped payees remain unchanged
        assert 'Starbucks #1234' in result_df['payee_name'].values

    def test_apply_payee_mapping_missing_column(self):
        """Test applying payee mapping with missing column"""
        df = pd.DataFrame({'amount': [100]})
        mapping_dict = {'Test': 'Test'}
        
        with pytest.raises(PayeeConsolidationError):
            apply_payee_mapping(df, mapping_dict, 'missing_column')

    def test_extract_payee_variations(self, sample_payee_df):
        """Test extracting payee variations from DataFrame"""
        analysis = extract_payee_variations(sample_payee_df)
        
        assert 'total_unique_payees' in analysis
        assert 'payee_list' in analysis
        assert 'payee_frequencies' in analysis
        assert 'most_common_payees' in analysis
        assert 'single_occurrence_payees' in analysis
        
        assert analysis['total_unique_payees'] > 0
        assert len(analysis['payee_list']) == analysis['total_unique_payees']

    def test_consolidate_payees_complete_pipeline(self, sample_payee_df):
        """Test complete payee consolidation pipeline"""
        consolidated_df, report = consolidate_payees(sample_payee_df, similarity_threshold=80.0)
        
        # Check that consolidation was successful
        assert report['consolidation_successful'] is True
        assert 'payee_analysis' in report
        assert 'similar_groups' in report
        assert 'mapping_applied' in report
        
        # Check that some consolidation occurred
        original_unique = report['original_unique_payees']
        final_unique = report['final_unique_payees']
        assert final_unique <= original_unique
        
        # DataFrame should have same number of rows
        assert len(consolidated_df) == len(sample_payee_df)

    def test_consolidate_payees_with_custom_mappings(self, sample_payee_df):
        """Test consolidation with custom mappings"""
        custom_mappings = {
            'Walmart Supercenter': 'Walmart',
            'Walmart': 'Walmart'
        }
        
        consolidated_df, report = consolidate_payees(
            sample_payee_df, 
            custom_mappings=custom_mappings
        )
        
        # Custom mappings should be applied
        assert 'Walmart' in consolidated_df['payee_name'].values
        assert 'Walmart Supercenter' not in consolidated_df['payee_name'].values

    def test_generate_payee_consolidation_suggestions(self, sample_payee_df):
        """Test generating payee consolidation suggestions"""
        suggestions = generate_payee_consolidation_suggestions(sample_payee_df)
        
        assert isinstance(suggestions, list)
        
        if suggestions:  # If suggestions were generated
            suggestion = suggestions[0]
            assert 'group' in suggestion
            assert 'suggested_canonical' in suggestion
            assert 'total_transactions' in suggestion
            assert 'average_similarity' in suggestion
            assert 'confidence' in suggestion
            assert suggestion['confidence'] in ['high', 'medium', 'low']

    def test_business_suffix_removal(self, business_suffix_payees):
        """Test that business suffixes are properly removed"""
        normalized = [normalize_payee_name(payee) for payee in business_suffix_payees]
        
        # All Apple variations should normalize to just 'APPLE'
        apple_normalized = [n for n in normalized if 'APPLE' in n]
        assert all(n == 'APPLE' for n in apple_normalized)
        
        # All Microsoft variations should normalize to just 'MICROSOFT'
        microsoft_normalized = [n for n in normalized if 'MICROSOFT' in n]
        assert all(n == 'MICROSOFT' for n in microsoft_normalized)

    def test_consolidation_with_high_threshold(self, sample_payee_df):
        """Test consolidation with high similarity threshold"""
        consolidated_df, report = consolidate_payees(sample_payee_df, similarity_threshold=95.0)
        
        # With high threshold, fewer consolidations should occur
        assert report['consolidation_successful'] is True
        
        # Should still reduce some duplicates (exact matches after normalization)
        original_unique = report['original_unique_payees']
        final_unique = report['final_unique_payees']
        assert final_unique <= original_unique

    def test_consolidation_with_low_threshold(self, sample_payee_df):
        """Test consolidation with low similarity threshold"""
        consolidated_df, report = consolidate_payees(sample_payee_df, similarity_threshold=60.0)
        
        # With low threshold, more consolidations should occur
        assert report['consolidation_successful'] is True
        
        original_unique = report['original_unique_payees']
        final_unique = report['final_unique_payees']
        
        # Should have significant consolidation
        assert final_unique < original_unique

    def test_payee_with_numbers_and_locations(self):
        """Test payee normalization with store numbers and locations"""
        test_payees = [
            'Starbucks #1234',
            'Starbucks Store 5678',  
            'McDonald\'s #9999',
            'Target Store T-1234',
            'Walmart 12345'
        ]
        
        normalized = [normalize_payee_name(payee) for payee in test_payees]
        
        # Store numbers should be removed
        assert 'STARBUCKS' in normalized
        assert 'MCDONALDS' in normalized
        assert 'TARGET' in normalized
        assert 'WALMART' in normalized
        
        # No numbers should remain in the normalized names
        for norm_name in normalized:
            assert not any(char.isdigit() for char in norm_name.replace(' ', ''))

    def test_empty_and_null_payees(self):
        """Test handling of empty and null payee names"""
        df = pd.DataFrame({
            'payee_name': ['Valid Payee', '', None, np.nan, '   ', 'Another Valid'],
            'amount': [100, 200, 300, 400, 500, 600],
            'transaction_date': pd.date_range('2024-01-01', periods=6)
        })
        
        consolidated_df, report = consolidate_payees(df)
        
        # Should handle null/empty values gracefully
        assert report['consolidation_successful'] is True
        assert len(consolidated_df) == len(df)

    def test_case_insensitive_matching(self):
        """Test that payee matching is case insensitive"""
        payees = ['starbucks', 'STARBUCKS', 'Starbucks', 'StArBuCkS']
        
        groups = find_similar_payees(payees, similarity_threshold=85.0)
        
        # All variations should be grouped together
        starbucks_groups = [group for group in groups if len(group) > 1]
        assert len(starbucks_groups) >= 1
        
        # The group should contain all variations
        main_group = max(starbucks_groups, key=len)
        assert len(main_group) == len(payees)

    def test_special_characters_handling(self):
        """Test handling of special characters in payee names"""
        similarity = calculate_payee_similarity('AT&T Mobile', 'AT+T Mobile')
        assert similarity['ratio'] > 80  # Should be similar despite different symbols
        
        similarity2 = calculate_payee_similarity('McDonald\'s', 'McDonalds')
        assert similarity2['ratio'] > 80  # Should handle apostrophes

    def test_suggestion_confidence_levels(self):
        """Test that confidence levels are assigned correctly"""
        # Create payees with varying similarity levels
        df = pd.DataFrame({
            'payee_name': [
                'ATT Mobile',      # High similarity group
                'AT&T Mobile', 
                'Starbuxs',        # Medium similarity (typo)
                'Starbucks',
                'McDonald',        # Low similarity 
                'McDonalds Restaurant'
            ],
            'amount': [100, 100, 50, 50, 25, 25],
            'transaction_date': pd.date_range('2024-01-01', periods=6)
        })
        
        suggestions = generate_payee_consolidation_suggestions(df, similarity_threshold=70.0)
        
        # Check that confidence levels vary appropriately
        confidence_levels = [s['confidence'] for s in suggestions]
        assert 'high' in confidence_levels or 'medium' in confidence_levels
        
        # High confidence suggestions should have higher similarity
        high_conf_suggestions = [s for s in suggestions if s['confidence'] == 'high']
        if high_conf_suggestions:
            assert all(s['average_similarity'] > 90 for s in high_conf_suggestions)


if __name__ == "__main__":
    # Run tests directly
    pytest.main([__file__, "-v"])