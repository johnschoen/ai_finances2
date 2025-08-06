"""
Create sample CSV files for testing various bank/credit card formats
"""

import os
import pandas as pd
from pathlib import Path

def create_sample_files():
    """Create sample CSV files for testing"""
    
    # Create test_data directory if it doesn't exist
    test_data_dir = Path(__file__).parent
    test_data_dir.mkdir(exist_ok=True)
    
    # Sample 1: Standard bank format
    bank_data = pd.DataFrame({
        'Date': ['2024-01-15', '2024-01-16', '2024-01-17', '2024-01-18', '2024-01-19'],
        'Description': ['Grocery Store', 'Salary Deposit', 'Gas Station', 'ATT Mobile', 'AT&T Wireless'],
        'Amount': ['-45.67', '2500.00', '-32.18', '-85.50', '-85.50'],
        'Account': ['Checking', 'Checking', 'Credit Card', 'Credit Card', 'Checking']
    })
    bank_data.to_csv(test_data_dir / 'sample_bank.csv', index=False)
    
    # Sample 2: Credit card format with different column names
    cc_data = pd.DataFrame({
        'Transaction Date': ['01/15/2024', '01/16/2024', '01/17/2024'],
        'Merchant Name': ['Amazon.com', 'Walmart Supercenter', 'Shell Gas Station'],  
        'transaction_amount': [-89.99, -156.78, -45.23],
        'reference': ['Online Purchase - Electronics', 'In-store Purchase', 'Fuel Purchase'],
        'Category': ['Shopping', 'Groceries', 'Gas']
    })
    cc_data.to_csv(test_data_dir / 'sample_credit_card.csv', index=False)
    
    # Sample 3: Debit/Credit separate columns format
    debit_credit_data = pd.DataFrame({
        'trans_date': ['2024-01-15', '2024-01-16', '2024-01-17', '2024-01-18'],
        'payee/description': ['Electric Company', 'Paycheck Direct Deposit', 'Coffee Shop', 'ATM Withdrawal'],
        'debit': [120.50, '', 4.75, 60.00],
        'credit': ['', 3200.00, '', ''],
        'memo': ['Monthly electric bill', 'Salary deposit', 'Morning coffee', 'Cash withdrawal'],
        'Account Name': ['Checking', 'Checking', 'Checking', 'Checking']
    })
    debit_credit_data.to_csv(test_data_dir / 'sample_debit_credit.csv', index=False)
    
    # Sample 4: Unusual format (testing fuzzy matching)
    unusual_data = pd.DataFrame({
        'posting_date': ['2024/01/15', '2024/01/16'],
        'merchant': ['Starbucks #1234', 'Target Store'],
        'net_amount': [-5.95, -67.89],
        'notes': ['Coffee purchase', 'Household items'],
        'acct': ['Credit Card', 'Credit Card']
    })
    unusual_data.to_csv(test_data_dir / 'sample_unusual_format.csv', index=False)
    
    # Sample 5: Potential duplicates for testing deduplication later
    duplicates_data = pd.DataFrame({
        'Date': ['2024-01-15', '2024-01-15', '2024-01-16', '2024-01-16', '2024-01-17'],
        'Description': ['ATT Mobile', 'AT&T Wireless Payment', 'Grocery Store Inc', 'GROCERY STORE', 'Shell Gas'],
        'Amount': ['-85.50', '-85.50', '-45.67', '-45.67', '-32.18'],
        'Account': ['Credit Card', 'Checking', 'Credit Card', 'Checking', 'Credit Card']
    })
    duplicates_data.to_csv(test_data_dir / 'sample_with_duplicates.csv', index=False)
    
    print(f"Created sample files in: {test_data_dir}")
    print("Files created:")
    for file in test_data_dir.glob('*.csv'):
        print(f"  - {file.name}")

if __name__ == "__main__":
    create_sample_files()