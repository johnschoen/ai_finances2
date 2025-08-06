#!/usr/bin/env python3
"""
Demo Pattern Learning Interface

This script demonstrates the pattern suggestion interface by:
1. Simulating some successful fuzzy matches
2. Generating pattern suggestions  
3. Showing the Streamlit UI for review
"""

import streamlit as st
import sys
from pathlib import Path

# Add modules to path
sys.path.append(str(Path(__file__).parent))

from modules.pattern_learner import PatternLearner
from ui_components.pattern_suggestion_interface import render_pattern_suggestion_interface

def setup_demo_data():
    """Create some demo pattern learning data"""
    
    learner = PatternLearner()
    
    # Simulate some successful fuzzy matches that should generate suggestions
    demo_matches = [
        # Amazon variations
        ("AMZN MKTP US*AM3JR45K2", "Amazon", 0.82),
        ("AMAZON.COM*AM2JR22V3", "Amazon", 0.85), 
        ("AMAZON PRIME*AM4KL88B1", "Amazon", 0.78),
        
        # Starbucks variations
        ("STARBUCKS STORE 12345", "Starbucks", 0.88),
        ("SBUX MOBILE ORDER 67890", "Starbucks", 0.81),
        
        # Home Depot variations  
        ("THE HOME DEPOT #1234", "Home Depot", 0.85),
        ("HOME DEPOT SUPPLY", "Home Depot", 0.79),
        
        # New merchant - not in current patterns
        ("TRADER JOES #123", "Trader Joe's", 0.83),
        ("TJ GROCERIES STORE 456", "Trader Joe's", 0.80)
    ]
    
    # Track each match multiple times to trigger suggestions
    for financial_payee, vendor_payee, score in demo_matches:
        for _ in range(3):  # Simulate 3 occurrences each
            learner.track_successful_fuzzy_match(financial_payee, vendor_payee, score, True)
    
    st.success("✅ Demo data created! Generated pattern suggestions from simulated user approvals.")
    return learner

def main():
    """Main demo application"""
    
    st.set_page_config(
        page_title="Pattern Learning Demo",
        page_icon="🧠",
        layout="wide"
    )
    
    st.title("🧠 Pattern Learning System Demo")
    st.write("This demo shows how the system learns merchant patterns from your match approvals.")
    
    # Setup demo data
    with st.expander("🎬 Setup Demo Data", expanded=True):
        st.write("Click below to simulate successful fuzzy matches and generate pattern suggestions:")
        
        if st.button("🚀 Generate Demo Suggestions", type="primary"):
            setup_demo_data()
    
    st.divider()
    
    # Show the pattern suggestion interface
    render_pattern_suggestion_interface()
    
    # Show example of how this integrates with the main workflow
    st.divider()
    st.subheader("🔄 Integration with Enhancement Workflow")
    st.write("In the main application, this learning happens automatically:")
    
    with st.code_container():
        st.code("""
# When user approves a match in the main UI:
if user_clicks_approve:
    # Enhance the transaction
    enhanced_txn = merge_transaction_metadata(...)
    
    # Track for pattern learning
    track_user_approval_for_learning(
        financial_payee=txn['payee_name'],
        vendor_payee=vendor_data['payee_name'],
        fuzzy_score=match.payee_score,
        user_approved=True
    )
        """, language="python")
    
    st.info("💡 The system automatically learns from every match you approve, suggesting new patterns after 2+ occurrences.")

if __name__ == "__main__":
    main()