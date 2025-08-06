"""
Unit tests for ai_assistant module

File: tests/test_ai_assistant.py
Path: financial_deduplicator/tests/test_ai_assistant.py

Tests for AI integration including mocked API responses for testing without API keys.
"""

import pytest
import pandas as pd
import json
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
import sys
from pathlib import Path

# Add the project root to the path
sys.path.insert(0, str(Path(__file__).parent.parent))

from modules.ai_assistant import (
    AIAssistant,
    AIAnalysisResult,
    AIAssistantError,
    create_ai_assistant,
    analyze_payee_match,
    suggest_category,
    find_duplicates
)


class TestAIAssistant:
    
    @pytest.fixture
    def mock_anthropic_response(self):
        """Mock response from Anthropic API"""
        mock_response = Mock()
        mock_content = Mock()
        mock_content.text = json.dumps({
            "are_same_entity": True,
            "confidence": 95,
            "reasoning": "Both names refer to AT&T, with slight formatting differences",
            "canonical_name": "AT&T"
        })
        mock_response.content = [mock_content]
        return mock_response
    
    @pytest.fixture
    def mock_openai_response(self):
        """Mock response from OpenAI API"""
        mock_response = Mock()
        mock_choice = Mock()
        mock_message = Mock()
        mock_message.content = json.dumps({
            "category": "Transportation",
            "subcategory": "Gas",
            "confidence": 90,
            "reasoning": "Shell is a gas station, amount is typical for fuel purchase"
        })
        mock_choice.message = mock_message
        mock_response.choices = [mock_choice]
        return mock_response
    
    @pytest.fixture
    def sample_transactions_df(self):
        """Sample transactions DataFrame"""
        return pd.DataFrame({
            'transaction_date': pd.date_range('2024-01-01', periods=5),
            'payee_name': ['Starbucks', 'Shell Gas', 'Amazon', 'Grocery Store', 'ATM Withdrawal'],
            'description': ['Coffee', 'Fuel', 'Online Purchase', 'Food Shopping', 'Cash'],
            'amount': [-4.50, -45.67, -89.99, -123.45, -60.00],
            'account_name': ['Credit Card'] * 5
        })

    def test_ai_assistant_initialization_missing_library(self):
        """Test initialization when AI libraries are missing"""
        with patch('modules.ai_assistant.ANTHROPIC_AVAILABLE', False):
            with pytest.raises(AIAssistantError, match="Anthropic library not available"):
                AIAssistant(provider="anthropic")

    def test_ai_assistant_initialization_missing_api_key(self):
        """Test initialization when API key is missing"""
        with patch.dict('os.environ', {}, clear=True):
            with pytest.raises(AIAssistantError, match="API key not found"):
                AIAssistant(provider="anthropic")

    def test_ai_assistant_initialization_invalid_provider(self):
        """Test initialization with invalid provider"""
        with pytest.raises(AIAssistantError, match="Unsupported AI provider"):
            AIAssistant(provider="invalid_provider")

    @patch('modules.ai_assistant.anthropic')
    def test_ai_assistant_anthropic_initialization(self, mock_anthropic):
        """Test successful Anthropic initialization"""
        with patch.dict('os.environ', {'ANTHROPIC_API_KEY': 'test_key'}):
            assistant = AIAssistant(provider="anthropic")
            assert assistant.provider == "anthropic"
            assert assistant.model == "claude-3-sonnet-20240229"
            mock_anthropic.Anthropic.assert_called_once()

    @patch('modules.ai_assistant.openai')
    def test_ai_assistant_openai_initialization(self, mock_openai):
        """Test successful OpenAI initialization"""
        with patch.dict('os.environ', {'OPENAI_API_KEY': 'test_key'}):
            assistant = AIAssistant(provider="openai")
            assert assistant.provider == "openai"
            assert assistant.model == "gpt-4"
            mock_openai.OpenAI.assert_called_once()

    @patch('modules.ai_assistant.anthropic')
    def test_analyze_payee_similarity_success(self, mock_anthropic, mock_anthropic_response):
        """Test successful payee similarity analysis"""
        with patch.dict('os.environ', {'ANTHROPIC_API_KEY': 'test_key'}):
            # Setup mock
            mock_client = Mock()
            mock_client.messages.create.return_value = mock_anthropic_response
            mock_anthropic.Anthropic.return_value = mock_client
            
            assistant = AIAssistant(provider="anthropic")
            result = assistant.analyze_payee_similarity("ATT Mobile", "AT&T Wireless")
            
            assert isinstance(result, AIAnalysisResult)
            assert result.analysis_type == "payee_similarity"
            assert result.confidence > 0.8  # Should be high confidence
            assert result.suggestion == "same_entity"
            assert "ATT" in result.reasoning or "AT&T" in result.reasoning

    @patch('modules.ai_assistant.openai')
    def test_suggest_transaction_category_success(self, mock_openai, mock_openai_response):
        """Test successful transaction category suggestion"""
        with patch.dict('os.environ', {'OPENAI_API_KEY': 'test_key'}):
            # Setup mock
            mock_client = Mock()
            mock_client.chat.completions.create.return_value = mock_openai_response
            mock_openai.OpenAI.return_value = mock_client
            
            assistant = AIAssistant(provider="openai")
            result = assistant.suggest_transaction_category("Shell Gas", "Fuel purchase", -45.67)
            
            assert isinstance(result, AIAnalysisResult)
            assert result.analysis_type == "category_suggestion"
            assert result.confidence > 0.8
            assert "Transportation" in result.suggestion or "Gas" in result.suggestion

    @patch('modules.ai_assistant.anthropic')
    def test_analyze_payee_similarity_api_error(self, mock_anthropic):
        """Test payee similarity analysis with API error"""
        with patch.dict('os.environ', {'ANTHROPIC_API_KEY': 'test_key'}):
            # Setup mock to raise exception
            mock_client = Mock()
            mock_client.messages.create.side_effect = Exception("API Error")
            mock_anthropic.Anthropic.return_value = mock_client
            
            assistant = AIAssistant(provider="anthropic")
            result = assistant.analyze_payee_similarity("ATT", "AT&T")
            
            assert isinstance(result, AIAnalysisResult)
            assert result.confidence == 0.0
            assert result.suggestion == "analysis_error"
            assert "Analysis failed" in result.reasoning

    @patch('modules.ai_assistant.anthropic')
    def test_analyze_payee_similarity_json_parse_error(self, mock_anthropic):
        """Test payee similarity analysis with JSON parsing error"""
        with patch.dict('os.environ', {'ANTHROPIC_API_KEY': 'test_key'}):
            # Setup mock with invalid JSON response
            mock_response = Mock()
            mock_content = Mock()
            mock_content.text = "Invalid JSON response"
            mock_response.content = [mock_content]
            
            mock_client = Mock()
            mock_client.messages.create.return_value = mock_response
            mock_anthropic.Anthropic.return_value = mock_client
            
            assistant = AIAssistant(provider="anthropic")
            result = assistant.analyze_payee_similarity("ATT", "AT&T")
            
            assert isinstance(result, AIAnalysisResult)
            assert result.suggestion == "analysis_error"
            assert "parsing failed" in result.reasoning

    @patch('modules.ai_assistant.anthropic')
    def test_identify_potential_duplicates(self, mock_anthropic):
        """Test duplicate detection functionality"""
        with patch.dict('os.environ', {'ANTHROPIC_API_KEY': 'test_key'}):
            # Setup mock response for duplicate detection
            mock_response = Mock()
            mock_content = Mock()
            mock_content.text = json.dumps({
                "duplicate_groups": [[1, 2], [3, 4]],
                "confidence": 85,
                "reasoning": "Transactions 1 and 2 have identical amounts and similar dates",
                "recommendations": ["Keep transaction 1, mark 2 as duplicate", "Review manually"]
            })
            mock_response.content = [mock_content]
            
            mock_client = Mock()
            mock_client.messages.create.return_value = mock_response
            mock_anthropic.Anthropic.return_value = mock_client
            
            assistant = AIAssistant(provider="anthropic")
            
            transactions = [
                {'transaction_date': '2024-01-01', 'payee_name': 'Starbucks', 'amount': -4.50},
                {'transaction_date': '2024-01-01', 'payee_name': 'Starbucks', 'amount': -4.50},
                {'transaction_date': '2024-01-02', 'payee_name': 'Shell', 'amount': -45.67},
                {'transaction_date': '2024-01-02', 'payee_name': 'Shell Gas', 'amount': -45.67}
            ]
            
            results = assistant.identify_potential_duplicates(transactions)
            
            assert isinstance(results, list)
            assert len(results) == 2  # Two duplicate groups
            
            for result in results:
                assert isinstance(result, AIAnalysisResult)
                assert result.analysis_type == "duplicate_detection"
                assert result.suggestion == "potential_duplicates"

    def test_identify_potential_duplicates_empty_list(self):
        """Test duplicate detection with empty transaction list"""
        with patch.dict('os.environ', {'ANTHROPIC_API_KEY': 'test_key'}):
            with patch('modules.ai_assistant.anthropic'):
                assistant = AIAssistant(provider="anthropic")
                results = assistant.identify_potential_duplicates([])
                assert results == []

    def test_identify_potential_duplicates_single_transaction(self):
        """Test duplicate detection with single transaction"""
        with patch.dict('os.environ', {'ANTHROPIC_API_KEY': 'test_key'}):
            with patch('modules.ai_assistant.anthropic'):
                assistant = AIAssistant(provider="anthropic")
                transactions = [{'transaction_date': '2024-01-01', 'payee_name': 'Starbucks', 'amount': -4.50}]
                results = assistant.identify_potential_duplicates(transactions)
                assert results == []

    @patch('modules.ai_assistant.anthropic')
    def test_batch_analyze_transactions(self, mock_anthropic, sample_transactions_df):
        """Test batch analysis of transactions"""
        with patch.dict('os.environ', {'ANTHROPIC_API_KEY': 'test_key'}):
            # Setup mock response for category suggestions
            mock_response = Mock()
            mock_content = Mock()
            mock_content.text = json.dumps({
                "category": "Food",
                "subcategory": "Coffee/Drinks",
                "confidence": 90,
                "reasoning": "Starbucks is a coffee shop"
            })
            mock_response.content = [mock_content]
            
            mock_client = Mock()
            mock_client.messages.create.return_value = mock_response
            mock_anthropic.Anthropic.return_value = mock_client
            
            assistant = AIAssistant(provider="anthropic")
            results = assistant.batch_analyze_transactions(
                sample_transactions_df, 
                analysis_types=["category_suggestion"]
            )
            
            assert "category_suggestion" in results
            assert len(results["category_suggestion"]) == len(sample_transactions_df)
            
            for result in results["category_suggestion"]:
                assert isinstance(result, AIAnalysisResult)
                assert result.analysis_type == "category_suggestion"

    def test_create_ai_assistant_with_env_var(self):
        """Test factory function with environment variable"""
        with patch.dict('os.environ', {'DEFAULT_AI_PROVIDER': 'anthropic', 'ANTHROPIC_API_KEY': 'test_key'}):
            with patch('modules.ai_assistant.anthropic'):
                assistant = create_ai_assistant()
                assert assistant.provider == "anthropic"

    def test_create_ai_assistant_with_override(self):
        """Test factory function with provider override"""
        with patch.dict('os.environ', {'OPENAI_API_KEY': 'test_key'}):
            with patch('modules.ai_assistant.openai'):
                assistant = create_ai_assistant(provider="openai")
                assert assistant.provider == "openai"

    def test_create_ai_assistant_failure(self):
        """Test factory function failure handling"""
        with patch.dict('os.environ', {}, clear=True):
            with pytest.raises(AIAssistantError):
                create_ai_assistant()

    @patch('modules.ai_assistant.create_ai_assistant')
    def test_analyze_payee_match_convenience_function(self, mock_create):
        """Test convenience function for payee matching"""
        mock_assistant = Mock()
        mock_result = AIAnalysisResult(
            analysis_type="payee_similarity",
            confidence=0.95,
            reasoning="Test reasoning",
            suggestion="same_entity",
            metadata={},
            provider="anthropic",
            timestamp=datetime.now()
        )
        mock_assistant.analyze_payee_similarity.return_value = mock_result
        mock_create.return_value = mock_assistant
        
        result = analyze_payee_match("ATT", "AT&T")
        
        assert isinstance(result, AIAnalysisResult)
        assert result.analysis_type == "payee_similarity"
        mock_assistant.analyze_payee_similarity.assert_called_once_with("ATT", "AT&T")

    @patch('modules.ai_assistant.create_ai_assistant')
    def test_suggest_category_convenience_function(self, mock_create):
        """Test convenience function for category suggestion"""
        mock_assistant = Mock()
        mock_result = AIAnalysisResult(
            analysis_type="category_suggestion",
            confidence=0.90,
            reasoning="Test reasoning",
            suggestion="Food|Coffee/Drinks",
            metadata={},
            provider="anthropic",
            timestamp=datetime.now()
        )
        mock_assistant.suggest_transaction_category.return_value = mock_result
        mock_create.return_value = mock_assistant
        
        result = suggest_category("Starbucks", "Coffee", -4.50)
        
        assert isinstance(result, AIAnalysisResult)
        assert result.analysis_type == "category_suggestion"
        mock_assistant.suggest_transaction_category.assert_called_once_with("Starbucks", "Coffee", -4.50)

    @patch('modules.ai_assistant.create_ai_assistant')
    def test_find_duplicates_convenience_function(self, mock_create):
        """Test convenience function for duplicate detection"""
        mock_assistant = Mock()
        mock_result = AIAnalysisResult(
            analysis_type="duplicate_detection",
            confidence=0.85,
            reasoning="Test reasoning",
            suggestion="potential_duplicates",
            metadata={},
            provider="anthropic",
            timestamp=datetime.now()
        )
        mock_assistant.identify_potential_duplicates.return_value = [mock_result]
        mock_create.return_value = mock_assistant
        
        transactions = [
            {'payee_name': 'Starbucks', 'amount': -4.50},
            {'payee_name': 'Starbucks', 'amount': -4.50}
        ]
        
        results = find_duplicates(transactions)
        
        assert isinstance(results, list)
        assert len(results) == 1
        assert isinstance(results[0], AIAnalysisResult)
        mock_assistant.identify_potential_duplicates.assert_called_once_with(transactions)

    def test_ai_analysis_result_dataclass(self):
        """Test AIAnalysisResult dataclass"""
        result = AIAnalysisResult(
            analysis_type="test",
            confidence=0.95,
            reasoning="Test reasoning",
            suggestion="test_suggestion",
            metadata={"key": "value"},
            provider="anthropic",
            timestamp=datetime.now()
        )
        
        assert result.analysis_type == "test"
        assert result.confidence == 0.95
        assert result.reasoning == "Test reasoning"
        assert result.suggestion == "test_suggestion"
        assert result.metadata["key"] == "value"
        assert result.provider == "anthropic"
        assert isinstance(result.timestamp, datetime)

    @patch('modules.ai_assistant.anthropic')
    def test_make_api_call_anthropic_format(self, mock_anthropic):
        """Test API call formatting for Anthropic"""
        with patch.dict('os.environ', {'ANTHROPIC_API_KEY': 'test_key'}):
            mock_response = Mock()
            mock_content = Mock()
            mock_content.text = "Test response"
            mock_response.content = [mock_content]
            
            mock_client = Mock()
            mock_client.messages.create.return_value = mock_response
            mock_anthropic.Anthropic.return_value = mock_client
            
            assistant = AIAssistant(provider="anthropic")
            
            messages = [
                {"role": "system", "content": "System message"},
                {"role": "user", "content": "User message"}
            ]
            
            response = assistant._make_api_call(messages)
            
            assert response == "Test response"
            mock_client.messages.create.assert_called_once()
            
            # Check that system message was extracted correctly
            call_args = mock_client.messages.create.call_args
            assert call_args[1]['system'] == "System message"
            assert len(call_args[1]['messages']) == 1
            assert call_args[1]['messages'][0]['content'] == "User message"

    @patch('modules.ai_assistant.openai')
    def test_make_api_call_openai_format(self, mock_openai):
        """Test API call formatting for OpenAI"""
        with patch.dict('os.environ', {'OPENAI_API_KEY': 'test_key'}):
            mock_response = Mock()
            mock_choice = Mock()
            mock_message = Mock()
            mock_message.content = "Test response"
            mock_choice.message = mock_message
            mock_response.choices = [mock_choice]
            
            mock_client = Mock()
            mock_client.chat.completions.create.return_value = mock_response
            mock_openai.OpenAI.return_value = mock_client
            
            assistant = AIAssistant(provider="openai")
            
            messages = [
                {"role": "system", "content": "System message"},
                {"role": "user", "content": "User message"}
            ]
            
            response = assistant._make_api_call(messages)
            
            assert response == "Test response"
            mock_client.chat.completions.create.assert_called_once()
            
            # Check that messages were passed correctly
            call_args = mock_client.chat.completions.create.call_args
            assert call_args[1]['messages'] == messages

    def test_ai_analysis_result_serialization(self):
        """Test that AIAnalysisResult can be converted to dict for JSON serialization"""
        result = AIAnalysisResult(
            analysis_type="test",
            confidence=0.95,
            reasoning="Test reasoning",
            suggestion="test_suggestion",
            metadata={"key": "value"},
            provider="anthropic",
            timestamp=datetime.now()
        )
        
        # Should be able to convert to dict
        result_dict = result.__dict__
        assert "analysis_type" in result_dict
        assert "confidence" in result_dict
        assert "reasoning" in result_dict
        assert "suggestion" in result_dict
        assert "metadata" in result_dict
        assert "provider" in result_dict
        assert "timestamp" in result_dict


if __name__ == "__main__":
    # Run tests directly
    pytest.main([__file__, "-v"])