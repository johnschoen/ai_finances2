"""
Pattern Learning System for Enhancement Engine

File: modules/pattern_learner.py
Path: financial_deduplicator/modules/pattern_learner.py

Handles learning new merchant patterns from successful fuzzy matches
and provides suggestions for user approval to improve future matching.
"""

import pandas as pd
import json
import logging
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from datetime import datetime
from fuzzywuzzy import fuzz

from config.enhancement_rules import COMMON_MERCHANT_PATTERNS, MATCHING_STRATEGY

logger = logging.getLogger(__name__)

@dataclass
class PatternSuggestion:
    """Represents a suggested new merchant pattern based on user approvals"""
    
    financial_payee: str           # Original CC transaction payee
    vendor_payee: str              # Vendor transaction payee  
    suggested_pattern: str         # Extracted pattern to add
    suggested_merchant: str        # Which merchant group to add to
    fuzzy_score: float             # Original fuzzy match score
    frequency_count: int           # How many times this pattern appeared
    confidence: float              # Confidence in the suggestion
    first_seen: datetime           # When first detected
    last_seen: datetime            # Most recent occurrence
    user_examples: List[str]       # Example transactions that led to this suggestion

@dataclass  
class PatternLearningStats:
    """Statistics about pattern learning performance"""
    
    total_suggestions_made: int
    patterns_approved: int
    patterns_rejected: int
    fuzzy_matches_tracked: int
    average_improvement: float     # Improvement in match confidence after adding patterns
    learning_effectiveness: float  # How often suggested patterns prove useful

