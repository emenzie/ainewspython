#!/usr/bin/env python3
"""
Database initialization script for AI News Aggregator
Run this script to set up the database tables and populate with default news sources
"""

import os
import sys
from app import app, init_database

def main():
    """Initialize the database"""
    print("Initializing database...")
    
    with app.app_context():
        try:
            init_database()
            print("✅ Database initialized successfully!")
            print("✅ Default news sources have been added")
            
            # Print some stats
            from models import NewsSource, CachedArticle
            source_count = NewsSource.query.count()
            article_count = CachedArticle.query.count()
            
            print(f"📊 Database stats:")
            print(f"   - News sources: {source_count}")
            print(f"   - Cached articles: {article_count}")
            
        except Exception as e:
            print(f"❌ Error initializing database: {e}")
            sys.exit(1)

if __name__ == '__main__':
    main() 