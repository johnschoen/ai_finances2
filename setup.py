from setuptools import setup, find_packages

setup(
    name="financial_deduplicator",
    version="0.1.0",
    description="AI-assisted financial transaction deduplication and consolidation tool",
    author="Your Name",
    author_email="your.email@example.com",
    packages=find_packages(),
    python_requires=">=3.8",
    install_requires=[
        "pandas>=1.5.0",
        "streamlit>=1.28.0",
        "python-dotenv>=1.0.0",
        "openai>=1.0.0",
        "anthropic>=0.7.0",
        "fuzzywuzzy>=0.18.0",
        "python-levenshtein>=0.20.0",
        "chardet>=5.0.0",
        "pytest>=7.0.0",
        "pytest-cov>=4.0.0",
    ],
    extras_require={
        "dev": [
            "black>=23.0.0",
            "flake8>=6.0.0",
            "mypy>=1.0.0",
        ]
    },
    entry_points={
        "console_scripts": [
            "financial-dedup=streamlit_app:main",
        ],
    },
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: End Users/Desktop",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
    ],
)