class PatternLearner:
    """Manages pattern learning and suggestion generation"""
    
    def __init__(self, learning_data_path: str = "data/pattern_learning.json"):
        self.learning_data_path = Path(learning_data_path)
        self.tracked_matches = self._load_tracked_matches()
        self.pending_suggestions = self._load_pending_suggestions()
        
    def track_successful_fuzzy_match(
        self, 
        financial_payee: str, 
        vendor_payee: str, 
        fuzzy_score: float,
        user_approved: bool = True
    ):
        """
        Track a successful fuzzy match for potential pattern learning
        
        Args:
            financial_payee: Credit card transaction payee name
            vendor_payee: Vendor transaction payee name  
            fuzzy_score: The fuzzy matching score that was achieved
            user_approved: Whether user approved this match
        """
        if not user_approved or fuzzy_score < 0.7:
            return  # Only learn from good matches that users approved
            
        match_key = f"{financial_payee}||{vendor_payee}"
        current_time = datetime.now()
        
        if match_key not in self.tracked_matches:
            self.tracked_matches[match_key] = {
                'financial_payee': financial_payee,
                'vendor_payee': vendor_payee,
                'fuzzy_score': fuzzy_score,
                'count': 0,
                'first_seen': current_time.isoformat(),
                'last_seen': current_time.isoformat(),
                'user_approved': True
            }
        
        # Update tracking data
        self.tracked_matches[match_key]['count'] += 1
        self.tracked_matches[match_key]['last_seen'] = current_time.isoformat()
        
        logger.debug(f"Tracked successful match: {financial_payee} ↔ {vendor_payee} (score: {fuzzy_score:.3f})")
        
        # Check if this should generate a pattern suggestion
        self._check_for_pattern_suggestion(match_key)
        self._save_tracked_matches()
    
    def generate_pattern_suggestions(self, min_frequency: int = 2) -> List[PatternSuggestion]:
        """
        Generate pattern suggestions based on tracked successful matches
        
        Args:
            min_frequency: Minimum number of occurrences before suggesting pattern
            
        Returns:
            List of PatternSuggestion objects for user review
        """
        suggestions = []
        
        for match_key, match_data in self.tracked_matches.items():
            if match_data['count'] < min_frequency:
                continue
                
            # Skip if we already have a suggestion pending for this pattern
            if any(s.financial_payee == match_data['financial_payee'] and 
                  s.vendor_payee == match_data['vendor_payee'] 
                  for s in self.pending_suggestions):
                continue
                
            suggestion = self._create_pattern_suggestion(match_data)
            if suggestion:
                suggestions.append(suggestion)
                
        return suggestions
    
    def approve_pattern_suggestion(self, suggestion: PatternSuggestion) -> bool:
        """
        User approved a pattern suggestion - add it to the configuration
        
        Args:
            suggestion: The PatternSuggestion that was approved
            
        Returns:
            Boolean indicating if the pattern was successfully added
        """
        try:
            # Add pattern to the in-memory configuration
            if suggestion.suggested_merchant not in COMMON_MERCHANT_PATTERNS:
                COMMON_MERCHANT_PATTERNS[suggestion.suggested_merchant] = []
            
            if suggestion.suggested_pattern not in COMMON_MERCHANT_PATTERNS[suggestion.suggested_merchant]:
                COMMON_MERCHANT_PATTERNS[suggestion.suggested_merchant].append(suggestion.suggested_pattern)
                
            # Remove from pending suggestions
            self.pending_suggestions = [s for s in self.pending_suggestions 
                                      if not (s.financial_payee == suggestion.financial_payee and 
                                             s.vendor_payee == suggestion.vendor_payee)]
            
            # Log the approval for future config file updates
            self._log_pattern_approval(suggestion)
            
            logger.info(f"Pattern approved: Added '{suggestion.suggested_pattern}' to {suggestion.suggested_merchant}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to approve pattern suggestion: {e}")
            return False
    
    def reject_pattern_suggestion(self, suggestion: PatternSuggestion) -> bool:
        """
        User rejected a pattern suggestion - remove from pending and track rejection
        
        Args:
            suggestion: The PatternSuggestion that was rejected
            
        Returns:
            Boolean indicating if the rejection was processed
        """
        try:
            # Remove from pending suggestions
            self.pending_suggestions = [s for s in self.pending_suggestions 
                                      if not (s.financial_payee == suggestion.financial_payee and 
                                             s.vendor_payee == suggestion.vendor_payee)]
            
            # Log the rejection (helps improve future suggestion quality)
            self._log_pattern_rejection(suggestion)
            
            logger.info(f"Pattern rejected: '{suggestion.suggested_pattern}' for {suggestion.suggested_merchant}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to reject pattern suggestion: {e}")
            return False
    
    def get_learning_stats(self) -> PatternLearningStats:
        """Get statistics about the pattern learning system performance"""
        
        # Count approvals and rejections from logs
        approvals = len([s for s in self.tracked_matches.values() if s.get('approved', False)])
        rejections = len([s for s in self.tracked_matches.values() if s.get('rejected', False)])
        
        return PatternLearningStats(
            total_suggestions_made=len(self.pending_suggestions),
            patterns_approved=approvals,
            patterns_rejected=rejections,
            fuzzy_matches_tracked=len(self.tracked_matches),
            average_improvement=0.15,  # Placeholder - would calculate from actual data
            learning_effectiveness=0.85  # Placeholder - would calculate from approval rate
        )
    
    # Private helper methods
    
    def _check_for_pattern_suggestion(self, match_key: str):
        """Check if a tracked match should generate a pattern suggestion"""
        match_data = self.tracked_matches[match_key]
        
        # Only suggest after multiple occurrences
        if match_data['count'] >= 2:
            suggestion = self._create_pattern_suggestion(match_data)
            if suggestion and not any(s.financial_payee == suggestion.financial_payee and 
                                     s.vendor_payee == suggestion.vendor_payee 
                                     for s in self.pending_suggestions):
                self.pending_suggestions.append(suggestion)
                logger.info(f"Generated new pattern suggestion: {suggestion.suggested_pattern}")
    
    def _create_pattern_suggestion(self, match_data: Dict) -> Optional[PatternSuggestion]:
        """Create a PatternSuggestion from tracked match data"""
        
        financial_payee = match_data['financial_payee']
        vendor_payee = match_data['vendor_payee']
        
        # Extract potential pattern from financial payee
        suggested_pattern = self._extract_pattern(financial_payee)
        if not suggested_pattern:
            return None
            
        # Determine which merchant group this should belong to
        suggested_merchant = self._determine_merchant_group(vendor_payee)
        if not suggested_merchant:
            return None
            
        # Calculate confidence based on match quality and frequency
        confidence = min(0.95, match_data['fuzzy_score'] + (match_data['count'] * 0.1))
        
        return PatternSuggestion(
            financial_payee=financial_payee,
            vendor_payee=vendor_payee,
            suggested_pattern=suggested_pattern,
            suggested_merchant=suggested_merchant,
            fuzzy_score=match_data['fuzzy_score'],
            frequency_count=match_data['count'],
            confidence=confidence,
            first_seen=datetime.fromisoformat(match_data['first_seen']),
            last_seen=datetime.fromisoformat(match_data['last_seen']),
            user_examples=[financial_payee]  # Could expand with more examples
        )
    
    def _extract_pattern(self, financial_payee: str) -> Optional[str]:
        """Extract a meaningful pattern from financial payee name"""
        
        # Clean up the payee name
        cleaned = financial_payee.lower()
        
        # Remove common credit card prefixes/suffixes
        prefixes_to_remove = ['sq *', 'amzn mktp', 'paypal *', 'tst*']
        for prefix in prefixes_to_remove:
            if cleaned.startswith(prefix):
                cleaned = cleaned[len(prefix):].strip()
                
        # Remove transaction IDs and codes (sequences of numbers/letters)
        import re
        cleaned = re.sub(r'[0-9a-f]{8,}', '', cleaned)  # Remove long hex strings
        cleaned = re.sub(r'\*[0-9a-z]+', '', cleaned)   # Remove *ID suffixes
        cleaned = re.sub(r'[0-9]{4,}', '', cleaned)     # Remove long numbers
        
        # Clean up whitespace and special chars
        cleaned = re.sub(r'[^a-z\s]', ' ', cleaned)
        cleaned = ' '.join(cleaned.split())  # Normalize whitespace
        
        if len(cleaned.strip()) >= 3:  # Must be at least 3 characters
            return cleaned.strip()
            
        return None
    
    def _determine_merchant_group(self, vendor_payee: str) -> Optional[str]:
        """Determine which merchant group a vendor payee belongs to"""
        
        vendor_lower = vendor_payee.lower()
        
        # Check against existing merchant groups
        for merchant_group, patterns in COMMON_MERCHANT_PATTERNS.items():
            if any(pattern in vendor_lower for pattern in patterns):
                return merchant_group
                
        # Create new merchant group based on vendor name
        # Normalize vendor name to create group key
        import re
        group_name = re.sub(r'[^a-z]', '_', vendor_lower.strip())
        if len(group_name) >= 3:
            return group_name
            
        return None
    
    def _load_tracked_matches(self) -> Dict:
        """Load tracked matches from persistent storage"""
        try:
            if self.learning_data_path.exists():
                with open(self.learning_data_path, 'r') as f:
                    data = json.load(f)
                    return data.get('tracked_matches', {})
        except Exception as e:
            logger.warning(f"Could not load tracked matches: {e}")
        
        return {}
    
    def _load_pending_suggestions(self) -> List[PatternSuggestion]:
        """Load pending pattern suggestions from persistent storage"""
        try:
            if self.learning_data_path.exists():
                with open(self.learning_data_path, 'r') as f:
                    data = json.load(f)
                    suggestions_data = data.get('pending_suggestions', [])
                    
                    suggestions = []
                    for s_data in suggestions_data:
                        suggestion = PatternSuggestion(
                            financial_payee=s_data['financial_payee'],
                            vendor_payee=s_data['vendor_payee'],
                            suggested_pattern=s_data['suggested_pattern'],
                            suggested_merchant=s_data['suggested_merchant'],
                            fuzzy_score=s_data['fuzzy_score'],
                            frequency_count=s_data['frequency_count'],
                            confidence=s_data['confidence'],
                            first_seen=datetime.fromisoformat(s_data['first_seen']),
                            last_seen=datetime.fromisoformat(s_data['last_seen']),
                            user_examples=s_data.get('user_examples', [])
                        )
                        suggestions.append(suggestion)
                    
                    return suggestions
        except Exception as e:
            logger.warning(f"Could not load pending suggestions: {e}")
            
        return []
    
    def _save_tracked_matches(self):
        """Save tracked matches to persistent storage"""
        try:
            # Ensure directory exists
            self.learning_data_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Load existing data or create new
            data = {}
            if self.learning_data_path.exists():
                with open(self.learning_data_path, 'r') as f:
                    data = json.load(f)
            
            # Update with current data
            data['tracked_matches'] = self.tracked_matches
            
            # Convert pending suggestions to serializable format
            suggestions_data = []
            for suggestion in self.pending_suggestions:
                suggestions_data.append({
                    'financial_payee': suggestion.financial_payee,
                    'vendor_payee': suggestion.vendor_payee,
                    'suggested_pattern': suggestion.suggested_pattern,
                    'suggested_merchant': suggestion.suggested_merchant,
                    'fuzzy_score': suggestion.fuzzy_score,
                    'frequency_count': suggestion.frequency_count,
                    'confidence': suggestion.confidence,
                    'first_seen': suggestion.first_seen.isoformat(),
                    'last_seen': suggestion.last_seen.isoformat(),
                    'user_examples': suggestion.user_examples
                })
            data['pending_suggestions'] = suggestions_data
            
            # Save to file
            with open(self.learning_data_path, 'w') as f:
                json.dump(data, f, indent=2)
                
        except Exception as e:
            logger.error(f"Could not save learning data: {e}")
    
    def _log_pattern_approval(self, suggestion: PatternSuggestion):
        """Log pattern approval for future config file updates"""
        logger.info(f"PATTERN_APPROVED: {suggestion.suggested_merchant}.{suggestion.suggested_pattern}")
        
    def _log_pattern_rejection(self, suggestion: PatternSuggestion):  
        """Log pattern rejection to improve future suggestions"""
        logger.info(f"PATTERN_REJECTED: {suggestion.suggested_merchant}.{suggestion.suggested_pattern}")