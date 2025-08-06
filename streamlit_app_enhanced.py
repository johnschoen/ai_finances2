"""
Enhanced Streamlit UI for Financial Transaction Deduplicator with Pattern Learning

File: streamlit_app_enhanced.py
Path: financial_deduplicator/streamlit_app_enhanced.py

This enhanced version includes the new Phase 2 features:
- Transaction Enhancement Engine
- Pattern Learning Interface
- User-driven merchant pattern updates
"""

import streamlit as st
import pandas as pd
import json
from pathlib import Path
import tempfile
import shutil
from datetime import datetime
import sys
import traceback

# Add project root to path for imports
sys.path.insert(0, str(Path(__file__).parent))

# Import our modules
from modules.deduplication_engine import DeduplicationEngine, DeduplicationResult
from modules.category_manager import CategoryManager
from modules.ai_assistant import create_ai_assistant

# NEW: Import Phase 2 modules
from modules.enhancement_engine import find_enhancement_matches, EnhancementResult
from modules.pattern_learner import PatternLearner
from ui_components.pattern_suggestion_interface import (
    render_pattern_suggestion_interface, 
    render_pattern_learning_sidebar,
    track_user_approval_for_learning
)

# Page configuration
st.set_page_config(
    page_title="Financial Deduplicator AI",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if 'processing_stage' not in st.session_state:
    st.session_state.processing_stage = 'upload'

if 'uploaded_files' not in st.session_state:
    st.session_state.uploaded_files = []

if 'dedup_result' not in st.session_state:
    st.session_state.dedup_result = None

if 'engine' not in st.session_state:
    st.session_state.engine = None

if 'temp_dir' not in st.session_state:
    st.session_state.temp_dir = None

# NEW: Phase 2 session state
if 'enhancement_result' not in st.session_state:
    st.session_state.enhancement_result = None

if 'show_pattern_suggestions' not in st.session_state:
    st.session_state.show_pattern_suggestions = False

if 'pattern_learner' not in st.session_state:
    st.session_state.pattern_learner = PatternLearner()

def render_sidebar():
    """Render the sidebar navigation and status"""
    
    st.sidebar.title("💰 Financial AI Deduplicator")
    st.sidebar.markdown("---")
    
    # Stage navigation
    stages = {
        'upload': '📁 Upload Files',
        'configure': '⚙️ Configure',
        'process': '🔄 Process', 
        'enhance': '✨ Enhance',      # NEW: Enhancement stage
        'review': '👀 Review',
        'results': '📊 Results'
    }
    
    current_stage = st.session_state.processing_stage
    
    for stage_key, stage_name in stages.items():
        if stage_key == current_stage:
            st.sidebar.markdown(f"**➤ {stage_name}**")
        else:
            if st.sidebar.button(stage_name, key=f"nav_{stage_key}"):
                st.session_state.processing_stage = stage_key
                st.rerun()
    
    st.sidebar.markdown("---")
    
    # Show current status
    if st.session_state.uploaded_files:
        st.sidebar.success(f"✓ {len(st.session_state.uploaded_files)} files uploaded")
    
    if st.session_state.dedup_result:
        st.sidebar.success("✓ Deduplication complete")
        
    # NEW: Enhancement status
    if st.session_state.enhancement_result:
        st.sidebar.success("✓ Enhancement complete")
    
    # NEW: Pattern learning sidebar
    render_pattern_learning_sidebar()

def render_upload_page():
    """Render the file upload page"""
    
    st.header("📁 Upload Transaction Files")
    st.write("Upload CSV files containing your financial transactions. The system supports multiple bank formats.")
    
    # File uploader
    uploaded_files = st.file_uploader(
        "Choose CSV files",
        type=['csv'],
        accept_multiple_files=True,
        help="Upload CSV files from your bank, credit card, or other financial institutions"
    )
    
    if uploaded_files:
        st.session_state.uploaded_files = uploaded_files
        
        # Show uploaded files
        st.success(f"✅ {len(uploaded_files)} files uploaded successfully!")
        
        for file in uploaded_files:
            with st.expander(f"Preview: {file.name}"):
                try:
                    df = pd.read_csv(file)
                    st.write(f"**Rows:** {len(df)} | **Columns:** {len(df.columns)}")
                    st.write("**Columns:**", ", ".join(df.columns.tolist()))
                    st.dataframe(df.head(3))
                except Exception as e:
                    st.error(f"Error reading file: {e}")
        
        # Next step button
        if st.button("➤ Continue to Configuration", type="primary"):
            st.session_state.processing_stage = 'configure'
            st.rerun()
    
    else:
        st.info("👆 Upload your CSV files to get started")

def render_configure_page():
    """Render the configuration page"""
    
    st.header("⚙️ Configuration")
    st.write("Configure the deduplication and enhancement settings.")
    
    if not st.session_state.uploaded_files:
        st.warning("⚠️ Please upload files first")
        return
    
    # Deduplication configuration
    st.subheader("🔄 Deduplication Settings")
    
    col1, col2 = st.columns(2)
    
    with col1:
        similarity_threshold = st.slider(
            "Similarity Threshold",
            min_value=0.5,
            max_value=1.0,
            value=0.85,
            step=0.05,
            help="Higher values = stricter matching (fewer false positives)"
        )
        
        use_ai_assistant = st.checkbox(
            "Enable AI Assistant",
            value=True,
            help="Use AI to help with complex matching decisions"
        )
    
    with col2:
        date_tolerance = st.number_input(
            "Date Tolerance (days)",
            min_value=0,
            max_value=30,
            value=2,
            help="Maximum days apart for potential duplicate dates"
        )
        
        amount_tolerance = st.number_input(
            "Amount Tolerance (%)",
            min_value=0.0,
            max_value=50.0,
            value=5.0,
            step=0.5,
            help="Maximum percentage difference for potential duplicate amounts"
        )
    
    # NEW: Enhancement configuration
    st.subheader("✨ Enhancement Settings")
    
    enable_enhancement = st.checkbox(
        "Enable Transaction Enhancement",
        value=True,
        help="Match transactions with vendor receipts/invoices for detailed information"
    )
    
    if enable_enhancement:
        col3, col4 = st.columns(2)
        
        with col3:
            enhancement_date_tolerance = st.number_input(
                "Enhancement Date Tolerance (days)",
                min_value=1,
                max_value=30,
                value=7,
                help="Days apart for enhancement matching"
            )
            
            auto_merge_confidence = st.slider(
                "Auto-merge Confidence",
                min_value=0.5,
                max_value=1.0,
                value=0.90,
                step=0.05,
                help="Confidence threshold for automatic enhancement"
            )
        
        with col4:
            enhancement_amount_tolerance = st.slider(
                "Enhancement Amount Tolerance (%)",
                min_value=0.05,
                max_value=0.50,
                value=0.10,
                step=0.05,
                help="Amount difference tolerance for enhancement matching"
            )
            
            enable_pattern_learning = st.checkbox(
                "Enable Pattern Learning",
                value=True,
                help="Learn merchant patterns from your approvals"
            )
    
    # Store configuration
    st.session_state.config = {
        'similarity_threshold': similarity_threshold,
        'date_tolerance': date_tolerance,
        'amount_tolerance_pct': amount_tolerance / 100,
        'use_ai_assistant': use_ai_assistant,
        'enable_enhancement': enable_enhancement,
        'enhancement_date_tolerance': enhancement_date_tolerance if enable_enhancement else 7,
        'enhancement_amount_tolerance': enhancement_amount_tolerance if enable_enhancement else 0.10,
        'auto_merge_confidence': auto_merge_confidence if enable_enhancement else 0.90,
        'enable_pattern_learning': enable_pattern_learning if enable_enhancement else False
    }
    
    # Next step button
    if st.button("➤ Start Processing", type="primary"):
        st.session_state.processing_stage = 'process'
        st.rerun()

def render_process_page():
    """Render the processing page"""
    
    st.header("🔄 Processing Transactions")
    
    if not st.session_state.uploaded_files or 'config' not in st.session_state:
        st.warning("⚠️ Please complete the previous steps first")
        return
    
    config = st.session_state.config
    
    # Progress tracking
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    try:
        # Record start time for processing metrics
        start_time = datetime.now()
        
        # Step 1: Initialize engine
        progress_bar.progress(10)
        status_text.text("Initializing deduplication engine...")
        
        engine = DeduplicationEngine()
        st.session_state.engine = engine
        
        # Step 2: Process files
        progress_bar.progress(30)
        status_text.text("Processing uploaded files...")
        
        # Create temporary directory
        temp_dir = tempfile.mkdtemp()
        st.session_state.temp_dir = temp_dir
        
        # Save uploaded files to temp directory
        temp_files = []
        for uploaded_file in st.session_state.uploaded_files:
            temp_path = Path(temp_dir) / uploaded_file.name
            with open(temp_path, 'wb') as f:
                f.write(uploaded_file.getbuffer())
            temp_files.append(str(temp_path))
        
        # Step 3: Run deduplication
        progress_bar.progress(50)
        status_text.text("Running deduplication analysis...")
        
        # Process files one at a time (DeduplicationEngine handles single files)
        all_results = []
        total_transactions = 0
        total_duplicates = 0
        combined_df = None
        
        for i, temp_file in enumerate(temp_files):
            progress = 50 + (40 * (i + 1) / len(temp_files))
            progress_bar.progress(int(progress))
            status_text.text(f"Processing file {i+1}/{len(temp_files)}: {Path(temp_file).name}")
            
            # Create duplicate detection config
            duplicate_config = {
                'similarity_threshold': config['similarity_threshold'],
                'date_tolerance_days': config['date_tolerance'],
                'amount_tolerance_pct': config['amount_tolerance_pct'],
                'use_ai_assistant': config['use_ai_assistant']
            }
            
            file_result = engine.process_single_file_update(temp_file, duplicate_config)
            all_results.append(file_result)
            
            total_transactions += file_result.total_new_transactions or 0
            total_duplicates += file_result.duplicates_found or 0
            
            # Combine dataframes
            if hasattr(file_result, 'final_dataframe') and file_result.final_dataframe is not None:
                if combined_df is None:
                    combined_df = file_result.final_dataframe.copy()
                else:
                    combined_df = pd.concat([combined_df, file_result.final_dataframe], ignore_index=True)
        
        # Create combined result
        class CombinedResult:
            def __init__(self):
                self.total_transactions = total_transactions
                self.duplicates_found = total_duplicates
                self.unique_transactions = total_transactions - total_duplicates
                self.final_dataframe = combined_df
                self.individual_results = all_results
                self.processing_time = (datetime.now() - start_time).total_seconds()
        
        result = CombinedResult()
        st.session_state.dedup_result = result
        
        progress_bar.progress(100)
        status_text.text("✅ Processing complete!")
        
        # Show results summary
        st.success("🎉 Deduplication completed successfully!")
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Transactions", result.total_transactions)
        with col2:
            st.metric("Duplicates Found", result.duplicates_found)
        with col3:
            st.metric("Unique Transactions", result.unique_transactions)
        
        # Next step button
        if config['enable_enhancement']:
            if st.button("➤ Continue to Enhancement", type="primary"):
                st.session_state.processing_stage = 'enhance'
                st.rerun()
        else:
            if st.button("➤ Review Results", type="primary"):
                st.session_state.processing_stage = 'review'
                st.rerun()
        
    except Exception as e:
        progress_bar.progress(0)
        status_text.text("❌ Processing failed")
        st.error(f"Error during processing: {e}")
        st.code(traceback.format_exc())

def render_enhance_page():
    """NEW: Render the enhancement page"""
    
    st.header("✨ Transaction Enhancement")
    st.write("Enhance your transactions with detailed vendor information from receipts and invoices.")
    
    if not st.session_state.dedup_result:
        st.warning("⚠️ Please complete deduplication first")
        return
    
    config = st.session_state.config
    if not config.get('enable_enhancement', False):
        st.info("ℹ️ Enhancement is disabled. Enable it in the configuration step.")
        return
    
    # Upload vendor files
    st.subheader("📄 Upload Vendor Files")
    st.write("Upload receipts, invoices, or order history files (Amazon, etc.) to enhance your transactions.")
    
    vendor_files = st.file_uploader(
        "Choose vendor CSV files",
        type=['csv'],
        accept_multiple_files=True,
        help="Upload Amazon order history, restaurant receipts, etc."
    )
    
    if vendor_files and st.button("🚀 Run Enhancement", type="primary"):
        
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        try:
            # Process vendor files
            progress_bar.progress(20)
            status_text.text("Processing vendor files...")
            
            # For demo, we'll use the Amazon file approach
            # In a full implementation, we'd detect file types automatically
            vendor_dataframes = []
            
            for vendor_file in vendor_files:
                df = pd.read_csv(vendor_file)
                # Clean BOM and normalize columns
                df.columns = df.columns.str.replace('\ufeff', '').str.strip()
                
                # Prepare vendor data (simplified for demo)
                if 'amazon' in vendor_file.name.lower():
                    df['payee_name'] = 'Amazon'
                    df['total_amount'] = pd.to_numeric(df.get('amount', 0), errors='coerce').fillna(0) + \
                                        pd.to_numeric(df.get('tax', 0), errors='coerce').fillna(0)
                    df = df[df['total_amount'] > 0]  # Filter out zero amounts
                
                vendor_dataframes.append(df)
            
            # Get unenhanced transactions
            progress_bar.progress(40)
            status_text.text("Loading transaction data...")
            
            # For demo, we'll work with the dedup result
            # In practice, this would load from master file
            financial_df = st.session_state.dedup_result.final_dataframe
            
            # Filter to unenhanced transactions if column exists
            if 'enhancement_status' in financial_df.columns:
                unenhanced_df = financial_df[financial_df['enhancement_status'] == 'unenhanced']
            else:
                # Add enhancement status column for demo
                financial_df['enhancement_status'] = 'unenhanced'
                unenhanced_df = financial_df.copy()
            
            # Run enhancement for each vendor file
            progress_bar.progress(60)
            status_text.text("Running enhancement matching...")
            
            all_matches = []
            total_high_confidence = 0
            total_medium_confidence = 0
            
            for vendor_df in vendor_dataframes:
                if len(vendor_df) > 0:
                    # Update config for enhancement
                    enhancement_config = {
                        'date_tolerance_days': config['enhancement_date_tolerance'],
                        'amount_tolerance_pct': config['enhancement_amount_tolerance'],
                        'auto_merge_confidence': config['auto_merge_confidence'],
                        'human_review_confidence': 0.50
                    }
                    
                    result = find_enhancement_matches(unenhanced_df, vendor_df, enhancement_config)
                    all_matches.extend(result.high_confidence_matches + result.medium_confidence_matches)
                    total_high_confidence += len(result.high_confidence_matches)
                    total_medium_confidence += len(result.medium_confidence_matches)
            
            progress_bar.progress(100)
            status_text.text("✅ Enhancement complete!")
            
            # Store results
            enhancement_summary = {
                'total_matches': len(all_matches),
                'high_confidence_matches': total_high_confidence,
                'medium_confidence_matches': total_medium_confidence,
                'matches': all_matches
            }
            st.session_state.enhancement_result = enhancement_summary
            
            # Show results
            st.success("🎉 Enhancement completed successfully!")
            
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Total Matches", len(all_matches))
            with col2:
                st.metric("Auto-Enhanced", total_high_confidence)
            with col3:
                st.metric("Need Review", total_medium_confidence)
            
            # Next step button
            if st.button("➤ Review Enhancements", type="primary"):
                st.session_state.processing_stage = 'review'
                st.rerun()
            
        except Exception as e:
            progress_bar.progress(0)
            status_text.text("❌ Enhancement failed")
            st.error(f"Error during enhancement: {e}")
            st.code(traceback.format_exc())
    
    elif not vendor_files:
        st.info("👆 Upload vendor files to start enhancement")

def render_review_page():
    """Render the review page with enhancement support"""
    
    st.header("👀 Review Results")
    
    if not st.session_state.dedup_result:
        st.warning("⚠️ Please complete processing first")
        return
    
    # Show duplicate review
    st.subheader("🔍 Duplicate Review")
    
    if hasattr(st.session_state.dedup_result, 'potential_duplicates') and st.session_state.dedup_result.potential_duplicates:
        st.write(f"Found {len(st.session_state.dedup_result.potential_duplicates)} potential duplicate groups:")
        
        for i, dup_group in enumerate(st.session_state.dedup_result.potential_duplicates[:5]):
            with st.expander(f"Duplicate Group {i+1}"):
                st.dataframe(dup_group)
    else:
        st.success("✅ No duplicates found!")
    
    # NEW: Enhancement review
    if st.session_state.enhancement_result:
        st.subheader("✨ Enhancement Review")
        
        enhancement_result = st.session_state.enhancement_result
        matches = enhancement_result.get('matches', [])
        
        if matches:
            st.write(f"Review {len(matches)} potential enhancements:")
            
            for i, match in enumerate(matches[:10]):  # Show first 10
                with st.expander(f"Enhancement {i+1} - Confidence: {match.confidence_score:.2f}"):
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.write("**Original Transaction:**")
                        st.write(f"ID: {match.financial_transaction_id}")
                        st.write(f"Confidence: {match.confidence_score:.3f}")
                        
                        # Show scoring breakdown
                        st.write("**Scoring:**")
                        st.write(f"Date Score: {match.date_score:.3f}")
                        st.write(f"Amount Score: {match.amount_score:.3f}")
                        st.write(f"Payee Score: {match.payee_score:.3f}")
                        st.write(f"Completeness: {match.completeness_score:.3f}")
                    
                    with col2:
                        st.write("**Enhancement Data:**")
                        for key, value in match.enhancement_data.items():
                            if key == 'details' and len(str(value)) > 100:
                                st.write(f"{key}: {str(value)[:100]}...")
                            else:
                                st.write(f"{key}: {value}")
                        
                        # Approval buttons
                        approve_key = f"approve_enhancement_{i}"
                        reject_key = f"reject_enhancement_{i}"
                        
                        if st.button("✅ Approve", key=approve_key):
                            # Track for pattern learning
                            if st.session_state.config.get('enable_pattern_learning', False):
                                track_user_approval_for_learning(
                                    financial_payee="demo_payee",  # Would get from actual transaction
                                    vendor_payee="demo_vendor",
                                    fuzzy_score=match.payee_score,
                                    user_approved=True
                                )
                            st.success("Enhancement approved!")
                        
                        if st.button("❌ Reject", key=reject_key):
                            # Track rejection for learning
                            if st.session_state.config.get('enable_pattern_learning', False):
                                track_user_approval_for_learning(
                                    financial_payee="demo_payee",
                                    vendor_payee="demo_vendor", 
                                    fuzzy_score=match.payee_score,
                                    user_approved=False
                                )
                            st.info("Enhancement rejected")
        else:
            st.info("No enhancements to review")
    
    # Final results button
    if st.button("➤ View Final Results", type="primary"):
        st.session_state.processing_stage = 'results'
        st.rerun()

def render_results_page():
    """Render the final results page"""
    
    st.header("📊 Final Results")
    
    if not st.session_state.dedup_result:
        st.warning("⚠️ No results to display")
        return
    
    result = st.session_state.dedup_result
    
    # Summary metrics
    st.subheader("📈 Summary")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Transactions", result.total_transactions)
    with col2:
        st.metric("Duplicates Removed", result.duplicates_found)
    with col3:
        st.metric("Final Transactions", result.unique_transactions)
    with col4:
        processing_time = getattr(result, 'processing_time', 0)
        st.metric("Processing Time", f"{processing_time:.1f}s")
    
    # Enhancement results
    if st.session_state.enhancement_result:
        st.subheader("✨ Enhancement Results")
        
        enhancement = st.session_state.enhancement_result
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("Total Matches", enhancement['total_matches'])
        with col2:
            st.metric("Auto-Enhanced", enhancement['high_confidence_matches'])
        with col3:
            st.metric("Manual Review", enhancement['medium_confidence_matches'])
    
    # Download results
    st.subheader("💾 Download Results")
    
    if hasattr(result, 'final_dataframe'):
        csv_data = result.final_dataframe.to_csv(index=False)
        st.download_button(
            label="📥 Download Enhanced Transactions CSV",
            data=csv_data,
            file_name=f"enhanced_transactions_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv"
        )
    
    # Start over button
    if st.button("🔄 Process New Files", type="secondary"):
        # Reset session state
        for key in ['uploaded_files', 'dedup_result', 'enhancement_result', 'config']:
            if key in st.session_state:
                del st.session_state[key]
        st.session_state.processing_stage = 'upload'
        st.rerun()

def main():
    """Main application router"""
    
    render_sidebar()
    
    # Handle pattern suggestions page
    if st.session_state.get('show_pattern_suggestions', False):
        render_pattern_suggestion_interface()
        if st.button("← Back to Main"):
            st.session_state.show_pattern_suggestions = False
            st.rerun()
        return
    
    # Main page routing
    current_stage = st.session_state.processing_stage
    
    if current_stage == 'upload':
        render_upload_page()
    elif current_stage == 'configure':
        render_configure_page()
    elif current_stage == 'process':
        render_process_page()
    elif current_stage == 'enhance':  # NEW
        render_enhance_page()
    elif current_stage == 'review':
        render_review_page()
    elif current_stage == 'results':
        render_results_page()
    else:
        st.error("Unknown page")

if __name__ == "__main__":
    main()