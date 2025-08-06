"""
Enhancement Engine for Transaction Enhancement System

File: modules/enhancement_engine.py
Path: financial_deduplicator/modules/enhancement_engine.py

Core date+amount matching logic that identifies potential matches between 
credit card transactions and vendor data using configurable tolerances.
Implements the primary matching algorithm for Phase 2 enhancement functionality.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Union
from dataclasses import dataclass
from fuzzywuzzy import fuzz
import logging
import time

from config.enhancement_rules import ENHANCEMENT_RULES, MATCHING_STRATEGY, COMMON_MERCHANT_PATTERNS

logger = logging.getLogger(__name__)

@dataclass
class EnhancementMatch:
    """Represents a potential match between financial and vendor transaction"""
    
    financial_transaction_id: str
    vendor_transaction_id: str
    confidence_score: float
    match_details: Dict[str, Union[str, float, bool]]
    enhancement_data: Dict[str, any]
    conflict_indicators: List[str]
    
    # Matching criteria scores
    date_score: float          # 0.0-1.0 based on date proximity
    amount_score: float        # 0.0-1.0 based on amount similarity  
    payee_score: float         # 0.0-1.0 based on payee name similarity
    completeness_score: float  # 0.0-1.0 based on data quality

@dataclass  
class EnhancementResult:
    """Results from enhancement matching process"""
    
    total_financial_transactions: int
    total_vendor_transactions: int
    potential_matches_found: int
    
    # Match categories
    high_confidence_matches: List[EnhancementMatch]    # ≥90% confidence
    medium_confidence_matches: List[EnhancementMatch]  # 50-89% confidence  
    low_confidence_matches: List[EnhancementMatch]     # <50% confidence
    conflicts: List[List[EnhancementMatch]]            # Multiple matches per transaction
    
    # Processing metadata
    processing_time: float
    config_used: Dict[str, any]
    quality_metrics: Dict[str, float]

def find_enhancement_matches(
    financial_df: pd.DataFrame,
    vendor_df: pd.DataFrame, 
    config: Optional[Dict] = None
) -> EnhancementResult:
    """
    Primary matching function - identifies potential enhancement matches
    
    Args:
        financial_df: DataFrame with credit card/bank transactions
                     Must have columns: transaction_date, amount, payee_name
        vendor_df: DataFrame with vendor transaction details  
                  Must have columns: date, amount, vendor/payee info
        config: Optional override of ENHANCEMENT_RULES configuration
        
    Returns:
        EnhancementResult object with categorized matches and metadata
        
    Raises:
        ValueError: If required columns missing from input DataFrames
        TypeError: If date/amount columns cannot be parsed
    """
    start_time = time.time()
    
    # Use default config if none provided
    if config is None:
        config = ENHANCEMENT_RULES.copy()
    
    logger.info(f"Starting enhancement matching: {len(financial_df)} financial, {len(vendor_df)} vendor transactions")
    
    # Validate input DataFrames
    _validate_input_dataframes(financial_df, vendor_df)
    
    # Normalize data for matching
    financial_norm = _normalize_for_matching(financial_df, 'financial')
    vendor_norm = _normalize_for_matching(vendor_df, 'vendor')
    
    # Find candidate matches using date+amount filtering
    candidate_matches = _find_candidate_matches(financial_norm, vendor_norm, config)
    
    logger.info(f"Found {len(candidate_matches)} candidate matches")
    
    # Calculate confidence scores for each candidate
    scored_matches = []
    for candidate in candidate_matches:
        confidence, scores = calculate_match_confidence(
            candidate['financial_txn'], 
            candidate['vendor_txn'], 
            config
        )
        
        # Create enhancement match object
        match = EnhancementMatch(
            financial_transaction_id=candidate['financial_id'],
            vendor_transaction_id=candidate['vendor_id'],
            confidence_score=confidence,
            match_details=candidate['match_details'],
            enhancement_data=_extract_enhancement_data(candidate['vendor_txn']),
            conflict_indicators=[],
            date_score=scores['date_score'],
            amount_score=scores['amount_score'],
            payee_score=scores['payee_score'],
            completeness_score=scores['completeness_score']
        )
        scored_matches.append(match)
    
    # Detect conflicts (multiple matches per financial transaction)
    non_conflicting, conflicts = detect_enhancement_conflicts(scored_matches, config)
    
    # Categorize matches by confidence levels
    categorized = apply_enhancement_filters(non_conflicting, config)
    
    # Calculate quality metrics
    quality_metrics = _calculate_quality_metrics(
        len(financial_df), len(vendor_df), scored_matches
    )
    
    processing_time = time.time() - start_time
    
    result = EnhancementResult(
        total_financial_transactions=len(financial_df),
        total_vendor_transactions=len(vendor_df),
        potential_matches_found=len(scored_matches),
        high_confidence_matches=categorized['auto_merge'],
        medium_confidence_matches=categorized['human_review'],
        low_confidence_matches=categorized['low_confidence'],
        conflicts=conflicts,
        processing_time=processing_time,
        config_used=config,
        quality_metrics=quality_metrics
    )
    
    logger.info(f"Enhancement matching complete: {len(result.high_confidence_matches)} auto-merge, "
                f"{len(result.medium_confidence_matches)} human review, "
                f"{len(conflicts)} conflicts in {processing_time:.2f}s")
    
    return result

def calculate_match_confidence(
    financial_txn: pd.Series,
    vendor_txn: pd.Series,
    config: Optional[Dict] = None
) -> Tuple[float, Dict[str, float]]:
    """
    Calculate confidence score for a potential transaction match
    
    Returns:
        Tuple of (overall_confidence_score, individual_component_scores)
    """
    if config is None:
        config = ENHANCEMENT_RULES.copy()
    
    weights = MATCHING_STRATEGY['confidence_weights']
    
    # Calculate individual component scores
    date_score = _calculate_date_score(financial_txn, vendor_txn, config)
    amount_score = _calculate_amount_score(financial_txn, vendor_txn, config)
    payee_score = _calculate_payee_similarity_score(financial_txn, vendor_txn)
    completeness_score = _calculate_data_completeness_score(vendor_txn)
    
    # Calculate weighted overall confidence
    overall_confidence = (
        date_score * weights['exact_date_amount'] +
        payee_score * weights['payee_similarity'] +
        completeness_score * weights['data_completeness'] +
        0.8 * weights['file_reliability']  # Default file reliability
    )
    
    # Ensure confidence is between 0 and 1
    overall_confidence = max(0.0, min(1.0, overall_confidence))
    
    component_scores = {
        'date_score': date_score,
        'amount_score': amount_score,
        'payee_score': payee_score,
        'completeness_score': completeness_score
    }
    
    return overall_confidence, component_scores

def merge_transaction_metadata(
    primary_txn: pd.Series,
    enhancement_data: Dict[str, any],
    match_confidence: float
) -> pd.Series:
    """
    Safely merge financial transaction with vendor enhancement data
    
    Args:
        primary_txn: Original financial transaction (credit card/bank)
        enhancement_data: Vendor details to merge in
        match_confidence: Confidence score for this match
        
    Returns:
        Enhanced transaction with universal 14-column schema populated
    """
    # Create copy to avoid modifying original data
    enhanced_txn = primary_txn.copy()
    
    # Update enhancement fields
    if 'details' in enhancement_data and enhancement_data['details']:
        enhanced_txn['details'] = enhancement_data['details']
    
    if 'category' in enhancement_data and enhancement_data['category']:
        enhanced_txn['category'] = enhancement_data['category']
        
    if 'subcategory' in enhancement_data and enhancement_data['subcategory']:
        enhanced_txn['subcategory'] = enhancement_data['subcategory']
    
    # Set enhancement tracking fields
    enhanced_txn['enhancement_status'] = 'enhanced'
    enhanced_txn['confidence_score'] = match_confidence
    
    # Update original_sources (JSON list of contributing files)
    if 'original_sources' in primary_txn:
        try:
            import json
            sources = json.loads(primary_txn['original_sources']) if primary_txn['original_sources'] else []
        except:
            sources = [primary_txn.get('source_file', 'unknown')]
    else:
        sources = [primary_txn.get('source_file', 'unknown')]
    
    if 'source_file' in enhancement_data:
        sources.append(enhancement_data['source_file'])
    
    enhanced_txn['original_sources'] = str(sources)  # Store as JSON string
    
    return enhanced_txn

def detect_enhancement_conflicts(
    matches: List[EnhancementMatch],
    config: Optional[Dict] = None
) -> Tuple[List[EnhancementMatch], List[List[EnhancementMatch]]]:
    """
    Identify conflicting matches requiring human review
    
    Returns:
        Tuple of (non_conflicting_matches, conflict_groups)
    """
    if not matches:
        return [], []
    
    # Group matches by financial transaction ID
    transaction_groups = {}
    for match in matches:
        txn_id = match.financial_transaction_id
        if txn_id not in transaction_groups:
            transaction_groups[txn_id] = []
        transaction_groups[txn_id].append(match)
    
    # Separate single matches from multiple matches
    non_conflicting = []
    conflicts = []
    
    for txn_id, group_matches in transaction_groups.items():
        if len(group_matches) == 1:
            non_conflicting.append(group_matches[0])
        else:
            # Sort by confidence score descending
            group_matches.sort(key=lambda x: x.confidence_score, reverse=True)
            
            # Check if top matches are too close (potential confusion)
            if len(group_matches) >= 2:
                confidence_diff = group_matches[0].confidence_score - group_matches[1].confidence_score
                if confidence_diff < 0.1:  # Very close scores
                    for match in group_matches:
                        match.conflict_indicators.append("close_confidence_scores")
            
            conflicts.append(group_matches)
    
    logger.info(f"Conflict detection: {len(non_conflicting)} clear matches, {len(conflicts)} conflicts")
    return non_conflicting, conflicts

def apply_enhancement_filters(
    matches: List[EnhancementMatch],
    config: Optional[Dict] = None
) -> Dict[str, List[EnhancementMatch]]:
    """
    Categorize matches by confidence thresholds for processing workflow
    
    Returns:
        Dictionary with categorized matches
    """
    if config is None:
        config = ENHANCEMENT_RULES.copy()
    
    auto_merge_threshold = config['auto_merge_confidence']
    human_review_threshold = config['human_review_confidence']
    
    categorized = {
        'auto_merge': [],
        'human_review': [],
        'low_confidence': [],
        'conflicts': []
    }
    
    for match in matches:
        if match.confidence_score >= auto_merge_threshold:
            categorized['auto_merge'].append(match)
        elif match.confidence_score >= human_review_threshold:
            categorized['human_review'].append(match)
        else:
            categorized['low_confidence'].append(match)
    
    return categorized

# Helper functions

def _validate_input_dataframes(financial_df: pd.DataFrame, vendor_df: pd.DataFrame):
    """Validate that input DataFrames have required columns"""
    
    # Check financial DataFrame
    required_financial_cols = ['transaction_date', 'amount', 'payee_name']
    missing_financial = [col for col in required_financial_cols if col not in financial_df.columns]
    if missing_financial:
        raise ValueError(f"Financial DataFrame missing required columns: {missing_financial}")
    
    # Check vendor DataFrame has some form of date, amount, and payee/vendor info
    vendor_cols = vendor_df.columns.tolist()
    has_date = any('date' in col.lower() for col in vendor_cols)
    has_amount = any('amount' in col.lower() or 'total' in col.lower() or 'cost' in col.lower() for col in vendor_cols)
    has_payee = any('payee' in col.lower() or 'vendor' in col.lower() or 'merchant' in col.lower() for col in vendor_cols)
    
    if not (has_date and has_amount):
        raise ValueError("Vendor DataFrame must have date and amount columns")

def _normalize_for_matching(df: pd.DataFrame, df_type: str) -> pd.DataFrame:
    """Normalize DataFrame for matching (parse dates, amounts)"""
    df_norm = df.copy()
    
    if df_type == 'financial':
        # Ensure transaction_date is datetime
        df_norm['transaction_date'] = pd.to_datetime(df_norm['transaction_date'])
        df_norm['amount'] = pd.to_numeric(df_norm['amount'], errors='coerce')
        df_norm['payee_name'] = df_norm['payee_name'].astype(str)
    else:  # vendor
        # Find date column
        date_cols = [col for col in df.columns if 'date' in col.lower()]
        if date_cols:
            date_col = date_cols[0]
            df_norm['norm_date'] = pd.to_datetime(df_norm[date_col])
        
        # Find amount column
        amount_cols = [col for col in df.columns if any(term in col.lower() for term in ['amount', 'total', 'cost', 'price'])]
        if amount_cols:
            amount_col = amount_cols[0]
            df_norm['norm_amount'] = pd.to_numeric(df_norm[amount_col], errors='coerce')
        
        # Find payee/vendor column
        payee_cols = [col for col in df.columns if any(term in col.lower() for term in ['payee', 'vendor', 'merchant', 'store', 'name'])]
        if payee_cols:
            payee_col = payee_cols[0]
            df_norm['norm_payee'] = df_norm[payee_col].astype(str)
        else:
            df_norm['norm_payee'] = 'Unknown Vendor'
    
    return df_norm

def _find_candidate_matches(financial_df: pd.DataFrame, vendor_df: pd.DataFrame, config: Dict) -> List[Dict]:
    """Find candidate matches using date and amount tolerances"""
    
    date_tolerance = timedelta(days=config['date_tolerance_days'])
    amount_tolerance = config['amount_tolerance_pct']
    
    candidates = []
    
    for f_idx, f_row in financial_df.iterrows():
        f_date = f_row['transaction_date']
        f_amount = abs(f_row['amount'])  # Use absolute value for matching
        
        for v_idx, v_row in vendor_df.iterrows():
            if 'norm_date' not in v_row or 'norm_amount' not in v_row:
                continue
                
            v_date = v_row['norm_date']
            v_amount = abs(v_row['norm_amount'])
            
            # Skip if date or amount is NaN
            if pd.isna(f_date) or pd.isna(v_date) or pd.isna(f_amount) or pd.isna(v_amount):
                continue
            
            # Check date tolerance
            date_diff = abs((f_date - v_date).days)
            if date_diff > config['date_tolerance_days']:
                continue
            
            # Check amount tolerance
            amount_diff = abs(f_amount - v_amount) / max(f_amount, v_amount)
            if amount_diff > amount_tolerance:
                continue
            
            # This is a candidate match
            candidate = {
                'financial_id': f_row.get('unique_id', str(f_idx)),
                'vendor_id': str(v_idx),
                'financial_txn': f_row,
                'vendor_txn': v_row,
                'match_details': {
                    'date_diff_days': date_diff,
                    'amount_diff_pct': amount_diff,
                    'financial_amount': f_amount,
                    'vendor_amount': v_amount
                }
            }
            candidates.append(candidate)
    
    return candidates

def _calculate_date_score(financial_txn: pd.Series, vendor_txn: pd.Series, config: Dict) -> float:
    """Calculate date proximity score (1.0 = exact match, 0.0 = max tolerance)"""
    try:
        f_date = financial_txn['transaction_date']
        v_date = vendor_txn['norm_date']
        
        if pd.isna(f_date) or pd.isna(v_date):
            return 0.0
        
        date_diff = abs((f_date - v_date).days)
        max_diff = config['date_tolerance_days']
        
        # Linear decay from 1.0 to 0.0
        score = max(0.0, 1.0 - (date_diff / max_diff))
        return score
    except:
        return 0.0

def _calculate_amount_score(financial_txn: pd.Series, vendor_txn: pd.Series, config: Dict) -> float:
    """Calculate amount similarity score (1.0 = exact match, 0.0 = max tolerance)"""
    try:
        f_amount = abs(financial_txn['amount'])
        v_amount = abs(vendor_txn['norm_amount'])
        
        if pd.isna(f_amount) or pd.isna(v_amount) or f_amount == 0 or v_amount == 0:
            return 0.0
        
        amount_diff = abs(f_amount - v_amount) / max(f_amount, v_amount)
        max_diff = config['amount_tolerance_pct']
        
        # Linear decay from 1.0 to 0.0
        score = max(0.0, 1.0 - (amount_diff / max_diff))
        return score
    except:
        return 0.0

def _calculate_payee_similarity_score(financial_txn: pd.Series, vendor_txn: pd.Series) -> float:
    """
    Calculate payee name similarity using hybrid approach:
    1. Check configurable common patterns first
    2. Fall back to fuzzy string matching
    3. Use statistical analysis as final fallback
    """
    try:
        f_payee = str(financial_txn.get('payee_name', '')).upper().strip()
        v_payee = str(vendor_txn.get('norm_payee', '')).upper().strip()
        
        if not f_payee or not v_payee or f_payee == 'NAN' or v_payee == 'NAN':
            return 0.5  # Neutral score if no payee info
        
        # Level 1: Check common merchant patterns from config
        pattern_match_score = _check_common_patterns(f_payee, v_payee)
        if pattern_match_score > 0:
            return pattern_match_score
        
        # Level 2: Pure fuzzy string matching
        fuzzy_score = fuzz.ratio(f_payee, v_payee) / 100.0
        fuzzy_threshold = MATCHING_STRATEGY['payee_matching']['fuzzy_matching_threshold']
        
        if fuzzy_score >= fuzzy_threshold:
            return fuzzy_score
        
        # Level 3: Statistical analysis fallback
        statistical_score = _calculate_statistical_similarity(f_payee, v_payee)
        
        # Return the best score, but cap low fuzzy scores
        final_score = max(fuzzy_score, statistical_score)
        return min(final_score, 0.7)  # Cap to prevent false high confidence
        
    except Exception as e:
        logger.warning(f"Payee similarity calculation failed: {e}")
        return 0.0

def _check_common_patterns(financial_payee: str, vendor_payee: str) -> float:
    """Check if payees match any common merchant patterns"""
    
    if not MATCHING_STRATEGY['payee_matching']['use_common_patterns']:
        return 0.0
    
    financial_words = set(financial_payee.lower().replace('-', ' ').replace('.', ' ').split())
    vendor_words = set(vendor_payee.lower().replace('-', ' ').replace('.', ' ').split())
    
    # Check each merchant group for matches
    for merchant_group, patterns in COMMON_MERCHANT_PATTERNS.items():
        f_has_pattern = any(any(pattern in word for word in financial_words) for pattern in patterns)
        v_has_pattern = any(any(pattern in word for word in vendor_words) for pattern in patterns)
        
        if f_has_pattern and v_has_pattern:
            confidence = MATCHING_STRATEGY['payee_matching']['pattern_match_confidence']
            logger.debug(f"Pattern match found: {merchant_group} - {financial_payee} ↔ {vendor_payee}")
            return confidence
    
    return 0.0

def _calculate_statistical_similarity(payee1: str, payee2: str) -> float:
    """Calculate statistical similarity based on character patterns and structure"""
    
    if not MATCHING_STRATEGY['payee_matching']['fallback_to_statistical']:
        return 0.0
    
    try:
        # Normalize for statistical analysis
        p1_clean = ''.join(c for c in payee1 if c.isalnum()).lower()
        p2_clean = ''.join(c for c in payee2 if c.isalnum()).lower()
        
        if not p1_clean or not p2_clean:
            return 0.0
        
        # Calculate various similarity metrics
        scores = []
        
        # Length similarity (penalize very different lengths)
        len_ratio = min(len(p1_clean), len(p2_clean)) / max(len(p1_clean), len(p2_clean))
        scores.append(len_ratio * 0.3)
        
        # Character overlap
        chars1 = set(p1_clean)
        chars2 = set(p2_clean)
        char_overlap = len(chars1 & chars2) / len(chars1 | chars2) if chars1 | chars2 else 0
        scores.append(char_overlap * 0.4)
        
        # Common substrings (3+ characters)
        common_substrings = 0
        for i in range(len(p1_clean) - 2):
            substring = p1_clean[i:i+3]
            if substring in p2_clean:
                common_substrings += 1
        
        substring_score = min(1.0, common_substrings / max(1, len(p1_clean) - 2))
        scores.append(substring_score * 0.3)
        
        final_score = sum(scores)
        return min(final_score, 0.6)  # Cap statistical matching lower than pattern matching
        
    except Exception as e:
        logger.warning(f"Statistical similarity calculation failed: {e}")
        return 0.0

def _calculate_data_completeness_score(vendor_txn: pd.Series) -> float:
    """Calculate data completeness score based on vendor data richness"""
    try:
        score = 0.0
        
        # Check for description/details
        description_fields = ['description', 'details', 'items', 'notes']
        for field in description_fields:
            if field in vendor_txn and pd.notna(vendor_txn[field]):
                desc_text = str(vendor_txn[field])
                if len(desc_text) > 10:  # Meaningful description
                    score += 0.3
                    break
        
        # Check for category information
        category_fields = ['category', 'type', 'classification']
        for field in category_fields:
            if field in vendor_txn and pd.notna(vendor_txn[field]):
                score += 0.2
                break
        
        # Check for additional structured data
        extra_fields = ['order_id', 'receipt_id', 'location', 'items_count']
        for field in extra_fields:
            if field in vendor_txn and pd.notna(vendor_txn[field]):
                score += 0.1
        
        # Base score for having basic required fields
        score += 0.4
        
        return min(1.0, score)
    except:
        return 0.4

def _extract_enhancement_data(vendor_txn: pd.Series) -> Dict[str, any]:
    """Extract enhancement data from vendor transaction"""
    enhancement_data = {}
    
    # Map common fields to enhancement data
    field_mappings = {
        'details': ['description', 'details', 'items', 'notes', 'summary'],
        'category': ['category', 'type', 'classification'],
        'subcategory': ['subcategory', 'subtype', 'detail_category']
    }
    
    for target_field, source_fields in field_mappings.items():
        for source_field in source_fields:
            if source_field in vendor_txn and pd.notna(vendor_txn[source_field]):
                enhancement_data[target_field] = vendor_txn[source_field]
                break
    
    # Add source file information
    if 'source_file' in vendor_txn:
        enhancement_data['source_file'] = vendor_txn['source_file']
    
    return enhancement_data

def _calculate_quality_metrics(financial_count: int, vendor_count: int, matches: List[EnhancementMatch]) -> Dict[str, float]:
    """Calculate quality metrics for the matching process"""
    if not matches:
        return {
            'match_rate': 0.0,
            'avg_confidence': 0.0,
            'high_confidence_rate': 0.0,
            'potential_enhancement_rate': 0.0
        }
    
    total_matches = len(matches)
    confidences = [m.confidence_score for m in matches]
    high_confidence_count = sum(1 for c in confidences if c >= 0.9)
    
    return {
        'match_rate': total_matches / financial_count if financial_count > 0 else 0.0,
        'avg_confidence': np.mean(confidences),
        'high_confidence_rate': high_confidence_count / total_matches,
        'potential_enhancement_rate': total_matches / financial_count if financial_count > 0 else 0.0
    }