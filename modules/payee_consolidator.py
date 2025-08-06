"""
Payee consolidation module for cleaning and matching payee name variations

File: modules/payee_consolidator.py
Path: financial_deduplicator/modules/payee_consolidator.py

This module handles the complex task of consolidating payee names that appear
in various formats (e.g., "ATT Mobile", "AT&T Wireless", "AT & T") into
standardized names. Uses fuzzy matching and AI assistance for intelligent grouping.
"""

import pandas as pd
import numpy as np
import re
from typing import Dict, List, Tuple, Optional, Set
import logging
from collections import defaultdict, Counter
from fuzzywuzzy import fuzz, process

logger = logging.getLogger(__name__)


class PayeeConsolidationError(Exception):
    """Custom exception for payee consolidation errors"""
    pass


def normalize_payee_name(payee: str) -> str:
    """
    Normalize a payee name for better matching
    
    Args:
        payee: Raw payee name
        
    Returns:
        Normalized payee name
    """
    if pd.isna(payee) or payee is None:
        return ""
    
    # Start with basic cleaning
    normalized = str(payee).strip()
    
    if not normalized:
        return ""
    
    # Convert to uppercase for consistency
    normalized = normalized.upper()
    
    # Remove extra whitespace
    normalized = re.sub(r'\s+', ' ', normalized)
    
    # Remove common prefixes that don't add value
    prefixes_to_remove = ['THE ', 'A ', 'AN ']
    for prefix in prefixes_to_remove:
        if normalized.startswith(prefix):
            normalized = normalized[len(prefix):].strip()
    
    # Remove common business suffixes
    business_suffixes = [
        ' INC', ' INC.', ' LLC', ' LLC.', ' LTD', ' LTD.', 
        ' CORP', ' CORP.', ' CO', ' CO.', ' COMPANY',
        ' INCORPORATED', ' LIMITED', ' CORPORATION'
    ]
    for suffix in business_suffixes:
        if normalized.endswith(suffix):
            normalized = normalized[:-len(suffix)].strip()
    
    # Normalize common symbols and abbreviations
    symbol_map = {
        '&': 'AND',
        '@': 'AT',
        '#': 'NUMBER',
        '%': 'PERCENT',
        '+': 'PLUS',
        '  ': ' '  # Double spaces to single
    }
    
    for symbol, replacement in symbol_map.items():
        normalized = normalized.replace(symbol, replacement)
    
    # Remove location/store identifiers that might cause false negatives
    # e.g., "STARBUCKS #1234" -> "STARBUCKS"
    normalized = re.sub(r'\s*#\d+.*$', '', normalized)
    normalized = re.sub(r'\s*\d{3,}.*$', '', normalized)  # Remove long numbers at end
    
    # Remove extra punctuation but keep important ones
    normalized = re.sub(r'[^\w\s\-\.]', '', normalized)
    
    # Final cleanup
    normalized = re.sub(r'\s+', ' ', normalized).strip()
    
    return normalized


def calculate_payee_similarity(payee1: str, payee2: str) -> Dict[str, float]:
    """
    Calculate various similarity scores between two payee names
    
    Args:
        payee1: First payee name
        payee2: Second payee name
        
    Returns:
        Dictionary with different similarity scores
    """
    # Normalize both names
    norm1 = normalize_payee_name(payee1)
    norm2 = normalize_payee_name(payee2)
    
    if not norm1 or not norm2:
        return {'ratio': 0.0, 'partial_ratio': 0.0, 'token_sort_ratio': 0.0, 'token_set_ratio': 0.0}
    
    # If they're identical after normalization, perfect match
    if norm1 == norm2:
        return {'ratio': 100.0, 'partial_ratio': 100.0, 'token_sort_ratio': 100.0, 'token_set_ratio': 100.0}
    
    # Calculate various similarity metrics
    similarity_scores = {
        'ratio': fuzz.ratio(norm1, norm2),
        'partial_ratio': fuzz.partial_ratio(norm1, norm2),
        'token_sort_ratio': fuzz.token_sort_ratio(norm1, norm2),
        'token_set_ratio': fuzz.token_set_ratio(norm1, norm2)
    }
    
    return similarity_scores


