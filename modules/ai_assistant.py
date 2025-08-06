"""
AI assistant module for intelligent transaction analysis and categorization

File: modules/ai_assistant.py
Path: financial_deduplicator/modules/ai_assistant.py

This module integrates with AI services (Anthropic Claude, OpenAI GPT) to provide
intelligent analysis of transactions including duplicate detection, category
suggestions, and payee matching with natural language reasoning.
"""

import os
import json
import logging
from typing import Dict, List, Optional, Tuple, Any, Union
from dataclasses import dataclass
from datetime import datetime
import pandas as pd

# AI service imports with error handling
try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

try:
    import openai
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False

from config.categories import get_all_categories, get_subcategories

logger = logging.getLogger(__name__)


@dataclass
class AIAnalysisResult:
    """Data class for AI analysis results"""
    analysis_type: str
    confidence: float
    reasoning: str
    suggestion: str
    metadata: Dict[str, Any]
    provider: str
    timestamp: datetime
    

class AIAssistantError(Exception):
    """Custom exception for AI assistant errors"""
    pass


class AIAssistant:
    """Main AI assistant class for transaction analysis"""
    
    def __init__(self, 
                 provider: str = "anthropic",
                 api_key: Optional[str] = None,
                 model: Optional[str] = None):
        """
        Initialize AI assistant
        
        Args:
            provider: AI provider ('anthropic' or 'openai')
            api_key: API key (will use environment variable if not provided)
            model: Specific model to use (optional)
        """
        self.provider = provider.lower()
        self.model = model
        self.client = None
        
        # Initialize the appropriate client
        if self.provider == "anthropic":
            if not ANTHROPIC_AVAILABLE:
                raise AIAssistantError("Anthropic library not available. Install with: pip install anthropic")
            
            api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
            if not api_key:
                raise AIAssistantError("Anthropic API key not found. Set ANTHROPIC_API_KEY environment variable.")
            
            self.client = anthropic.Anthropic(api_key=api_key)
            self.model = model or "claude-3-5-sonnet-20241022"
            
        elif self.provider == "openai":
            if not OPENAI_AVAILABLE:
                raise AIAssistantError("OpenAI library not available. Install with: pip install openai")
            
            api_key = api_key or os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise AIAssistantError("OpenAI API key not found. Set OPENAI_API_KEY environment variable.")
            
            self.client = openai.OpenAI(api_key=api_key)
            self.model = model or "gpt-4"
            
        else:
            raise AIAssistantError(f"Unsupported AI provider: {provider}. Use 'anthropic' or 'openai'.")
        
        logger.info(f"Initialized AI assistant with {self.provider} ({self.model})")
    
    def _make_api_call(self, messages: List[Dict[str, str]], max_tokens: int = 1000) -> str:
        """
        Make API call to the configured AI provider
        
        Args:
            messages: List of message dictionaries
            max_tokens: Maximum tokens in response
            
        Returns:
            AI response text
        """
        try:
            if self.provider == "anthropic":
                # Convert messages format for Anthropic
                system_message = None
                user_messages = []
                
                for msg in messages:
                    if msg["role"] == "system":
                        system_message = msg["content"]
                    else:
                        user_messages.append(msg)
                
                response = self.client.messages.create(
                    model=self.model,
                    max_tokens=max_tokens,
                    system=system_message,
                    messages=user_messages
                )
                
                return response.content[0].text
                
            elif self.provider == "openai":
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    max_tokens=max_tokens,
                    temperature=0.1  # Low temperature for consistent analysis
                )
                
                return response.choices[0].message.content
                
        except Exception as e:
            logger.error(f"AI API call failed: {str(e)}")
            raise AIAssistantError(f"AI API call failed: {str(e)}")
    
    def analyze_payee_similarity(self, 
                                payee1: str, 
                                payee2: str,
                                transaction_context: Optional[Dict] = None) -> AIAnalysisResult:
        """
        Use AI to analyze if two payees are the same entity
        
        Args:
            payee1: First payee name
            payee2: Second payee name  
            transaction_context: Optional context about the transactions
            
        Returns:
            AIAnalysisResult with similarity analysis
        """
        context_info = ""
        if transaction_context:
            context_info = f"\nTransaction context: {json.dumps(transaction_context, indent=2)}"
        
        messages = [
            {
                "role": "system",
                "content": """You are an expert financial analyst specializing in identifying whether different payee names refer to the same business or entity. 

Your task is to analyze two payee names and determine if they represent the same entity. Consider:
- Business name variations (ATT vs AT&T vs AT&T Wireless)
- Store locations and numbers (Starbucks #1234 vs Starbucks Coffee)
- Corporate structures (Apple Inc vs Apple Inc. vs Apple)
- Common abbreviations and formatting differences
- Different billing entities for the same company

Respond with a JSON object containing:
- "are_same_entity": boolean
- "confidence": number 0-100
- "reasoning": detailed explanation
- "canonical_name": suggested standardized name"""
            },
            {
                "role": "user", 
                "content": f"""Analyze these two payee names:

Payee 1: "{payee1}"
Payee 2: "{payee2}"{context_info}

Are these the same entity?"""
            }
        ]
        
        try:
            response = self._make_api_call(messages, max_tokens=500)
            
            # Try to parse JSON response
            try:
                result_data = json.loads(response)
                suggestion = "same_entity" if result_data.get("are_same_entity", False) else "different_entities"
                confidence = result_data.get("confidence", 0) / 100.0
                reasoning = result_data.get("reasoning", "No reasoning provided")
                canonical_name = result_data.get("canonical_name", payee1)
                
            except json.JSONDecodeError:
                # Fallback if JSON parsing fails
                suggestion = "analysis_error"
                confidence = 0.0
                reasoning = f"AI response parsing failed: {response}"
                canonical_name = payee1
            
            return AIAnalysisResult(
                analysis_type="payee_similarity",
                confidence=confidence,
                reasoning=reasoning,
                suggestion=suggestion,
                metadata={
                    "payee1": payee1,
                    "payee2": payee2,
                    "canonical_name": canonical_name,
                    "raw_response": response
                },
                provider=self.provider,
                timestamp=datetime.now()
            )
            
        except Exception as e:
            logger.error(f"Payee similarity analysis failed: {str(e)}")
            return AIAnalysisResult(
                analysis_type="payee_similarity",
                confidence=0.0,
                reasoning=f"Analysis failed: {str(e)}",
                suggestion="analysis_error", 
                metadata={"error": str(e)},
                provider=self.provider,
                timestamp=datetime.now()
            )
    
    def suggest_transaction_category(self,
                                   payee: str,
                                   description: str,
                                   amount: float,
                                   existing_categories: Optional[List[str]] = None) -> AIAnalysisResult:
        """
        Use AI to suggest a category for a transaction
        
        Args:
            payee: Payee name
            description: Transaction description
            amount: Transaction amount
            existing_categories: List of existing categories to choose from
            
        Returns:
            AIAnalysisResult with category suggestion
        """
        available_categories = existing_categories or get_all_categories()
        
        # Format category information
        category_info = ""
        for category in available_categories:
            subcategories = get_subcategories(category)
            category_info += f"- {category}: {', '.join(subcategories)}\n"
        
        messages = [
            {
                "role": "system",
                "content": f"""You are an expert financial categorization specialist. Your task is to categorize financial transactions based on the payee name, description, and amount.

Available categories and subcategories:
{category_info}

Rules:
- Choose the most specific appropriate category and subcategory
- Consider the payee name as the primary indicator
- Use transaction amount as context (e.g., small amounts might be coffee, large amounts might be major purchases)
- Be consistent with similar transactions

Respond with a JSON object containing:
- "category": main category name
- "subcategory": subcategory name  
- "confidence": number 0-100
- "reasoning": explanation for the choice
- "alternative_categories": list of other possible categories considered"""
            },
            {
                "role": "user",
                "content": f"""Categorize this transaction:

Payee: "{payee}"
Description: "{description}"
Amount: ${amount:.2f}

What category and subcategory should this be assigned?"""
            }
        ]
        
        try:
            response = self._make_api_call(messages, max_tokens=400)
            
            # Try to parse JSON response
            try:
                result_data = json.loads(response)
                category = result_data.get("category", "Uncategorized")
                subcategory = result_data.get("subcategory", "")
                confidence = result_data.get("confidence", 0) / 100.0
                reasoning = result_data.get("reasoning", "No reasoning provided")
                alternatives = result_data.get("alternative_categories", [])
                
                suggestion = f"{category}|{subcategory}" if subcategory else category
                
            except json.JSONDecodeError:
                # Fallback if JSON parsing fails
                suggestion = "Uncategorized"
                confidence = 0.0
                reasoning = f"AI response parsing failed: {response}"
                alternatives = []
            
            return AIAnalysisResult(
                analysis_type="category_suggestion",
                confidence=confidence,
                reasoning=reasoning,
                suggestion=suggestion,
                metadata={
                    "payee": payee,
                    "description": description,
                    "amount": amount,
                    "alternative_categories": alternatives,
                    "raw_response": response
                },
                provider=self.provider,
                timestamp=datetime.now()
            )
            
        except Exception as e:
            logger.error(f"Category suggestion failed: {str(e)}")
            return AIAnalysisResult(
                analysis_type="category_suggestion",
                confidence=0.0,
                reasoning=f"Analysis failed: {str(e)}",
                suggestion="Uncategorized",
                metadata={"error": str(e)},
                provider=self.provider,
                timestamp=datetime.now()
            )
    
    def identify_potential_duplicates(self,
                                    transactions: List[Dict[str, Any]],
                                    duplicate_threshold: float = 0.8) -> List[AIAnalysisResult]:
        """
        Use AI to identify potential duplicate transactions
        
        Args:
            transactions: List of transaction dictionaries
            duplicate_threshold: Confidence threshold for duplicate identification
            
        Returns:
            List of AIAnalysisResult objects for potential duplicates
        """
        if len(transactions) < 2:
            return []
        
        # Format transactions for AI analysis
        transaction_info = ""
        for i, txn in enumerate(transactions):
            transaction_info += f"Transaction {i+1}:\n"
            transaction_info += f"  Date: {txn.get('transaction_date', 'N/A')}\n"
            transaction_info += f"  Payee: {txn.get('payee_name', 'N/A')}\n"
            transaction_info += f"  Amount: ${txn.get('amount', 0):.2f}\n"
            transaction_info += f"  Description: {txn.get('description', 'N/A')}\n"
            transaction_info += f"  Account: {txn.get('account_name', 'N/A')}\n\n"
        
        messages = [
            {
                "role": "system",
                "content": """You are an expert financial analyst specializing in duplicate transaction detection. 

Your task is to analyze a group of transactions and identify which ones might be duplicates. Consider:
- Identical or very similar amounts and dates
- Same payee with slight name variations
- Credit card payments vs individual transactions (avoid double-counting)
- Transfer between accounts (same transaction appearing twice)
- Refunds and original charges
- Recurring payments with slight timing differences

Respond with a JSON object containing:
- "duplicate_groups": array of arrays, where each inner array contains transaction numbers that are likely duplicates
- "confidence": number 0-100 for overall analysis confidence
- "reasoning": detailed explanation of your analysis
- "recommendations": suggested actions for each duplicate group"""
            },
            {
                "role": "user",
                "content": f"""Analyze these transactions for potential duplicates:

{transaction_info}

Which transactions are likely duplicates?"""
            }
        ]
        
        try:
            response = self._make_api_call(messages, max_tokens=800)
            
            results = []
            
            # Try to parse JSON response
            try:
                result_data = json.loads(response)
                duplicate_groups = result_data.get("duplicate_groups", [])
                overall_confidence = result_data.get("confidence", 0) / 100.0
                reasoning = result_data.get("reasoning", "No reasoning provided")
                recommendations = result_data.get("recommendations", [])
                
                # Create results for each duplicate group
                for i, group in enumerate(duplicate_groups):
                    if len(group) >= 2:  # Only groups with 2+ transactions
                        group_transactions = [transactions[j-1] for j in group if 0 < j <= len(transactions)]
                        
                        result = AIAnalysisResult(
                            analysis_type="duplicate_detection",
                            confidence=overall_confidence,
                            reasoning=f"Group {i+1}: {reasoning}",
                            suggestion="potential_duplicates",
                            metadata={
                                "duplicate_group": group,
                                "transactions": group_transactions,
                                "recommendation": recommendations[i] if i < len(recommendations) else "Review manually",
                                "raw_response": response
                            },
                            provider=self.provider,
                            timestamp=datetime.now()
                        )
                        results.append(result)
                
            except json.JSONDecodeError:
                # Fallback if JSON parsing fails
                result = AIAnalysisResult(
                    analysis_type="duplicate_detection",
                    confidence=0.0,
                    reasoning=f"AI response parsing failed: {response}",
                    suggestion="analysis_error",
                    metadata={"error": "JSON parsing failed", "raw_response": response},
                    provider=self.provider,
                    timestamp=datetime.now()
                )
                results.append(result)
            
            return results
            
        except Exception as e:
            logger.error(f"Duplicate detection failed: {str(e)}")
            return [AIAnalysisResult(
                analysis_type="duplicate_detection",
                confidence=0.0,
                reasoning=f"Analysis failed: {str(e)}",
                suggestion="analysis_error",
                metadata={"error": str(e)},
                provider=self.provider,
                timestamp=datetime.now()
            )]
    
    def batch_analyze_transactions(self,
                                 transactions_df: pd.DataFrame,
                                 analysis_types: List[str] = None) -> Dict[str, List[AIAnalysisResult]]:
        """
        Perform batch analysis on multiple transactions
        
        Args:
            transactions_df: DataFrame with transaction data
            analysis_types: List of analysis types to perform
            
        Returns:
            Dictionary with analysis results by type
        """
        if analysis_types is None:
            analysis_types = ["category_suggestion"]
        
        results = {analysis_type: [] for analysis_type in analysis_types}
        
        logger.info(f"Starting batch analysis of {len(transactions_df)} transactions")
        
        # Category suggestions
        if "category_suggestion" in analysis_types:
            for _, row in transactions_df.iterrows():
                result = self.suggest_transaction_category(
                    payee=row.get('payee_name', ''),
                    description=row.get('description', ''),
                    amount=row.get('amount', 0.0)
                )
                results["category_suggestion"].append(result)
        
        # Duplicate detection (analyze all transactions together)
        if "duplicate_detection" in analysis_types:
            transactions_list = transactions_df.to_dict('records')
            duplicate_results = self.identify_potential_duplicates(transactions_list)
            results["duplicate_detection"] = duplicate_results
        
        logger.info(f"Batch analysis completed: {sum(len(r) for r in results.values())} total results")
        
        return results


