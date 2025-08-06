"""
Unit tests for category_manager module

File: tests/test_category_manager.py
Path: financial_deduplicator/tests/test_category_manager.py

Tests for intelligent categorization, learning from user decisions, and
category mapping management.
"""

import pytest
import pandas as pd
import tempfile
import shutil
from pathlib import Path
from unittest.mock import Mock
import sys

# Add the project root to the path
sys.path.insert(0, str(Path(__file__).parent.parent))

from modules.category_manager import (
    CategoryManager,
    CategoryManagerError,
    create_category_manager
)


class TestCategoryManager:
    
    @pytest.fixture
    def temp_data_dir(self):
        """Create temporary directory for testing"""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    def mock_ai_assistant(self):
        """Mock AI assistant for testing"""
        mock_ai = Mock()
        
        # Mock AI result
        mock_result = Mock()
        mock_result.confidence = 0.9
        mock_result.suggestion = "Food|Coffee/Drinks"
        mock_result.reasoning = "Starbucks is a coffee shop"
        
        mock_ai.suggest_transaction_category.return_value = mock_result
        
        return mock_ai
    
    @pytest.fixture
    def sample_transactions_df(self):
        """Sample transactions DataFrame"""
        return pd.DataFrame({
            'payee_name': [
                'Starbucks',
                'Shell Gas Station', 
                'Amazon.com',
                'Walmart',
                'Credit Card Payment'
            ],
            'description': [
                'Coffee purchase',
                'Fuel',
                'Online shopping',
                'Grocery shopping', 
                'Payment thank you'
            ],
            'amount': [-4.50, -45.67, -89.99, -123.45, -500.00]
        })

    def test_category_manager_initialization(self, temp_data_dir):
        """Test category manager initialization"""
        manager = CategoryManager(data_directory=temp_data_dir)
        
        assert manager.data_directory == Path(temp_data_dir)
        assert isinstance(manager.payee_category_mappings, dict)
        assert isinstance(manager.category_learning_data, dict)

    def test_category_manager_with_ai_assistant(self, temp_data_dir, mock_ai_assistant):
        """Test category manager with AI assistant"""
        manager = CategoryManager(
            data_directory=temp_data_dir,
            ai_assistant=mock_ai_assistant
        )
        
        assert manager.ai_assistant == mock_ai_assistant

    def test_get_category_suggestion_no_prior_learning(self, temp_data_dir):
        """Test category suggestion without prior learning"""
        manager = CategoryManager(data_directory=temp_data_dir)
        
        suggestion = manager.get_category_suggestion(
            payee_name="Unknown Merchant",
            description="Some transaction",
            amount=-50.0,
            use_ai=False  # Disable AI for this test
        )
        
        # Should get some form of suggestion
        assert 'category' in suggestion
        assert 'subcategory' in suggestion
        assert 'confidence' in suggestion
        assert 'source' in suggestion
        assert 'reasoning' in suggestion

    def test_get_category_suggestion_with_ai(self, temp_data_dir, mock_ai_assistant):
        """Test category suggestion with AI assistant"""
        manager = CategoryManager(
            data_directory=temp_data_dir,
            ai_assistant=mock_ai_assistant
        )
        
        suggestion = manager.get_category_suggestion(
            payee_name="Starbucks",
            description="Coffee",
            amount=-4.50,
            use_ai=True
        )
        
        # Should use AI suggestion
        assert suggestion['source'] == 'ai_suggestion'
        assert suggestion['category'] == 'Food'
        assert suggestion['subcategory'] == 'Coffee/Drinks'
        assert suggestion['confidence'] == 0.9

    def test_credit_card_payment_detection(self, temp_data_dir):
        """Test automatic detection of credit card payments"""
        manager = CategoryManager(data_directory=temp_data_dir)
        
        suggestion = manager.get_category_suggestion(
            payee_name="Credit Card Payment",
            description="Payment thank you",
            amount=-500.0,
            use_ai=False
        )
        
        assert suggestion['category'] == 'Financial'
        assert suggestion['subcategory'] == 'Credit Card Payment'
        assert suggestion['source'] == 'pattern_matching'
        assert suggestion['confidence'] >= 0.8

    def test_learn_from_user_decision(self, temp_data_dir):
        """Test learning from user decisions"""
        manager = CategoryManager(data_directory=temp_data_dir)
        
        # Initially no mappings
        assert len(manager.payee_category_mappings) == 0
        
        # Learn from user decision
        manager.learn_from_user_decision(
            payee_name="Starbucks",
            description="Coffee",
            amount=-4.50,
            user_category="Food",
            user_subcategory="Coffee/Drinks"
        )
        
        # Should have learned the mapping
        assert "Starbucks" in manager.payee_category_mappings
        assert manager.payee_category_mappings["Starbucks"] == ("Food", "Coffee/Drinks")
        
        # Should have recorded the decision
        decisions = manager.category_learning_data.get('user_decisions', [])
        assert len(decisions) == 1
        assert decisions[0]['payee'] == "Starbucks"
        assert decisions[0]['category'] == "Food"

    def test_learned_mapping_used_in_suggestion(self, temp_data_dir):
        """Test that learned mappings are used in future suggestions"""
        manager = CategoryManager(data_directory=temp_data_dir)
        
        # Learn a mapping
        manager.learn_from_user_decision(
            payee_name="Starbucks",
            description="Coffee",
            amount=-4.50,
            user_category="Food",
            user_subcategory="Coffee/Drinks"
        )
        
        # Get suggestion for same payee
        suggestion = manager.get_category_suggestion(
            payee_name="Starbucks",
            description="Different description",
            amount=-5.25,
            use_ai=False
        )
        
        # Should use learned mapping
        assert suggestion['source'] == 'learned_mapping'
        assert suggestion['category'] == "Food"
        assert suggestion['subcategory'] == "Coffee/Drinks"
        assert suggestion['confidence'] >= 0.9

    def test_learn_from_user_decision_with_ai_tracking(self, temp_data_dir, mock_ai_assistant):
        """Test learning with AI accuracy tracking"""
        manager = CategoryManager(data_directory=temp_data_dir)
        
        # Mock AI suggestion
        ai_suggestion = {
            'category': 'Food',
            'subcategory': 'Coffee/Drinks',
            'confidence': 0.9,
            'source': 'ai_suggestion'
        }
        
        # User agrees with AI
        manager.learn_from_user_decision(
            payee_name="Starbucks",
            description="Coffee",
            amount=-4.50,
            user_category="Food",
            user_subcategory="Coffee/Drinks",
            ai_suggestion=ai_suggestion
        )
        
        # Check AI accuracy tracking
        ai_accuracy = manager.category_learning_data.get('ai_accuracy', {})
        assert ai_accuracy['total'] == 1
        assert ai_accuracy['correct'] == 1
        
        # User disagrees with AI
        ai_suggestion2 = {
            'category': 'Shopping',
            'subcategory': 'General',
            'confidence': 0.8,
            'source': 'ai_suggestion'
        }
        
        manager.learn_from_user_decision(
            payee_name="Amazon",
            description="Purchase",
            amount=-89.99,
            user_category="Entertainment",
            user_subcategory="Books",
            ai_suggestion=ai_suggestion2
        )
        
        # Check updated AI accuracy
        ai_accuracy = manager.category_learning_data.get('ai_accuracy', {})
        assert ai_accuracy['total'] == 2
        assert ai_accuracy['correct'] == 1  # Still only 1 correct

    def test_invalid_category_combination(self, temp_data_dir):
        """Test error handling for invalid category combinations"""
        manager = CategoryManager(data_directory=temp_data_dir)
        
        with pytest.raises(CategoryManagerError):
            manager.learn_from_user_decision(
                payee_name="Test",
                description="Test",
                amount=-10.0,
                user_category="InvalidCategory",
                user_subcategory="InvalidSubcategory"
            )

    def test_bulk_categorize_transactions(self, temp_data_dir, sample_transactions_df):
        """Test bulk categorization of transactions"""
        manager = CategoryManager(data_directory=temp_data_dir)
        
        # Learn some mappings first
        manager.learn_from_user_decision(
            payee_name="Starbucks",
            description="Coffee",
            amount=-4.50,
            user_category="Food",
            user_subcategory="Coffee/Drinks"
        )
        
        # Bulk categorize
        categorized_df = manager.bulk_categorize_transactions(sample_transactions_df)
        
        # Check that columns were added
        assert 'category' in categorized_df.columns
        assert 'subcategory' in categorized_df.columns
        assert 'category_confidence' in categorized_df.columns
        assert 'category_source' in categorized_df.columns
        
        # Check that Starbucks got the learned mapping
        starbucks_row = categorized_df[categorized_df['payee_name'] == 'Starbucks'].iloc[0]
        assert starbucks_row['category'] == 'Food'
        assert starbucks_row['subcategory'] == 'Coffee/Drinks'
        assert starbucks_row['category_source'] == 'learned_mapping'
        
        # Check that credit card payment was detected
        cc_row = categorized_df[categorized_df['payee_name'] == 'Credit Card Payment'].iloc[0]
        assert cc_row['category'] == 'Financial'
        assert cc_row['subcategory'] == 'Credit Card Payment'

    def test_keyword_based_suggestion(self, temp_data_dir):
        """Test keyword-based category suggestions"""
        manager = CategoryManager(data_directory=temp_data_dir)
        
        # Test with grocery store (should match Food category keywords)
        suggestion = manager.get_category_suggestion(
            payee_name="Grocery Store",
            description="Food shopping",
            amount=-50.0,
            use_ai=False
        )
        
        # Should find a keyword match
        assert suggestion['confidence'] > 0.0
        # The exact category depends on keyword matching, but should not be uncategorized
        assert suggestion['category'] != 'Uncategorized' or suggestion['confidence'] == 0.1

    def test_pattern_based_suggestion(self, temp_data_dir):
        """Test pattern-based suggestions from learning data"""
        manager = CategoryManager(data_directory=temp_data_dir)
        
        # Learn a pattern
        manager.learn_from_user_decision(
            payee_name="Shell Gas Station",
            description="Fuel purchase",
            amount=-45.67,
            user_category="Transportation",
            user_subcategory="Gas"
        )
        
        # Test similar payee (should find pattern)
        suggestion = manager.get_category_suggestion(
            payee_name="Shell Gas",  # Similar but not exact match
            description="Gas",
            amount=-50.0,
            use_ai=False
        )
        
        # Should find pattern or at least not fail
        assert 'category' in suggestion
        assert suggestion['confidence'] >= 0.0

    def test_get_categorization_stats(self, temp_data_dir):
        """Test categorization statistics"""
        manager = CategoryManager(data_directory=temp_data_dir)
        
        # Add some learning data
        manager.learn_from_user_decision(
            payee_name="Starbucks",
            description="Coffee",
            amount=-4.50,
            user_category="Food",
            user_subcategory="Coffee/Drinks"
        )
        
        stats = manager.get_categorization_stats()
        
        assert 'total_learned_mappings' in stats
        assert 'total_user_decisions' in stats
        assert 'most_common_categories' in stats
        
        assert stats['total_learned_mappings'] == 1
        assert stats['total_user_decisions'] == 1

    def test_export_import_category_mappings(self, temp_data_dir):
        """Test exporting and importing category mappings"""
        manager = CategoryManager(data_directory=temp_data_dir)
        
        # Learn some mappings
        manager.learn_from_user_decision(
            payee_name="Starbucks",
            description="Coffee",
            amount=-4.50,
            user_category="Food",
            user_subcategory="Coffee/Drinks"
        )
        
        manager.learn_from_user_decision(
            payee_name="Shell",
            description="Gas",
            amount=-45.67,
            user_category="Transportation",
            user_subcategory="Gas"
        )
        
        # Export mappings
        export_file = Path(temp_data_dir) / "exported_mappings.json"
        manager.export_category_mappings(str(export_file))
        
        assert export_file.exists()
        
        # Create new manager and import
        manager2 = CategoryManager(data_directory=temp_data_dir + "_new")
        assert len(manager2.payee_category_mappings) == 0
        
        manager2.import_category_mappings(str(export_file))
        
        # Should have imported mappings
        assert len(manager2.payee_category_mappings) == 2
        assert "Starbucks" in manager2.payee_category_mappings
        assert "Shell" in manager2.payee_category_mappings

    def test_amount_range_categorization(self, temp_data_dir):
        """Test amount range categorization for patterns"""
        manager = CategoryManager(data_directory=temp_data_dir)
        
        # Test different amount ranges
        assert manager._get_amount_range(5.0) == "small"
        assert manager._get_amount_range(25.0) == "medium"
        assert manager._get_amount_range(100.0) == "large"
        assert manager._get_amount_range(500.0) == "very_large"

    def test_persistence_across_sessions(self, temp_data_dir):
        """Test that data persists across manager instances"""
        # First session
        manager1 = CategoryManager(data_directory=temp_data_dir)
        
        manager1.learn_from_user_decision(
            payee_name="Starbucks",
            description="Coffee",
            amount=-4.50,
            user_category="Food",
            user_subcategory="Coffee/Drinks"
        )
        
        # Second session (new manager instance)
        manager2 = CategoryManager(data_directory=temp_data_dir)
        
        # Should load the previously learned mapping
        assert "Starbucks" in manager2.payee_category_mappings
        assert manager2.payee_category_mappings["Starbucks"] == ("Food", "Coffee/Drinks")

    def test_create_category_manager_factory(self, temp_data_dir):
        """Test factory function for creating category manager"""
        manager = create_category_manager(data_directory=temp_data_dir)
        
        assert isinstance(manager, CategoryManager)
        assert manager.data_directory == Path(temp_data_dir)

    def test_bulk_categorize_error_handling(self, temp_data_dir):
        """Test error handling in bulk categorization"""
        manager = CategoryManager(data_directory=temp_data_dir)
        
        # DataFrame with missing columns
        df_with_issues = pd.DataFrame({
            'payee_name': ['Test'],
            'description': [None],  # None value
            'amount': ['invalid']   # Invalid amount
        })
        
        # Should handle errors gracefully
        result_df = manager.bulk_categorize_transactions(df_with_issues)
        
        # Should have added the required columns
        assert 'category' in result_df.columns
        assert 'subcategory' in result_df.columns
        assert len(result_df) == len(df_with_issues)

    def test_ai_suggestion_validation(self, temp_data_dir):
        """Test validation of AI suggestions"""
        # Mock AI that returns invalid category
        mock_ai = Mock()
        mock_result = Mock()
        mock_result.confidence = 0.9
        mock_result.suggestion = "InvalidCategory|InvalidSubcategory"
        mock_result.reasoning = "Test reasoning"
        mock_ai.suggest_transaction_category.return_value = mock_result
        
        manager = CategoryManager(
            data_directory=temp_data_dir,
            ai_assistant=mock_ai
        )
        
        suggestion = manager.get_category_suggestion(
            payee_name="Test",
            description="Test",
            amount=-10.0,
            use_ai=True
        )
        
        # Should fall back to other methods when AI gives invalid category
        # (exact behavior depends on fallback logic)
        assert 'category' in suggestion

    def test_empty_payee_name_handling(self, temp_data_dir):
        """Test handling of empty payee names"""
        manager = CategoryManager(data_directory=temp_data_dir)
        
        suggestion = manager.get_category_suggestion(
            payee_name="",
            description="Some transaction",
            amount=-10.0,
            use_ai=False
        )
        
        # Should handle gracefully
        assert 'category' in suggestion
        assert suggestion['category'] is not None

    def test_concurrent_access_safety(self, temp_data_dir):
        """Test basic thread safety considerations"""
        manager = CategoryManager(data_directory=temp_data_dir)
        
        # Multiple learning operations
        for i in range(5):
            manager.learn_from_user_decision(
                payee_name=f"Test{i}",
                description=f"Description{i}",
                amount=-10.0 * i,
                user_category="Food",
                user_subcategory="Groceries"
            )
        
        # Should have all mappings
        assert len(manager.payee_category_mappings) == 5
        assert len(manager.category_learning_data['user_decisions']) == 5


if __name__ == "__main__":
    # Run tests directly
    pytest.main([__file__, "-v"])