def find_similar_payees(payee_list: List[str], similarity_threshold: float = 85.0) -> List[List[str]]:
    """
    Find groups of similar payees using fuzzy matching
    
    Args:
        payee_list: List of unique payee names
        similarity_threshold: Minimum similarity score to consider a match
        
    Returns:
        List of lists, where each inner list contains similar payees
    """
    if not payee_list:
        return []
    
    # Remove duplicates and normalize
    unique_payees = list(set([p for p in payee_list if p and str(p).strip()]))
    
    if len(unique_payees) < 2:
        return [[payee] for payee in unique_payees]
    
    logger.info(f"Finding similar payees among {len(unique_payees)} unique names")
    
    # Create similarity groups
    groups = []
    processed = set()
    
    for i, payee1 in enumerate(unique_payees):
        if payee1 in processed:
            continue
            
        # Start a new group with this payee
        current_group = [payee1]
        processed.add(payee1)
        
        # Find all similar payees
        for j, payee2 in enumerate(unique_payees[i+1:], i+1):
            if payee2 in processed:
                continue
                
            similarity = calculate_payee_similarity(payee1, payee2)
            
            # Use the highest similarity score for matching
            max_similarity = max(similarity.values())
            
            if max_similarity >= similarity_threshold:
                current_group.append(payee2)
                processed.add(payee2)
                logger.debug(f"Matched '{payee1}' with '{payee2}' (score: {max_similarity:.1f})")
        
        groups.append(current_group)
    
    # Filter out single-item groups for reporting
    multi_item_groups = [group for group in groups if len(group) > 1]
    single_item_groups = [group for group in groups if len(group) == 1]
    
    logger.info(f"Found {len(multi_item_groups)} groups with multiple similar payees")
    logger.info(f"Found {len(single_item_groups)} unique payees with no matches")
    
    return groups


def suggest_canonical_payee_name(payee_group: List[str]) -> str:
    """
    Suggest the best canonical name for a group of similar payees
    
    Args:
        payee_group: List of similar payee names
        
    Returns:
        Suggested canonical payee name
    """
    if not payee_group:
        return ""
    
    if len(payee_group) == 1:
        return payee_group[0]
    
    # Prefer the most common name
    name_counts = Counter(payee_group)
    most_common = name_counts.most_common(1)[0][0]
    
    # If there's a tie, prefer the longest name (likely more complete)
    tied_names = [name for name, count in name_counts.items() if count == name_counts[most_common]]
    
    if len(tied_names) > 1:
        # Choose the longest name
        canonical = max(tied_names, key=len)
    else:
        canonical = most_common
    
    logger.debug(f"Suggested canonical name for {payee_group}: '{canonical}'")
    
    return canonical


def build_payee_mapping_dict(similar_groups: List[List[str]]) -> Dict[str, str]:
    """
    Build a mapping dictionary from similar payee groups
    
    Args:
        similar_groups: List of lists containing similar payees
        
    Returns:
        Dictionary mapping original payee names to canonical names
    """
    mapping_dict = {}
    
    for group in similar_groups:
        if len(group) <= 1:
            # Single payee - maps to itself
            if group:
                mapping_dict[group[0]] = group[0]
            continue
        
        # Multiple payees - find canonical name
        canonical_name = suggest_canonical_payee_name(group)
        
        for payee in group:
            mapping_dict[payee] = canonical_name
        
        logger.info(f"Mapping group {group} -> '{canonical_name}'")
    
    return mapping_dict


def apply_payee_mapping(df: pd.DataFrame, 
                       mapping_dict: Dict[str, str], 
                       payee_column: str = 'payee_name') -> pd.DataFrame:
    """
    Apply payee name mappings to a DataFrame
    
    Args:
        df: Input DataFrame
        mapping_dict: Dictionary mapping original names to canonical names
        payee_column: Name of the payee column
        
    Returns:
        DataFrame with consolidated payee names
    """
    if payee_column not in df.columns:
        raise PayeeConsolidationError(f"Payee column '{payee_column}' not found in DataFrame")
    
    consolidated_df = df.copy()
    
    # Apply the mapping
    consolidated_df[payee_column] = consolidated_df[payee_column].map(
        lambda x: mapping_dict.get(x, x) if pd.notna(x) else x
    )
    
    # Count the changes
    original_unique = df[payee_column].nunique()
    consolidated_unique = consolidated_df[payee_column].nunique()
    
    logger.info(f"Payee consolidation: {original_unique} -> {consolidated_unique} unique payees")
    logger.info(f"Reduced by {original_unique - consolidated_unique} payees")
    
    return consolidated_df


def extract_payee_variations(df: pd.DataFrame, 
                           payee_column: str = 'payee_name') -> Dict[str, List[str]]:
    """
    Extract and analyze payee name variations from a DataFrame
    
    Args:
        df: Input DataFrame
        payee_column: Name of the payee column
        
    Returns:
        Dictionary with analysis of payee variations
    """
    if payee_column not in df.columns:
        raise PayeeConsolidationError(f"Payee column '{payee_column}' not found in DataFrame")
    
    # Get all unique payees
    unique_payees = df[payee_column].dropna().unique().tolist()
    
    # Get payee frequency
    payee_counts = df[payee_column].value_counts().to_dict()
    
    analysis = {
        'total_unique_payees': len(unique_payees),
        'payee_list': unique_payees,
        'payee_frequencies': payee_counts,
        'most_common_payees': list(df[payee_column].value_counts().head(10).index),
        'single_occurrence_payees': [
            payee for payee, count in payee_counts.items() if count == 1
        ]
    }
    
    logger.info(f"Payee analysis: {analysis['total_unique_payees']} unique payees")
    logger.info(f"Single occurrence payees: {len(analysis['single_occurrence_payees'])}")
    
    return analysis


