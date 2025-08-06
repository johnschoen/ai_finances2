"""
Pattern Suggestion Interface for Streamlit UI

File: ui_components/pattern_suggestion_interface.py
Path: financial_deduplicator/ui_components/pattern_suggestion_interface.py

Streamlit UI components for reviewing and approving merchant pattern suggestions
generated from successful fuzzy matches.
"""

import streamlit as st
import pandas as pd
from typing import List
from datetime import datetime

from modules.pattern_learner import PatternLearner, PatternSuggestion

def render_pattern_suggestion_interface():
    """
    Main interface for pattern suggestions - shows pending suggestions
    and allows user to approve/reject them
    """
    
    st.header("🧠 Smart Pattern Learning")
    st.write("Review suggested merchant patterns based on your previous match approvals.")
    
    # Initialize pattern learner
    if 'pattern_learner' not in st.session_state:
        st.session_state.pattern_learner = PatternLearner()
    
    learner = st.session_state.pattern_learner
    
    # Generate current suggestions
    suggestions = learner.generate_pattern_suggestions()
    
    if not suggestions:
        st.info("🎉 No new pattern suggestions at this time. The system will learn from your future match approvals!")
        _render_learning_stats(learner)
        return
    
    st.success(f"Found {len(suggestions)} potential new patterns to review:")
    
    # Display each suggestion for user review
    for i, suggestion in enumerate(suggestions):
        _render_single_suggestion(learner, suggestion, i)
    
    # Show learning statistics
    st.divider()
    _render_learning_stats(learner)
    
    # Advanced options
    with st.expander("🔧 Advanced Pattern Learning Options"):
        _render_advanced_options(learner)

def _render_single_suggestion(learner: PatternLearner, suggestion: PatternSuggestion, index: int):
    """Render a single pattern suggestion for user review"""
    
    with st.container():
        st.subheader(f"Suggestion {index + 1}")
        
        # Create two columns for the suggestion details
        col1, col2 = st.columns([2, 1])
        
        with col1:
            # Show the matching details
            st.write("**Match Details:**")
            st.write(f"🏦 **Credit Card Transaction:** `{suggestion.financial_payee}`")
            st.write(f"🏪 **Vendor Name:** `{suggestion.vendor_payee}`")
            st.write(f"📊 **Original Fuzzy Score:** {suggestion.fuzzy_score:.2f}")
            st.write(f"🔄 **Frequency:** Occurred {suggestion.frequency_count} times")
            
            # Show the suggested improvement
            st.write("**Suggested Pattern:**")
            suggestion_text = f"Add `{suggestion.suggested_pattern}` to **{suggestion.suggested_merchant}** patterns"
            st.info(f"💡 {suggestion_text}")
            
            # Show confidence and reasoning
            confidence_color = "green" if suggestion.confidence > 0.8 else "orange" if suggestion.confidence > 0.6 else "red"
            st.write(f"**Confidence:** :{confidence_color}[{suggestion.confidence:.1%}]")
            
            # Show what this will improve
            st.write("**Expected Improvement:**")
            st.write(f"• Future transactions like `{suggestion.financial_payee}` will automatically match with high confidence")
            st.write(f"• Reduces manual review for similar {suggestion.suggested_merchant} transactions")
        
        with col2:
            # Decision buttons
            st.write("**Your Decision:**")
            
            approve_key = f"approve_{index}_{suggestion.suggested_pattern}"
            reject_key = f"reject_{index}_{suggestion.suggested_pattern}"
            
            if st.button("✅ Approve Pattern", key=approve_key, type="primary"):
                success = learner.approve_pattern_suggestion(suggestion)
                if success:
                    st.success(f"✅ Pattern approved! `{suggestion.suggested_pattern}` added to {suggestion.suggested_merchant}")
                    st.rerun()  # Refresh to remove this suggestion
                else:
                    st.error("❌ Failed to approve pattern")
            
            if st.button("❌ Reject Pattern", key=reject_key):
                success = learner.reject_pattern_suggestion(suggestion)
                if success:
                    st.info(f"Pattern rejected. Won't suggest `{suggestion.suggested_pattern}` again.")
                    st.rerun()  # Refresh to remove this suggestion
                else:
                    st.error("❌ Failed to reject pattern")
            
            # Show timing info
            st.write("**Timing:**")
            st.write(f"First seen: {suggestion.first_seen.strftime('%m/%d/%Y')}")
            st.write(f"Last seen: {suggestion.last_seen.strftime('%m/%d/%Y')}")
        
        st.divider()

def _render_learning_stats(learner: PatternLearner):
    """Display learning system statistics"""
    
    stats = learner.get_learning_stats()
    
    st.subheader("📈 Learning System Performance")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Patterns Tracked", stats.fuzzy_matches_tracked)
        
    with col2:
        st.metric("Patterns Approved", stats.patterns_approved)
        
    with col3:
        st.metric("Patterns Rejected", stats.patterns_rejected)
        
    with col4:
        approval_rate = stats.patterns_approved / max(1, stats.patterns_approved + stats.patterns_rejected)
        st.metric("Approval Rate", f"{approval_rate:.1%}")
    
    # Show current pattern dictionary size
    from config.enhancement_rules import COMMON_MERCHANT_PATTERNS
    total_patterns = sum(len(patterns) for patterns in COMMON_MERCHANT_PATTERNS.values())
    st.info(f"Current pattern dictionary contains {len(COMMON_MERCHANT_PATTERNS)} merchants with {total_patterns} total patterns")

