"""
Category and subcategory definitions for transaction classification

File: config/categories.py
Path: financial_deduplicator/config/categories.py

This configuration module defines the two-level category hierarchy used for
classifying financial transactions, including keywords for automatic categorization.
"""

# Two-level category hierarchy
CATEGORIES = {
    'Income': {
        'subcategories': ['Salary', 'Freelance', 'Investment Returns', 'Rental Income', 'Other Income'],
        'keywords': ['salary', 'payroll', 'dividend', 'interest', 'rent received', 'freelance']
    },
    
    'Housing': {
        'subcategories': ['Rent/Mortgage', 'Utilities', 'Property Tax', 'Home Insurance', 'Maintenance', 'HOA Fees'],
        'keywords': ['mortgage', 'rent', 'electric', 'gas', 'water', 'internet', 'cable', 'property tax', 'homeowners insurance']
    },
    
    'Transportation': {
        'subcategories': ['Gas', 'Car Payment', 'Car Insurance', 'Public Transit', 'Rideshare', 'Maintenance'],
        'keywords': ['gas', 'fuel', 'car payment', 'auto insurance', 'uber', 'lyft', 'bus', 'train', 'parking']
    },
    
    'Food': {
        'subcategories': ['Groceries', 'Restaurants', 'Fast Food', 'Coffee/Drinks', 'Delivery'],
        'keywords': ['grocery', 'restaurant', 'mcdonalds', 'starbucks', 'doordash', 'uber eats', 'grubhub']
    },
    
    'Healthcare': {
        'subcategories': ['Medical', 'Dental', 'Vision', 'Pharmacy', 'Health Insurance'],
        'keywords': ['doctor', 'hospital', 'pharmacy', 'dental', 'vision', 'health insurance', 'medical']
    },
    
    'Entertainment': {
        'subcategories': ['Streaming', 'Movies', 'Games', 'Books', 'Sports', 'Hobbies'],
        'keywords': ['netflix', 'spotify', 'movie', 'game', 'book', 'amazon prime', 'hulu']
    },
    
    'Shopping': {
        'subcategories': ['Clothing', 'Electronics', 'Home Goods', 'Personal Care', 'General'],
        'keywords': ['amazon', 'target', 'walmart', 'best buy', 'clothing', 'electronics']
    },
    
    'Financial': {
        'subcategories': ['Credit Card Payment', 'Bank Transfer', 'Investment', 'Loan Payment', 'Fees'],
        'keywords': ['credit card payment', 'transfer', 'investment', 'loan', 'fee', 'interest charge']
    },
    
    'Education': {
        'subcategories': ['Tuition', 'Books', 'Supplies', 'Online Courses'],
        'keywords': ['tuition', 'school', 'education', 'books', 'course']
    },
    
    'Travel': {
        'subcategories': ['Flights', 'Hotels', 'Car Rental', 'Meals', 'Activities'],
        'keywords': ['airline', 'hotel', 'rental car', 'travel', 'vacation']
    },
    
    'Uncategorized': {
        'subcategories': ['Unknown', 'Other'],
        'keywords': []
    }
}

# Special category for credit card payments to avoid double-counting
CREDIT_CARD_PAYMENT_IDENTIFIERS = [
    'credit card payment',
    'cc payment',
    'autopay',
    'online payment',
    'payment thank you'
]

# Get all categories as a flat list
def get_all_categories():
    """Return list of all category names"""
    return list(CATEGORIES.keys())

# Get subcategories for a specific category
def get_subcategories(category):
    """Return list of subcategories for given category"""
    return CATEGORIES.get(category, {}).get('subcategories', [])

# Get keywords for a specific category
def get_category_keywords(category):
    """Return list of keywords for given category"""
    return CATEGORIES.get(category, {}).get('keywords', [])

# Validate category and subcategory combination
def is_valid_category_combination(category, subcategory):
    """Check if category/subcategory combination is valid"""
    if category not in CATEGORIES:
        return False
    if subcategory and subcategory not in CATEGORIES[category]['subcategories']:
        return False
    return True