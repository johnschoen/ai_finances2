"""
Column mapping configurations for standardizing various CSV formats

File: config/column_mappings.py
Path: financial_deduplicator/config/column_mappings.py

This configuration module defines the standard column schema and mappings
for converting various bank/credit card CSV export formats into a unified structure.
"""

# Standard column names that all data will be normalized to
# Enhanced for universal 9-column schema with transaction enhancement support
STANDARD_COLUMNS = {
    'date': 'transaction_date',
    'payee': 'payee_name', 
    'amount': 'amount',
    'description': 'description',
    'details': 'details',  # NEW: Detailed transaction information (from vendor files)
    'account': 'account_name',
    'transaction_type': 'transaction_type',  # NEW: purchase, payment, transfer, fee
    'category': 'category',
    'subcategory': 'subcategory',
    'source_file': 'source_file',
    'unique_id': 'unique_id',
    # Enhancement tracking columns
    'enhancement_status': 'enhancement_status',  # NEW: unenhanced, enhanced, conflict
    'original_sources': 'original_sources',      # NEW: JSON list of source files
    'confidence_score': 'confidence_score'       # NEW: Enhancement match confidence
}

# Common column name variations found in different bank/credit card exports
# Enhanced with vendor file mappings and transaction type support
COLUMN_MAPPINGS = {
    # Date variations - all map to 'transaction_date'
    'transaction_date': ['date', 'Date', 'transaction_date', 'trans_date', 'posting_date', 'record_date', 'Transaction Date', 'order_date'],
    
    # Payee/Description variations - primary payee field
    'payee_name': ['payee', 'payee_name', 'merchant', 'description', 'Description', 'payee/description', 'Payee', 'Merchant Name', 'vendor'],
    
    # Amount variations (single column with +/-)
    'amount': ['amount', 'Amount', 'transaction_amount', 'trans_amount', 'net_amount', 'total', 'Total', 'order_total'],
    
    # Debit/Credit separate columns
    'debit': ['debit', 'Debit', 'withdrawal', 'Withdrawal', 'debit_amount', 'out'],
    'credit': ['credit', 'Credit', 'deposit', 'Deposit', 'credit_amount', 'in'],
    
    # Description/memo variations - secondary description field
    'description': ['memo', 'Memo', 'notes', 'Notes', 'reference', 'Reference', 'transaction_description'],
    
    # NEW: Details variations - detailed purchase information
    'details': ['details', 'Details', 'item_description', 'product_name', 'items', 'purchase_details', 'line_items'],
    
    # NEW: Transaction type variations
    'transaction_type': ['transaction_type', 'type', 'Type', 'trans_type', 'payment_method', 'category_type'],
    
    # Category variations
    'category': ['category', 'Category', 'expense_category', 'item_category', 'product_category'],
    
    # Account variations
    'account_name': ['account', 'Account', 'account_name', 'Account Name', 'account_number', 'card_name']
}

# Required columns that must be present after normalization
REQUIRED_COLUMNS = ['transaction_date', 'payee_name', 'amount']

# Optional columns that will be added if missing
# Enhanced with new universal schema columns
OPTIONAL_COLUMNS = {
    'description': '',
    'details': '',                    # NEW: Detailed transaction information
    'transaction_type': 'unknown',    # NEW: Transaction type
    'category': 'Uncategorized',
    'subcategory': '',
    'account_name': 'Unknown',
    'source_file': '',
    'unique_id': '',
    # Enhancement tracking columns with defaults
    'enhancement_status': 'unenhanced',  # NEW: Start as unenhanced
    'original_sources': '',              # NEW: JSON list of source files
    'confidence_score': 0.0              # NEW: No confidence initially
}

# Data type specifications for each column
# Enhanced with new universal schema columns
COLUMN_DTYPES = {
    'transaction_date': 'datetime64[ns]',
    'payee_name': 'string',
    'amount': 'float64',
    'description': 'string',
    'details': 'string',              # NEW: Detailed transaction information
    'transaction_type': 'string',     # NEW: Transaction type
    'category': 'string',
    'subcategory': 'string',
    'account_name': 'string',
    'source_file': 'string',
    'unique_id': 'string',
    # Enhancement tracking columns
    'enhancement_status': 'string',   # NEW: Enhancement status
    'original_sources': 'string',     # NEW: JSON list of source files  
    'confidence_score': 'float64'     # NEW: Enhancement confidence
}

# Transaction type standardized values
TRANSACTION_TYPES = {
    'purchase': 'Purchase from vendor',
    'payment': 'Payment to credit card/loan',
    'transfer': 'Transfer between accounts',
    'deposit': 'Income/refund deposit',
    'fee': 'Bank/credit card fee',
    'withdrawal': 'ATM/cash withdrawal',
    'credit': 'Return/cashback/reward',
    'unknown': 'Unknown transaction type'
}

# Enhancement status values
ENHANCEMENT_STATUS = {
    'unenhanced': 'No vendor details available',
    'enhanced': 'Successfully enhanced with vendor details',
    'conflict': 'Multiple potential matches found',
    'reviewed': 'Human reviewed and approved'
}