def _render_advanced_options(learner: PatternLearner):
    """Render advanced pattern learning configuration options"""
    
    st.write("**Pattern Learning Configuration:**")
    
    # Minimum frequency threshold
    min_frequency = st.number_input(
        "Minimum occurrences before suggesting pattern",
        min_value=1,
        max_value=10,
        value=2,
        help="How many times a fuzzy match must occur before suggesting it as a new pattern"
    )
    
    # Pattern confidence threshold
    confidence_threshold = st.slider(
        "Minimum confidence for suggestions",
        min_value=0.5,
        max_value=0.95,
        value=0.7,
        step=0.05,
        help="Minimum confidence score required to suggest a new pattern"
    )
    
    # Option to export/import patterns
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("📤 Export Current Patterns"):
            _export_patterns()
    
    with col2:
        uploaded_file = st.file_uploader("📥 Import Pattern File", type=['json'])
        if uploaded_file:
            _import_patterns(uploaded_file)
    
    # Reset learning data option
    if st.button("🗑️ Reset Learning Data", type="secondary"):
        if st.confirm("Are you sure you want to reset all learning data? This cannot be undone."):
            _reset_learning_data(learner)

def _export_patterns():
    """Export current patterns to downloadable JSON file"""
    import json
    from config.enhancement_rules import COMMON_MERCHANT_PATTERNS
    
    export_data = {
        "export_date": datetime.now().isoformat(),
        "patterns": COMMON_MERCHANT_PATTERNS,
        "description": "Merchant patterns exported from financial deduplicator"
    }
    
    json_str = json.dumps(export_data, indent=2)
    st.download_button(
        label="💾 Download Pattern File",
        data=json_str,
        file_name=f"merchant_patterns_{datetime.now().strftime('%Y%m%d')}.json",
        mime="application/json"
    )

def _import_patterns(uploaded_file):
    """Import patterns from uploaded JSON file"""
    try:
        import json
        from config.enhancement_rules import COMMON_MERCHANT_PATTERNS
        
        pattern_data = json.load(uploaded_file)
        
        if "patterns" in pattern_data:
            imported_patterns = pattern_data["patterns"]
            
            # Merge with existing patterns (don't overwrite)
            for merchant, patterns in imported_patterns.items():
                if merchant not in COMMON_MERCHANT_PATTERNS:
                    COMMON_MERCHANT_PATTERNS[merchant] = []
                
                for pattern in patterns:
                    if pattern not in COMMON_MERCHANT_PATTERNS[merchant]:
                        COMMON_MERCHANT_PATTERNS[merchant].append(pattern)
            
            st.success(f"✅ Successfully imported patterns for {len(imported_patterns)} merchants!")
        else:
            st.error("❌ Invalid pattern file format")
            
    except Exception as e:
        st.error(f"❌ Error importing patterns: {e}")

def _reset_learning_data(learner: PatternLearner):
    """Reset all learning data"""
    try:
        learner.tracked_matches = {}
        learner.pending_suggestions = []
        learner._save_tracked_matches()
        st.success("✅ Learning data reset successfully!")
    except Exception as e:
        st.error(f"❌ Error resetting learning data: {e}")

def render_pattern_learning_sidebar():
    """Sidebar component showing quick pattern learning status"""
    
    st.sidebar.subheader("🧠 Pattern Learning")
    
    # Quick stats
    try:
        learner = PatternLearner()
        suggestions = learner.generate_pattern_suggestions()
        
        if suggestions:
            st.sidebar.info(f"💡 {len(suggestions)} new pattern suggestions available!")
            if st.sidebar.button("Review Patterns"):
                st.session_state.show_pattern_suggestions = True
        else:
            st.sidebar.success("✅ No pending pattern suggestions")
            
        # Show current pattern count
        from config.enhancement_rules import COMMON_MERCHANT_PATTERNS
        pattern_count = sum(len(patterns) for patterns in COMMON_MERCHANT_PATTERNS.values())
        st.sidebar.write(f"📚 {pattern_count} patterns learned")
        
    except Exception as e:
        st.sidebar.error(f"Pattern learning error: {e}")

# Helper function for integration with main enhancement workflow
def track_user_approval_for_learning(financial_payee: str, vendor_payee: str, 
                                   fuzzy_score: float, user_approved: bool):
    """
    Helper function to track user approvals for pattern learning
    Call this when user approves/rejects matches in the main UI
    """
    try:
        learner = PatternLearner()
        learner.track_successful_fuzzy_match(
            financial_payee=financial_payee,
            vendor_payee=vendor_payee,
            fuzzy_score=fuzzy_score,
            user_approved=user_approved
        )
    except Exception as e:
        st.error(f"Error tracking match for learning: {e}")