def consolidate_payees(df: pd.DataFrame,
                      payee_column: str = 'payee_name',
                      similarity_threshold: float = 85.0,
                      custom_mappings: Optional[Dict[str, str]] = None) -> Tuple[pd.DataFrame, Dict[str, any]]:
    """
    Complete payee consolidation pipeline
    
    Args:
        df: Input DataFrame
        payee_column: Name of the payee column
        similarity_threshold: Minimum similarity score for grouping
        custom_mappings: Optional custom payee mappings
        
    Returns:
        Tuple of (consolidated_df, consolidation_report)
        
    Raises:
        PayeeConsolidationError: If consolidation fails
    """
    try:
        logger.info("Starting payee consolidation pipeline")
        
        consolidation_report = {
            'original_row_count': len(df),
            'payee_analysis': {},
            'similar_groups': [],
            'mapping_applied': {},
            'consolidation_successful': False,
            'steps_completed': []
        }
        
        # Step 1: Analyze current payees
        payee_analysis = extract_payee_variations(df, payee_column)
        consolidation_report['payee_analysis'] = payee_analysis
        consolidation_report['steps_completed'].append('payee_analysis')
        
        # Step 2: Find similar payees
        unique_payees = payee_analysis['payee_list']
        similar_groups = find_similar_payees(unique_payees, similarity_threshold)
        consolidation_report['similar_groups'] = similar_groups
        consolidation_report['steps_completed'].append('similarity_analysis')
        
        # Step 3: Build mapping dictionary
        auto_mapping = build_payee_mapping_dict(similar_groups)
        
        # Merge with custom mappings if provided
        final_mapping = auto_mapping.copy()
        if custom_mappings:
            final_mapping.update(custom_mappings)
            logger.info(f"Applied {len(custom_mappings)} custom payee mappings")
        
        consolidation_report['mapping_applied'] = final_mapping
        consolidation_report['steps_completed'].append('mapping_built')
        
        # Step 4: Apply the mapping
        consolidated_df = apply_payee_mapping(df, final_mapping, payee_column)
        consolidation_report['steps_completed'].append('mapping_applied')
        
        # Step 5: Final analysis
        final_unique_payees = consolidated_df[payee_column].nunique()
        original_unique_payees = payee_analysis['total_unique_payees']
        
        consolidation_report['original_unique_payees'] = original_unique_payees
        consolidation_report['final_unique_payees'] = final_unique_payees
        consolidation_report['payees_consolidated'] = original_unique_payees - final_unique_payees
        consolidation_report['consolidation_successful'] = True
        consolidation_report['final_row_count'] = len(consolidated_df)
        
        logger.info("Payee consolidation completed successfully")
        
        return consolidated_df, consolidation_report
        
    except Exception as e:
        logger.error(f"Payee consolidation failed: {str(e)}")
        raise PayeeConsolidationError(f"Payee consolidation failed: {str(e)}")


def generate_payee_consolidation_suggestions(df: pd.DataFrame,
                                           payee_column: str = 'payee_name',
                                           similarity_threshold: float = 80.0) -> List[Dict[str, any]]:
    """
    Generate payee consolidation suggestions for human review
    
    Args:
        df: Input DataFrame
        payee_column: Name of the payee column  
        similarity_threshold: Minimum similarity score for suggestions
        
    Returns:
        List of consolidation suggestions for human review
    """
    try:
        # Get payee analysis
        payee_analysis = extract_payee_variations(df, payee_column)
        unique_payees = payee_analysis['payee_list']
        payee_frequencies = payee_analysis['payee_frequencies']
        
        # Find similar groups
        similar_groups = find_similar_payees(unique_payees, similarity_threshold)
        
        # Generate suggestions for groups with multiple payees
        suggestions = []
        
        for group in similar_groups:
            if len(group) <= 1:
                continue
                
            # Calculate total frequency for this group
            total_frequency = sum(payee_frequencies.get(payee, 0) for payee in group)
            
            # Get similarity scores within the group
            similarity_scores = []
            for i, payee1 in enumerate(group):
                for payee2 in group[i+1:]:
                    scores = calculate_payee_similarity(payee1, payee2)
                    max_score = max(scores.values())
                    similarity_scores.append(max_score)
            
            avg_similarity = np.mean(similarity_scores) if similarity_scores else 0
            
            # Create suggestion
            suggestion = {
                'group': group,
                'suggested_canonical': suggest_canonical_payee_name(group),
                'total_transactions': total_frequency,
                'average_similarity': round(avg_similarity, 1),
                'payee_frequencies': {payee: payee_frequencies.get(payee, 0) for payee in group},
                'confidence': 'high' if avg_similarity > 90 else 'medium' if avg_similarity > 80 else 'low'
            }
            
            suggestions.append(suggestion)
        
        # Sort by total frequency (most common groups first)
        suggestions.sort(key=lambda x: x['total_transactions'], reverse=True)
        
        logger.info(f"Generated {len(suggestions)} payee consolidation suggestions")
        
        return suggestions
        
    except Exception as e:
        logger.error(f"Failed to generate payee consolidation suggestions: {str(e)}")
        return []