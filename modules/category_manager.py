"""
Category management module for intelligent transaction categorization

File: modules/category_manager.py
Path: financial_deduplicator/modules/category_manager.py

REFACTORED: This module now uses JSON-based category mappings with enhanced
fuzzy matching, keyword detection, and human learning system.
"""

import pandas as pd
import numpy as np
import json
import logging
from typing import Dict, List, Tuple, Optional, Set, Any
from collections import defaultdict, Counter
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)


class CategoryManagerError(Exception):
    """Custom exception for category management errors"""
    pass


class CategoryManager:
    """Enhanced category management class using JSON-based mappings"""
    
    def __init__(self, 
                 data_directory: str = "data",
                 ai_assistant=None):
        """
        Initialize category manager with JSON-based mappings
        
        Args:
            data_directory: Directory to store category mappings
            ai_assistant: Optional AI assistant (not used in current implementation)
        """
        self.data_directory = Path(data_directory)
        self.data_directory.mkdir(exist_ok=True)
        
        # JSON-based storage
        self.json_mappings_file = self.data_directory / "category_mappings.json"
        
        # In-memory storage
        self.payee_category_mappings = {}  # payee -> (category, subcategory)
        self.category_hierarchy = {}       # category -> [subcategories]
        self.category_keywords = {}        # category -> [keywords]
        self.user_decisions = []           # History of user decisions
        
        # Load existing mappings
        self._load_json_mappings()
        
        logger.info(f"Category manager initialized")
        logger.info(f"  - Payee mappings: {len(self.payee_category_mappings)}")
        logger.info(f"  - Categories: {len(self.category_hierarchy)}")
        logger.info(f"  - Keyword categories: {len(self.category_keywords)}")
    
    def _load_json_mappings(self):
        """Load category mappings from JSON file"""
        if not self.json_mappings_file.exists():
            logger.info("No JSON mappings file found - starting with empty mappings")
            return
        
        try:
            with open(self.json_mappings_file, 'r', encoding='utf-8') as f:
                json_data = json.load(f)
            
            # Load payee mappings
            json_payee_mappings = json_data.get('payee_mappings', {})
            for payee, mapping_data in json_payee_mappings.items():
                category = mapping_data.get('category', 'Uncategorized')
                subcategory = mapping_data.get('subcategory', 'General')
                self.payee_category_mappings[payee] = (category, subcategory)
            
            # Load category structure
            self.category_hierarchy = json_data.get('category_hierarchy', {})
            self.category_keywords = json_data.get('category_keywords', {})
            self.user_decisions = json_data.get('user_decisions', [])
            
            logger.info(f"Loaded {len(json_payee_mappings)} payee mappings from JSON")
            
        except Exception as e:
            logger.error(f"Error loading JSON mappings: {e}")
    
    def _save_json_mappings(self):
        """Save current mappings to JSON file"""
        try:
            # Prepare JSON structure
            json_data = {
                "version": "1.0",
                "last_updated": datetime.now().isoformat(),
                "category_hierarchy": self.category_hierarchy,
                "payee_mappings": {},
                "category_keywords": self.category_keywords,
                "user_decisions": self.user_decisions[-100:],  # Keep only last 100 decisions
                "stats": {
                    "total_categories": len(self.category_hierarchy),
                    "total_payee_mappings": len(self.payee_category_mappings),
                    "total_user_decisions": len(self.user_decisions)
                }
            }
            
            # Convert payee mappings to JSON format
            for payee, (category, subcategory) in self.payee_category_mappings.items():
                json_data['payee_mappings'][payee] = {
                    "category": category,
                    "subcategory": subcategory,
                    "confidence": 1.0,
                    "source": "user_learning",
                    "last_updated": datetime.now().isoformat()
                }
            
            # Save to file
            with open(self.json_mappings_file, 'w', encoding='utf-8') as f:
                json.dump(json_data, f, indent=2, ensure_ascii=False)
            
            logger.debug(f"Saved category mappings to {self.json_mappings_file}")
            
        except Exception as e:
            logger.error(f"Error saving JSON mappings: {e}")
    
    def get_category_suggestion(self, 
                              payee_name: str,
                              description: str = "",
                              amount: float = 0.0) -> Dict[str, Any]:
        """
        Get category suggestion for a transaction using enhanced matching
        
        Args:
            payee_name: Payee name
            description: Transaction description
            amount: Transaction amount
            
        Returns:
            Dictionary with category suggestion and metadata
        """
        suggestion = {
            'category': 'Uncategorized',
            'subcategory': 'General',
            'confidence': 0.0,
            'source': 'unknown',
            'reasoning': '',
            'alternatives': []
        }
        
        if not payee_name or payee_name.strip() == '':
            return suggestion
        
        payee_clean = payee_name.strip()
        
        # Step 1: Exact payee match
        exact_match = self._get_exact_payee_match(payee_clean)
        if exact_match:
            return exact_match
        
        # Step 2: Fuzzy payee match
        fuzzy_match = self._get_fuzzy_payee_match(payee_clean)
        if fuzzy_match and fuzzy_match['confidence'] > 0.8:
            return fuzzy_match
        
        # Step 3: Credit card payment detection
        cc_match = self._get_credit_card_match(payee_clean, description)
        if cc_match:
            return cc_match
        
        # Step 4: Keyword-based matching
        keyword_match = self._get_keyword_match(payee_clean, description)
        if keyword_match and keyword_match['confidence'] > 0.4:
            return keyword_match
        
        # Step 5: Amount-based heuristics
        amount_match = self._get_amount_based_match(amount)
        if amount_match and amount_match['confidence'] > 0.2:
            return amount_match
        
        # Default: Uncategorized
        suggestion.update({
            'reasoning': 'No matching patterns found - requires manual categorization'
        })
        
        return suggestion
    
    def _get_exact_payee_match(self, payee_name: str) -> Optional[Dict[str, Any]]:
        """Check for exact payee match"""
        if payee_name in self.payee_category_mappings:
            category, subcategory = self.payee_category_mappings[payee_name]
            return {
                'category': category,
                'subcategory': subcategory,
                'confidence': 0.95,
                'source': 'exact_payee_match',
                'reasoning': f'Exact match found for payee: {payee_name}',
                'alternatives': []
            }
        return None
    
    def _get_fuzzy_payee_match(self, payee_name: str) -> Optional[Dict[str, Any]]:
        """Find fuzzy payee match using similarity algorithms"""
        try:
            from fuzzywuzzy import fuzz
        except ImportError:
            logger.warning("fuzzywuzzy not available for fuzzy matching")
            return None
        
        best_match = None
        best_score = 0
        best_payee = None
        
        payee_normalized = payee_name.upper().strip()
        
        for known_payee in self.payee_category_mappings.keys():
            known_normalized = known_payee.upper().strip()
            
            # Calculate multiple similarity scores
            scores = [
                fuzz.ratio(payee_normalized, known_normalized),
                fuzz.partial_ratio(payee_normalized, known_normalized),
                fuzz.token_sort_ratio(payee_normalized, known_normalized),
                fuzz.token_set_ratio(payee_normalized, known_normalized)
            ]
            
            max_score = max(scores)
            
            if max_score > best_score:
                best_score = max_score
                best_payee = known_payee
                best_match = self.payee_category_mappings[known_payee]
        
        if best_score >= 75:  # Minimum threshold
            category, subcategory = best_match
            confidence = min(0.9, best_score / 100.0)  # Cap at 90%
            
            return {
                'category': category,
                'subcategory': subcategory,
                'confidence': confidence,
                'source': 'fuzzy_payee_match',
                'reasoning': f'Similar to "{best_payee}" (similarity: {best_score}%)',
                'alternatives': []
            }
        
        return None
    
    def _get_credit_card_match(self, payee_name: str, description: str) -> Optional[Dict[str, Any]]:
        """Detect credit card payments"""
        text_combined = f"{payee_name} {description}".lower()
        
        cc_indicators = [
            'credit card payment', 'autopay', 'online payment', 
            'payment thank you', 'electronic payment', 'bill payment',
            'automatic payment', 'ach payment'
        ]
        
        for indicator in cc_indicators:
            if indicator in text_combined:
                return {
                    'category': 'Financial',
                    'subcategory': 'Credit Card Payment',
                    'confidence': 0.85,
                    'source': 'pattern_matching',
                    'reasoning': f'Detected credit card payment pattern: "{indicator}"',
                    'alternatives': []
                }
        
        return None
    
    def _get_keyword_match(self, payee_name: str, description: str) -> Optional[Dict[str, Any]]:
        """Find category based on keyword matching"""
        if not self.category_keywords:
            return None
        
        text_to_search = f"{payee_name} {description}".lower()
        
        best_category = None
        best_subcategory = "General"
        best_score = 0
        matched_keywords = []
        
        for category, keywords in self.category_keywords.items():
            category_matches = []
            for keyword in keywords:
                if keyword.lower() in text_to_search:
                    category_matches.append(keyword)
            
            if category_matches:
                # Score based on number and quality of matches
                score = len(category_matches) / len(keywords)
                confidence = min(0.7, score)  # Cap at 70%
                
                if confidence > best_score:
                    best_score = confidence
                    best_category = category
                    matched_keywords = category_matches
                    
                    # Get appropriate subcategory
                    if category in self.category_hierarchy:
                        subcats = self.category_hierarchy[category]
                        if subcats:
                            best_subcategory = subcats[0]
        
        if best_category and best_score > 0.2:
            return {
                'category': best_category,
                'subcategory': best_subcategory,
                'confidence': best_score,
                'source': 'keyword_matching',
                'reasoning': f'Keywords matched: {", ".join(matched_keywords)}',
                'alternatives': []
            }
        
        return None
    
    def _get_amount_based_match(self, amount: float) -> Optional[Dict[str, Any]]:
        """Suggest categories based on transaction amount"""
        abs_amount = abs(amount)
        
        # Small amounts - likely fees
        if abs_amount < 5.0:
            return {
                'category': 'Financial',
                'subcategory': 'Fees',
                'confidence': 0.3,
                'source': 'amount_heuristic',
                'reasoning': f'Small amount (${abs_amount:.2f}) suggests fee or service charge',
                'alternatives': []
            }
        
        # Coffee/fast food range
        elif 3.0 <= abs_amount <= 15.0:
            return {
                'category': 'Food & Dining',
                'subcategory': 'Fast Food',
                'confidence': 0.25,
                'source': 'amount_heuristic',
                'reasoning': f'Amount (${abs_amount:.2f}) common for coffee/fast food',
                'alternatives': ['Food & Dining|Coffee Shops']
            }
        
        return None
    
    def learn_from_user_decision(self,
                               payee_name: str,
                               description: str,
                               amount: float,
                               user_category: str,
                               user_subcategory: str):
        """
        Learn from user's category assignment
        
        Args:
            payee_name: Payee name
            description: Transaction description
            amount: Transaction amount
            user_category: User-assigned category
            user_subcategory: User-assigned subcategory
        """
        try:
            # Validate inputs
            if not payee_name or not user_category:
                raise CategoryManagerError("Payee name and category are required")
            
            payee_clean = payee_name.strip()
            category_clean = user_category.strip()
            subcategory_clean = user_subcategory.strip() if user_subcategory else "General"
            
            # Update payee mapping
            self.payee_category_mappings[payee_clean] = (category_clean, subcategory_clean)
            
            # Update category hierarchy
            if category_clean not in self.category_hierarchy:
                self.category_hierarchy[category_clean] = []
            
            if subcategory_clean not in self.category_hierarchy[category_clean]:
                self.category_hierarchy[category_clean].append(subcategory_clean)
            
            # Record user decision
            decision = {
                'payee': payee_clean,
                'category': category_clean,
                'subcategory': subcategory_clean,
                'amount': amount,
                'timestamp': datetime.now().isoformat()
            }
            
            self.user_decisions.append(decision)
            
            # Save to JSON
            self._save_json_mappings()
            
            logger.info(f"Learned mapping: '{payee_clean}' -> {category_clean}|{subcategory_clean}")
            
        except Exception as e:
            logger.error(f"Error learning from user decision: {e}")
            raise CategoryManagerError(f"Failed to learn from user decision: {e}")
    
    def bulk_categorize_transactions(self, 
                                   transactions_df: pd.DataFrame,
                                   payee_column: str = 'payee_name',
                                   description_column: str = 'description',
                                   amount_column: str = 'amount') -> pd.DataFrame:
        """
        Apply category suggestions to all transactions in DataFrame
        
        Args:
            transactions_df: DataFrame with transactions
            payee_column: Name of payee column
            description_column: Name of description column
            amount_column: Name of amount column
            
        Returns:
            DataFrame with category columns added/updated
        """
        logger.info(f"Bulk categorizing {len(transactions_df)} transactions")
        
        categorized_df = transactions_df.copy()
        
        # Ensure category columns exist
        if 'category' not in categorized_df.columns:
            categorized_df['category'] = 'Uncategorized'
        if 'subcategory' not in categorized_df.columns:
            categorized_df['subcategory'] = 'General'
        if 'category_confidence' not in categorized_df.columns:
            categorized_df['category_confidence'] = 0.0
        if 'category_source' not in categorized_df.columns:
            categorized_df['category_source'] = 'unknown'
        
        # Process each transaction
        for idx, row in categorized_df.iterrows():
            try:
                payee = str(row.get(payee_column, '')).strip()
                description = str(row.get(description_column, '')).strip()
                amount = float(row.get(amount_column, 0.0))
                
                # Skip if already categorized (not "Uncategorized")
                current_category = str(row.get('category', '')).strip()
                if current_category and current_category.lower() not in ['uncategorized', 'unknown', '']:
                    continue
                
                # Get suggestion
                suggestion = self.get_category_suggestion(payee, description, amount)
                
                # Apply suggestion
                categorized_df.at[idx, 'category'] = suggestion['category']
                categorized_df.at[idx, 'subcategory'] = suggestion['subcategory']
                categorized_df.at[idx, 'category_confidence'] = suggestion['confidence']
                categorized_df.at[idx, 'category_source'] = suggestion['source']
                
            except Exception as e:
                logger.warning(f"Error categorizing row {idx}: {e}")
                # Keep existing values or defaults
        
        # Log statistics
        source_counts = categorized_df['category_source'].value_counts()
        avg_confidence = categorized_df['category_confidence'].mean()
        categorized_count = len(categorized_df[categorized_df['category'] != 'Uncategorized'])
        
        logger.info(f"Categorization complete:")
        logger.info(f"  - Categorized: {categorized_count}/{len(categorized_df)} transactions")
        logger.info(f"  - Average confidence: {avg_confidence:.2f}")
        logger.info(f"  - Sources: {dict(source_counts)}")
        
        return categorized_df
    
    def get_available_categories(self) -> Dict[str, List[str]]:
        """Get all available categories and subcategories"""
        return self.category_hierarchy.copy()
    
    def add_category(self, category: str, subcategory: str = None):
        """Add a new category/subcategory to the hierarchy"""
        category_clean = category.strip()
        
        if category_clean not in self.category_hierarchy:
            self.category_hierarchy[category_clean] = []
        
        if subcategory:
            subcategory_clean = subcategory.strip()
            if subcategory_clean not in self.category_hierarchy[category_clean]:
                self.category_hierarchy[category_clean].append(subcategory_clean)
        
        self._save_json_mappings()
        logger.info(f"Added category: {category_clean}" + (f"/{subcategory}" if subcategory else ""))
    
    def get_categorization_stats(self) -> Dict[str, Any]:
        """Get statistics about categorization performance"""
        stats = {
            'total_payee_mappings': len(self.payee_category_mappings),
            'total_categories': len(self.category_hierarchy),
            'total_user_decisions': len(self.user_decisions),
            'most_common_categories': {},
            'recent_decisions': self.user_decisions[-10:] if self.user_decisions else []
        }
        
        # Most common categories
        if self.payee_category_mappings:
            category_counts = Counter()
            for category, subcategory in self.payee_category_mappings.values():
                category_counts[f"{category}|{subcategory}"] += 1
            stats['most_common_categories'] = dict(category_counts.most_common(10))
        
        return stats


# Convenience function
def create_category_manager(data_directory: str = "data") -> CategoryManager:
    """Factory function to create a category manager"""
    return CategoryManager(data_directory=data_directory)