def create_ai_assistant(provider: str = None) -> AIAssistant:
    """
    Factory function to create AI assistant with environment-based configuration
    
    Args:
        provider: AI provider override
        
    Returns:
        Configured AIAssistant instance
    """
    # Determine provider from environment or parameter
    provider = provider or os.getenv("DEFAULT_AI_PROVIDER", "anthropic")
    
    try:
        return AIAssistant(provider=provider)
    except AIAssistantError as e:
        logger.error(f"Failed to create AI assistant: {str(e)}")
        raise


# Convenience functions for common operations
def analyze_payee_match(payee1: str, payee2: str, provider: str = None) -> AIAnalysisResult:
    """Convenience function for payee matching"""
    assistant = create_ai_assistant(provider)
    return assistant.analyze_payee_similarity(payee1, payee2)


def suggest_category(payee: str, description: str, amount: float, provider: str = None) -> AIAnalysisResult:
    """Convenience function for category suggestion"""
    assistant = create_ai_assistant(provider)
    return assistant.suggest_transaction_category(payee, description, amount)


def find_duplicates(transactions: List[Dict[str, Any]], provider: str = None) -> List[AIAnalysisResult]:
    """Convenience function for duplicate detection"""
    assistant = create_ai_assistant(provider)
    return assistant.identify_potential_duplicates(transactions)