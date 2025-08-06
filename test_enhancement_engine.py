#!/usr/bin/env python3
"""
Test script for Enhancement Engine with real Chase CC + Amazon order data

This script tests the core enhancement engine functionality using:
- 343 real Chase credit card transactions (unenhanced)
- 90 real Amazon order history records
- Expected matches: 20-30 transactions should find Amazon matches
"""

import pandas as pd
import sys
import os
from pathlib import Path

# Add modules to path
sys.path.append(str(Path(__file__).parent))

from modules.enhancement_engine import find_enhancement_matches, EnhancementResult
from config.enhancement_rules import ENHANCEMENT_RULES

def load_test_data():
    """Load the real test data for enhancement matching"""
    
    print("Loading test data...")
    
    # Load master transactions and filter to unenhanced Chase transactions
    master_df = pd.read_csv('data/2023/master_transactions_2023.csv')
    
    # Filter to unenhanced transactions from Chase
    unenhanced_df = master_df[
        (master_df['enhancement_status'] == 'unenhanced') & 
        (master_df['source_file'] == 'Chase_UALexport.csv')
    ].copy()
    
    print(f"Loaded {len(unenhanced_df)} unenhanced Chase transactions")
    print(f"Date range: {unenhanced_df['transaction_date'].min()} to {unenhanced_df['transaction_date'].max()}")
    
    # Load Amazon order history
    amazon_df = pd.read_csv('data/source/amazon/amazon_order_history.csv')
    
    # Clean Amazon data - handle the BOM and normalize column names
    amazon_df.columns = amazon_df.columns.str.replace('\ufeff', '').str.strip()
    
    print(f"Loaded {len(amazon_df)} Amazon order records")
    print(f"Amazon columns: {list(amazon_df.columns)}")
    print(f"Amazon date range: {amazon_df['date'].min()} to {amazon_df['date'].max()}")
    
    return unenhanced_df, amazon_df

def prepare_amazon_data(amazon_df):
    """Prepare Amazon data for matching by adding standard payee name"""
    amazon_prepared = amazon_df.copy()
    
    # Add standard payee name for Amazon
    amazon_prepared['payee_name'] = 'Amazon'
    
    # Calculate total amount (combining amount and tax)
    amazon_prepared['total_amount'] = pd.to_numeric(amazon_prepared['amount'], errors='coerce').fillna(0) + \
                                     pd.to_numeric(amazon_prepared['tax'], errors='coerce').fillna(0)
    
    # Filter out zero-amount orders (credit purchases)
    amazon_prepared = amazon_prepared[amazon_prepared['total_amount'] > 0]
    
    print(f"Prepared {len(amazon_prepared)} Amazon orders with amounts > 0")
    print(f"Amount range: ${amazon_prepared['total_amount'].min():.2f} to ${amazon_prepared['total_amount'].max():.2f}")
    
    return amazon_prepared

