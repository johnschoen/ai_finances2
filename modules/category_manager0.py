"""
Category management module for intelligent transaction categorization

File: modules/category_manager.py
Path: financial_deduplicator/modules/category_manager.py

This module handles intelligent categorization of transactions using AI assistance,
learning from user decisions, and maintaining payee-category mappings for
automatic categorization of future transactions.
"""

import pandas as pd
import numpy as np
import json
import logging
from typing import Dict, List, Tuple, Optional, Set, Any
from collections import defaultdict, Counter
from datetime import datetime
import pickle
import os
from pathlib import Path

from config.categories import (
    CATEGORIES, get_all_categories, get_subcategories, 
    is_valid_category_combination, CREDIT_CARD_PAYMENT_IDENTIFIERS
)

logger = logging.getLogger(__name__)


class CategoryManagerError(Exception):
    """Custom exception for category management errors"""
    pass


class CategoryManager:
    """Main category management class"""
    
    # REPLACE the __init__ method in your CategoryManager class:

    def __init__(self, 
                 data_directory: str = "data",
                 ai_assistant=None):
        """
        Initialize category manager
        
        Args:
            data_directory: Directory to store learned mappings
            ai_assistant: Optional AI assistant instance for suggestions
        """
        self.data_directory = Path(data_directory)
        self.data_directory.mkdir(exist_ok=True)
        
        self.ai_assistant = ai_assistant
        
        # Files for persistent storage
        self.payee_mapping_file = self.data_directory / "payee_category_mappings.json"
        self.learning_data_file = self.data_directory / "category_learning_data.pkl"
        
        # In-memory storage
        self.payee_category_mappings = {}  # payee -> (category, subcategory)
        self.category_learning_data = {
            'user_decisions': [],  # History of user category decisions
            'ai_accuracy': {},     # Track AI suggestion accuracy
            'category_patterns': defaultdict(list),  # Pattern recognition data
            'last_updated': None
        }
        
        # Additional attributes for JSON-based categorization
        self.category_hierarchy = {}  # category -> [subcategories]
        self.category_keywords = {}   # category -> [keywords]
        
        # Load existing data (try JSON first, then fall back to old format)
        json_loaded = self._load_json_mappings()
        if not json_loaded:
            self._load_saved_data()  # Load old format if JSON not available
        
        logger.info(f"Category manager initialized with {len(self.payee_category_mappings)} learned mappings")
        logger.info(f"Available categories: {len(self.category_hierarchy)}")
        logger.info(f"Keyword categories: {len(self.category_keywords)}")


    
    def _load_saved_data(self):
        """Load saved mappings and learning data from disk"""
        try:
            # Load payee mappings
            if self.payee_mapping_file.exists():
                with open(self.payee_mapping_file, 'r') as f:
                    self.payee_category_mappings = json.load(f)
                logger.info(f"Loaded {len(self.payee_category_mappings)} payee mappings")
            
            # Load learning data
            if self.learning_data_file.exists():
                with open(self.learning_data_file, 'rb') as f:
                    self.category_learning_data = pickle.load(f)
                logger.info(f"Loaded learning data with {len(self.category_learning_data.get('user_decisions', []))} decisions")
                
        except Exception as e:
            logger.warning(f"Error loading saved category data: {str(e)}. Starting fresh.")
    
    def _save_data(self):
        """Save mappings and learning data to disk"""
        try:
            # Save payee mappings
            with open(self.payee_mapping_file, 'w') as f:
                json.dump(self.payee_category_mappings, f, indent=2)
            
            # Save learning data
            self.category_learning_data['last_updated'] = datetime.now().isoformat()
            with open(self.learning_data_file, 'wb') as f:
                pickle.dump(self.category_learning_data, f)
                
            logger.debug("Category data saved successfully")
            
        except Exception as e:
            logger.error(f"Error saving category data: {str(e)}")
    
# REPLACE the get_category_suggestion method in your CategoryManager class:

def get_category_suggestion(self, 
                          payee_name: str,
                          description: str = "",
                          amount: float = 0.0,
                          use_ai: bool = False) -> Dict[str, Any]:
    """
    Get category suggestion for a transaction (now uses enhanced JSON-based matching)
    
    Args:
        payee_name: Payee name
        description: Transaction description
        amount: Transaction amount
        use_ai: Whether to use AI for suggestions (deprecated - keeping for compatibility)
        
    Returns:
        Dictionary with category suggestion and metadata
    """
    # Use the enhanced suggestion method that leverages JSON mappings
    return self.get_enhanced_category_suggestion(payee_name, description, amount)    
    def _is_credit_card_payment(self, payee_name: str, description: str) -> bool:
        """Check if transaction is a credit card payment"""
        text_to_check = f"{payee_name} {description}".lower()
        
        for identifier in CREDIT_CARD_PAYMENT_IDENTIFIERS:
            if identifier.lower() in text_to_check:
                return True
        
        return False
    
    def _get_pattern_based_suggestion(self, 
                                    payee_name: str, 
                                    description: str, 
                                    amount: float) -> Dict[str, Any]:
        """Get suggestion based on learned patterns"""
        suggestion = {
            'category': None,
            'subcategory': None,
            'confidence': 0.0,
            'source': 'pattern_matching',
            'reasoning': '',
            'alternatives': []
        }
        
        # Look for similar payees in learning data
        similar_decisions = []
        
        for decision in self.category_learning_data.get('user_decisions', []):
            # Simple similarity check (could be enhanced with fuzzy matching)
            if (payee_name.lower() in decision.get('payee', '').lower() or 
                decision.get('payee', '').lower() in payee_name.lower()):
                similar_decisions.append(decision)
        
        if similar_decisions:
            # Find most common category among similar decisions
            category_counts = Counter()
            for decision in similar_decisions:
                category_key = f"{decision['category']}|{decision.get('subcategory', '')}"
                category_counts[category_key] += 1
            
            if category_counts:
                most_common = category_counts.most_common(1)[0]
                category_combo, count = most_common
                
                if '|' in category_combo:
                    category, subcategory = category_combo.split('|', 1)
                else:
                    category, subcategory = category_combo, ""
                
                confidence = min(0.8, count / len(similar_decisions))  # Cap at 0.8 for patterns
                
                suggestion.update({
                    'category': category,
                    'subcategory': subcategory,
                    'confidence': confidence,
                    'reasoning': f'Based on {count} similar transactions in learning data',
                    'alternatives': [combo for combo, _ in category_counts.most_common(3)[1:]]
                })
        
        return suggestion
    
    def _get_keyword_based_suggestion(self, payee_name: str, description: str) -> Dict[str, Any]:
        """Get suggestion based on keyword matching"""
        suggestion = {
            'category': None,
            'subcategory': None,
            'confidence': 0.0,
            'source': 'keyword_matching',
            'reasoning': '',
            'alternatives': []
        }
        
        text_to_check = f"{payee_name} {description}".lower()
        
        # Check each category's keywords
        category_scores = {}
        
        for category, category_info in CATEGORIES.items():
            keywords = category_info.get('keywords', [])
            
            matches = 0
            matched_keywords = []
            
            for keyword in keywords:
                if keyword.lower() in text_to_check:
                    matches += 1
                    matched_keywords.append(keyword)
            
            if matches > 0:
                # Score based on number of matches and keyword specificity
                score = matches / len(keywords) if keywords else 0
                category_scores[category] = {
                    'score': score,
                    'matched_keywords': matched_keywords
                }
        
        if category_scores:
            # Get the highest scoring category
            best_category = max(category_scores.keys(), key=lambda x: category_scores[x]['score'])
            best_score = category_scores[best_category]['score']
            matched_keywords = category_scores[best_category]['matched_keywords']
            
            # Get the most appropriate subcategory (first one by default)
            subcategories = get_subcategories(best_category)
            best_subcategory = subcategories[0] if subcategories else ""
            
            # Confidence based on keyword match strength
            confidence = min(0.6, best_score)  # Cap at 0.6 for keyword matching
            
            suggestion.update({
                'category': best_category,
                'subcategory': best_subcategory,
                'confidence': confidence,
                'reasoning': f'Matched keywords: {", ".join(matched_keywords)}',
                'alternatives': list(category_scores.keys())[:3]
            })
        
        return suggestion
    
    def learn_from_user_decision(self,
                               payee_name: str,
                               description: str,
                               amount: float,
                               user_category: str,
                               user_subcategory: str,
                               ai_suggestion: Optional[Dict[str, Any]] = None):
        """
        Learn from a user's category decision
        
        Args:
            payee_name: Payee name
            description: Transaction description
            amount: Transaction amount
            user_category: Category chosen by user
            user_subcategory: Subcategory chosen by user
            ai_suggestion: Previous AI suggestion (for accuracy tracking)
        """
        try:
            # Validate the category combination
            if not is_valid_category_combination(user_category, user_subcategory):
                raise CategoryManagerError(f"Invalid category combination: {user_category}|{user_subcategory}")
            
            # Update payee mapping
            self.payee_category_mappings[payee_name] = (user_category, user_subcategory)
            
            # Record the decision in learning data
            decision_record = {
                'payee': payee_name,
                'description': description,
                'amount': amount,
                'category': user_category,
                'subcategory': user_subcategory,
                'timestamp': datetime.now().isoformat(),
                'decision_id': len(self.category_learning_data.get('user_decisions', []))
            }
            
            # Track AI accuracy if we had an AI suggestion
            if ai_suggestion:
                ai_was_correct = (
                    ai_suggestion.get('category') == user_category and
                    ai_suggestion.get('subcategory') == user_subcategory
                )
                decision_record['ai_suggestion'] = ai_suggestion
                decision_record['ai_was_correct'] = ai_was_correct
                
                # Update AI accuracy statistics
                if 'ai_accuracy' not in self.category_learning_data:
                    self.category_learning_data['ai_accuracy'] = {'correct': 0, 'total': 0}
                
                self.category_learning_data['ai_accuracy']['total'] += 1
                if ai_was_correct:
                    self.category_learning_data['ai_accuracy']['correct'] += 1
            
            # Add to learning data
            if 'user_decisions' not in self.category_learning_data:
                self.category_learning_data['user_decisions'] = []
            
            self.category_learning_data['user_decisions'].append(decision_record)
            
            # Update category patterns
            pattern_key = f"{user_category}|{user_subcategory}"
            self.category_learning_data['category_patterns'][pattern_key].append({
                'payee': payee_name,
                'amount_range': self._get_amount_range(amount),
                'timestamp': datetime.now().isoformat()
            })
            
            # Save to disk
            self._save_data()
            
            logger.info(f"Learned: '{payee_name}' -> {user_category}|{user_subcategory}")
            
        except Exception as e:
            logger.error(f"Error learning from user decision: {str(e)}")
            raise CategoryManagerError(f"Failed to learn from user decision: {str(e)}")
    
    def _get_amount_range(self, amount: float) -> str:
        """Categorize amount into ranges for pattern recognition"""
        abs_amount = abs(amount)
        
        if abs_amount < 10:
            return "small"  # < $10
        elif abs_amount < 50:
            return "medium"  # $10-50
        elif abs_amount < 200:
            return "large"  # $50-200
        else:
            return "very_large"  # > $200
    
    def bulk_categorize_transactions(self, 
                                   transactions_df: pd.DataFrame,
                                   payee_column: str = 'payee_name',
                                   description_column: str = 'description',
                                   amount_column: str = 'amount') -> pd.DataFrame:
        """
        Apply category suggestions to a DataFrame of transactions
        
        Args:
            transactions_df: DataFrame with transactions
            payee_column: Name of payee column
            description_column: Name of description column
            amount_column: Name of amount column
            
        Returns:
            DataFrame with category and subcategory columns added
        """
        logger.info(f"Bulk categorizing {len(transactions_df)} transactions")
        
        categorized_df = transactions_df.copy()
        
        # Add category columns if they don't exist
        if 'category' not in categorized_df.columns:
            categorized_df['category'] = 'Uncategorized'
        if 'subcategory' not in categorized_df.columns:
            categorized_df['subcategory'] = 'Unknown'
        
        # Add metadata columns
        categorized_df['category_confidence'] = 0.0
        categorized_df['category_source'] = 'unknown'
        
        # Process each transaction
        for idx, row in categorized_df.iterrows():
            try:
                payee = row.get(payee_column, '')
                description = row.get(description_column, '')
                amount = row.get(amount_column, 0.0)
                
                suggestion = self.get_category_suggestion(payee, description, amount)
                
                categorized_df.at[idx, 'category'] = suggestion['category']
                categorized_df.at[idx, 'subcategory'] = suggestion['subcategory']
                categorized_df.at[idx, 'category_confidence'] = suggestion['confidence']
                categorized_df.at[idx, 'category_source'] = suggestion['source']
                
            except Exception as e:
                logger.warning(f"Error categorizing row {idx}: {str(e)}")
                # Keep default values for this row
        
        # Log statistics
        source_counts = categorized_df['category_source'].value_counts()
        avg_confidence = categorized_df['category_confidence'].mean()
        
        logger.info(f"Categorization complete - Avg confidence: {avg_confidence:.2f}")
        logger.info(f"Sources: {dict(source_counts)}")
        
        return categorized_df
    
    def get_categorization_stats(self) -> Dict[str, Any]:
        """Get statistics about categorization performance"""
        stats = {
            'total_learned_mappings': len(self.payee_category_mappings),
            'total_user_decisions': len(self.category_learning_data.get('user_decisions', [])),
            'ai_accuracy': None,
            'most_common_categories': {},
            'learning_data_age': None
        }
        
        # AI accuracy stats
        ai_accuracy = self.category_learning_data.get('ai_accuracy', {})
        if ai_accuracy.get('total', 0) > 0:
            accuracy_rate = ai_accuracy['correct'] / ai_accuracy['total']
            stats['ai_accuracy'] = {
                'rate': accuracy_rate,
                'correct': ai_accuracy['correct'],
                'total': ai_accuracy['total']
            }
        
        # Most common categories from mappings
        category_counts = Counter()
        for category, subcategory in self.payee_category_mappings.values():
            category_counts[f"{category}|{subcategory}"] += 1
        
        stats['most_common_categories'] = dict(category_counts.most_common(10))
        
        # Learning data age
        last_updated = self.category_learning_data.get('last_updated')
        if last_updated:
            stats['learning_data_age'] = last_updated
        
        return stats
    
    def export_category_mappings(self, output_file: str):
        """Export learned category mappings to a file"""
        try:
            export_data = {
                'payee_mappings': self.payee_category_mappings,
                'export_timestamp': datetime.now().isoformat(),
                'total_mappings': len(self.payee_category_mappings)
            }
            
            with open(output_file, 'w') as f:
                json.dump(export_data, f, indent=2)
            
            logger.info(f"Exported {len(self.payee_category_mappings)} mappings to {output_file}")
            
        except Exception as e:
            logger.error(f"Error exporting category mappings: {str(e)}")
            raise CategoryManagerError(f"Failed to export mappings: {str(e)}")
    
    def import_category_mappings(self, input_file: str, merge: bool = True):
        """Import category mappings from a file"""
        try:
            with open(input_file, 'r') as f:
                import_data = json.load(f)
            
            imported_mappings = import_data.get('payee_mappings', {})
            
            if merge:
                # Merge with existing mappings
                original_count = len(self.payee_category_mappings)
                self.payee_category_mappings.update(imported_mappings)
                new_count = len(self.payee_category_mappings)
                added_count = new_count - original_count
                
                logger.info(f"Merged {len(imported_mappings)} mappings, {added_count} new mappings added")
            else:
                # Replace existing mappings
                self.payee_category_mappings = imported_mappings
                logger.info(f"Replaced mappings with {len(imported_mappings)} imported mappings")
            
            # Save the updated mappings
            self._save_data()
            
        except Exception as e:
            logger.error(f"Error importing category mappings: {str(e)}")
            raise CategoryManagerError(f"Failed to import mappings: {str(e)}")


# Convenience functions
def create_category_manager(data_directory: str = "data", ai_assistant=None) -> CategoryManager:
    """Factory function to create a category manager"""
    return CategoryManager(data_directory=data_directory, ai_assistant=ai_assistant)