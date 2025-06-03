#!/usr/bin/env python3
"""
Check active news sources in database - FIXED VERSION
"""

import os
import sys

# Add the current directory to Python path to import our models
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Import from the main app
from app import app, db
from models import NewsSource, CachedArticle

def check_sources():
    """Check all news sources in database"""
    with app.app_context():
        print("CHECKING NEWS SOURCES")
        print("=" * 60)
        
        # Get all sources
        all_sources = NewsSource.query.all()
        active_sources = NewsSource.query.filter_by(is_active=True).all()
        
        print(f"TOTAL SOURCES: {len(all_sources)}")
        print(f"ACTIVE SOURCES: {len(active_sources)}")
        print()
        
        print("ACTIVE SOURCES:")
        print("-" * 40)
        for source in active_sources:
            print(f"ACTIVE: {source.name}")
            print(f"  URL: {source.url}")
            print(f"  Category: {source.category}")
            if 'cnbc' in source.name.lower() or 'cnbc' in source.url.lower():
                print(f"  *** CNBC SOURCE FOUND! ***")
            print()
        
        print("INACTIVE SOURCES:")
        print("-" * 40)
        inactive_sources = NewsSource.query.filter_by(is_active=False).all()
        for source in inactive_sources:
            print(f"INACTIVE: {source.name}")
            print(f"  URL: {source.url}")
            print(f"  Category: {source.category}")
            if 'cnbc' in source.name.lower() or 'cnbc' in source.url.lower():
                print(f"  *** CNBC SOURCE FOUND! ***")
            print()
        
        # Check for CNBC specifically
        cnbc_sources = NewsSource.query.filter(
            (NewsSource.name.ilike('%cnbc%')) | 
            (NewsSource.url.ilike('%cnbc%'))
        ).all()
        
        if cnbc_sources:
            print("CNBC SOURCES FOUND:")
            print("-" * 40)
            for source in cnbc_sources:
                status = "ACTIVE" if source.is_active else "INACTIVE"
                print(f"{status}: {source.name} - {source.url}")
        else:
            print("NO CNBC SOURCES FOUND")
        
        return all_sources, cnbc_sources

def deactivate_cnbc_sources():
    """Deactivate any CNBC sources"""
    with app.app_context():
        cnbc_sources = NewsSource.query.filter(
            (NewsSource.name.ilike('%cnbc%')) | 
            (NewsSource.url.ilike('%cnbc%'))
        ).all()
        
        if cnbc_sources:
            print(f"DEACTIVATING {len(cnbc_sources)} CNBC SOURCES:")
            for source in cnbc_sources:
                print(f"  Deactivating: {source.name}")
                source.is_active = False
            
            db.session.commit()
            print("CNBC SOURCES DEACTIVATED")
            return len(cnbc_sources)
        else:
            print("NO CNBC SOURCES TO DEACTIVATE")
            return 0

def delete_cnbc_sources():
    """Completely delete CNBC sources"""
    with app.app_context():
        cnbc_sources = NewsSource.query.filter(
            (NewsSource.name.ilike('%cnbc%')) | 
            (NewsSource.url.ilike('%cnbc%'))
        ).all()
        
        if cnbc_sources:
            print(f"DELETING {len(cnbc_sources)} CNBC SOURCES:")
            for source in cnbc_sources:
                print(f"  Deleting: {source.name}")
                db.session.delete(source)
            
            db.session.commit()
            print("CNBC SOURCES DELETED")
            return len(cnbc_sources)
        else:
            print("NO CNBC SOURCES TO DELETE")
            return 0

if __name__ == "__main__":
    print("NEWS SOURCES CHECK - FIXED VERSION")
    print("=" * 80)
    
    try:
        all_sources, cnbc_sources = check_sources()
        
        if cnbc_sources:
            print(f"\nFOUND {len(cnbc_sources)} CNBC SOURCES!")
            print("DEACTIVATING AND DELETING THEM...")
            deactivated = deactivate_cnbc_sources()
            deleted = delete_cnbc_sources()
            print(f"DEACTIVATED: {deactivated}, DELETED: {deleted}")
        else:
            print("\nNO CNBC SOURCES FOUND - GOOD!")
        
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc() 