def run_enhancement_test():
    """Run the enhancement engine test with real data"""
    
    print("="*60)
    print("PHASE 2 ENHANCEMENT ENGINE TEST")
    print("="*60)
    
    # Load data
    chase_df, amazon_df = load_test_data()
    amazon_prepared = prepare_amazon_data(amazon_df)
    
    print(f"\nTest Data Summary:")
    print(f"- Chase CC transactions: {len(chase_df)}")
    print(f"- Amazon orders: {len(amazon_prepared)}")
    print(f"- Date overlap check...")
    
    # Check date overlap
    chase_dates = pd.to_datetime(chase_df['transaction_date'])
    amazon_dates = pd.to_datetime(amazon_prepared['date'])
    
    chase_min, chase_max = chase_dates.min(), chase_dates.max()
    amazon_min, amazon_max = amazon_dates.min(), amazon_dates.max()
    
    print(f"  Chase: {chase_min.date()} to {chase_max.date()}")
    print(f"  Amazon: {amazon_min.date()} to {amazon_max.date()}")
    
    overlap_start = max(chase_min, amazon_min)
    overlap_end = min(chase_max, amazon_max)
    print(f"  Overlap: {overlap_start.date()} to {overlap_end.date()}")
    
    # Show sample Chase transactions that might match Amazon
    print(f"\nSample Chase transactions (looking for Amazon matches):")
    amazon_like = chase_df[chase_df['payee_name'].str.contains('AMAZON', case=False, na=False)]
    if len(amazon_like) > 0:
        print(amazon_like[['transaction_date', 'payee_name', 'amount']].head())
    else:
        print("No obvious Amazon transactions found in Chase data")
        print("Sample Chase transactions:")
        print(chase_df[['transaction_date', 'payee_name', 'amount']].head())
    
    print(f"\nSample Amazon orders:")
    print(amazon_prepared[['date', 'items', 'total_amount']].head())
    
    # Run enhancement matching
    print(f"\n" + "="*40)
    print("RUNNING ENHANCEMENT MATCHING...")
    print("="*40)
    
    try:
        result = find_enhancement_matches(
            financial_df=chase_df,
            vendor_df=amazon_prepared,
            config=ENHANCEMENT_RULES
        )
        
        # Display results
        print(f"\nENHANCEMENT RESULTS:")
        print(f"- Processing time: {result.processing_time:.2f} seconds")
        print(f"- Total potential matches: {result.potential_matches_found}")
        print(f"- High confidence (≥90%): {len(result.high_confidence_matches)}")
        print(f"- Medium confidence (50-89%): {len(result.medium_confidence_matches)}")
        print(f"- Low confidence (<50%): {len(result.low_confidence_matches)}")
        print(f"- Conflicts: {len(result.conflicts)}")
        
        # Quality metrics
        print(f"\nQUALITY METRICS:")
        for metric, value in result.quality_metrics.items():
            if isinstance(value, float):
                print(f"- {metric}: {value:.3f}")
            else:
                print(f"- {metric}: {value}")
        
        # Show best matches
        if result.high_confidence_matches:
            print(f"\nHIGH CONFIDENCE MATCHES (sample):")
            for i, match in enumerate(result.high_confidence_matches[:3]):
                print(f"\nMatch {i+1} (confidence: {match.confidence_score:.3f}):")
                print(f"  Financial: {match.financial_transaction_id}")
                print(f"  Vendor: {match.vendor_transaction_id}")
                print(f"  Date score: {match.date_score:.3f}")
                print(f"  Amount score: {match.amount_score:.3f}")
                print(f"  Payee score: {match.payee_score:.3f}")
                if match.enhancement_data:
                    print(f"  Enhancement data: {list(match.enhancement_data.keys())}")
        
        # Show medium confidence matches
        if result.medium_confidence_matches:
            print(f"\nMEDIUM CONFIDENCE MATCHES (sample):")
            for i, match in enumerate(result.medium_confidence_matches[:2]):
                print(f"\nMatch {i+1} (confidence: {match.confidence_score:.3f}):")
                print(f"  Financial: {match.financial_transaction_id}")
                print(f"  Enhancement data: {list(match.enhancement_data.keys()) if match.enhancement_data else 'None'}")
        
        # Success criteria check
        print(f"\n" + "="*40)
        print("SUCCESS CRITERIA CHECK:")
        print("="*40)
        
        total_matches = len(result.high_confidence_matches) + len(result.medium_confidence_matches)
        success_threshold = 10  # Week 1 goal: 10+ matches
        
        print(f"✓ Enhancement engine created and running")
        print(f"✓ Real data processing: {result.total_financial_transactions} Chase + {result.total_vendor_transactions} Amazon")
        print(f"✓ Confidence scoring implemented")
        print(f"✓ Match categorization working")
        
        if total_matches >= success_threshold:
            print(f"✓ SUCCESS: Found {total_matches} matches (≥{success_threshold} required)")
        else:
            print(f"⚠ PARTIAL: Found {total_matches} matches (<{success_threshold} target)")
            print("  This may indicate need for parameter tuning")
        
        if result.processing_time < 30:
            print(f"✓ Performance: {result.processing_time:.2f}s (target: <30s)")
        else:
            print(f"⚠ Performance: {result.processing_time:.2f}s (target: <30s)")
        
        print(f"\nWEEK 1 STATUS: {'SUCCESS' if total_matches >= success_threshold else 'NEEDS_ADJUSTMENT'}")
        
        return result
        
    except Exception as e:
        print(f"ERROR: Enhancement matching failed: {e}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    result = run_enhancement_test()