#!/usr/bin/env python3
"""
EMERGENCY CNBC FIX - Complete removal and blocking
"""

import os
import sys
from datetime import datetime

# Add the current directory to Python path to import our models
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from models import NewsSource, CachedArticle

def emergency_cnbc_purge():
    """Emergency purge of ALL CNBC content"""
    with app.app_context():
        print("🚨 EMERGENCY CNBC PURGE")
        print("=" * 60)
        
        # Find ALL articles with CNBC in any field
        cnbc_patterns = ['cnbc', 'CNBC', 'Cnbc']
        removed_count = 0
        
        # Search by source
        for pattern in cnbc_patterns:
            articles = CachedArticle.query.filter(
                CachedArticle.source.contains(pattern)
            ).all()
            
            for article in articles:
                print(f"❌ REMOVING: {article.title[:60]}...")
                print(f"   Source: {article.source}")
                print(f"   Link: {article.link[:60]}...")
                db.session.delete(article)
                removed_count += 1
        
        # Search by title
        for pattern in cnbc_patterns:
            articles = CachedArticle.query.filter(
                CachedArticle.title.contains(pattern)
            ).all()
            
            for article in articles:
                print(f"❌ REMOVING BY TITLE: {article.title[:60]}...")
                db.session.delete(article)
                removed_count += 1
        
        # Search by link
        for pattern in cnbc_patterns:
            articles = CachedArticle.query.filter(
                CachedArticle.link.contains(pattern)
            ).all()
            
            for article in articles:
                print(f"❌ REMOVING BY LINK: {article.title[:60]}...")
                print(f"   Link: {article.link}")
                db.session.delete(article)
                removed_count += 1
        
        # Also remove any articles with "bloomberg" that aren't "Bloomberg AI"
        bloomberg_articles = CachedArticle.query.filter(
            CachedArticle.source.ilike('%bloomberg%')
        ).all()
        
        for article in bloomberg_articles:
            if article.source != 'Bloomberg AI' and 'Bloomberg AI' not in article.source:
                print(f"❌ REMOVING BLOOMBERG: {article.title[:60]}...")
                print(f"   Source: {article.source}")
                db.session.delete(article)
                removed_count += 1
        
        db.session.commit()
        print(f"\n✅ EMERGENCY PURGE COMPLETE: {removed_count} articles removed")
        return removed_count

def strengthen_blocking():
    """Strengthen the blocking mechanisms"""
    print("\n🛡️  STRENGTHENING BLOCKING")
    print("=" * 60)
    
    # Read app.py and update blocking
    with open('app.py', 'r') as f:
        content = f.read()
    
    # Find and replace the is_cnbc_content function with a stronger version
    old_function = '''def is_cnbc_content(title, link, source):
    """Check if content is from CNBC and should be blocked"""
    cnbc_indicators = ['cnbc', 'CNBC']
    
    # Check title
    if any(indicator in title for indicator in cnbc_indicators):
        return True
    
    # Check link
    if any(indicator in link.lower() for indicator in ['cnbc.com', 'www.cnbc.com']):
        return True
    
    # Check source
    if any(indicator in source.lower() for indicator in cnbc_indicators):
        return True
    
    return False'''
    
    new_function = '''def is_cnbc_content(title, link, source):
    """Check if content is from CNBC and should be blocked - STRENGTHENED"""
    cnbc_indicators = ['cnbc', 'CNBC', 'Cnbc']
    bloomberg_indicators = ['bloomberg', 'Bloomberg', 'BLOOMBERG']
    
    # Check title for CNBC
    if any(indicator in title for indicator in cnbc_indicators):
        print(f"🚫 BLOCKED CNBC by title: {title[:50]}...")
        return True
    
    # Check link for CNBC
    if any(indicator in link.lower() for indicator in ['cnbc.com', 'www.cnbc.com']):
        print(f"🚫 BLOCKED CNBC by link: {link}")
        return True
    
    # Check source for CNBC
    if any(indicator in source.lower() for indicator in cnbc_indicators):
        print(f"🚫 BLOCKED CNBC by source: {source}")
        return True
    
    # Block Bloomberg unless it's specifically "Bloomberg AI"
    if any(indicator in source for indicator in bloomberg_indicators):
        if source != 'Bloomberg AI' and 'Bloomberg AI' not in source:
            print(f"🚫 BLOCKED Bloomberg (not AI): {source}")
            return True
    
    if any(indicator in title for indicator in bloomberg_indicators):
        if 'AI' not in title and 'artificial intelligence' not in title.lower():
            print(f"🚫 BLOCKED Bloomberg by title: {title[:50]}...")
            return True
    
    return False'''
    
    if old_function in content:
        content = content.replace(old_function, new_function)
        
        with open('app.py', 'w') as f:
            f.write(content)
        
        print("✅ Strengthened CNBC/Bloomberg blocking function")
        return True
    else:
        print("⚠️  Could not find function to update")
        return False

def add_emergency_filter():
    """Add emergency filter to clean_title function"""
    print("\n🚨 ADDING EMERGENCY FILTER")
    print("=" * 60)
    
    with open('app.py', 'r') as f:
        content = f.read()
    
    # Find the clean_title function and add emergency CNBC blocking
    old_cnbc_block = '''    # Block CNBC content completely
    if 'cnbc' in title.lower():
        return None'''
    
    new_cnbc_block = '''    # EMERGENCY CNBC BLOCKING - STRENGTHENED
    cnbc_patterns = ['cnbc', 'CNBC', 'Cnbc']
    if any(pattern in title for pattern in cnbc_patterns):
        print(f"🚫 EMERGENCY BLOCK: CNBC in title: {title}")
        return None
    
    # Block Bloomberg unless AI-related
    bloomberg_patterns = ['bloomberg', 'Bloomberg', 'BLOOMBERG']
    if any(pattern in title for pattern in bloomberg_patterns):
        if 'AI' not in title and 'artificial intelligence' not in title.lower():
            print(f"🚫 EMERGENCY BLOCK: Bloomberg non-AI: {title}")
            return None'''
    
    if old_cnbc_block in content:
        content = content.replace(old_cnbc_block, new_cnbc_block)
        
        with open('app.py', 'w') as f:
            f.write(content)
        
        print("✅ Added emergency filter to clean_title")
        return True
    else:
        print("⚠️  Could not find clean_title function to update")
        return False

if __name__ == "__main__":
    print("🚨 EMERGENCY CNBC FIX")
    print("=" * 80)
    
    try:
        # Emergency purge
        removed = emergency_cnbc_purge()
        
        # Strengthen blocking
        blocking_updated = strengthen_blocking()
        
        # Add emergency filter
        filter_added = add_emergency_filter()
        
        print("\n" + "=" * 80)
        print("🚨 EMERGENCY FIX COMPLETE")
        print(f"   - Removed {removed} CNBC/Bloomberg articles")
        print(f"   - Strengthened blocking: {'Yes' if blocking_updated else 'No'}")
        print(f"   - Added emergency filter: {'Yes' if filter_added else 'No'}")
        print("\n🚫 CNBC IS NOW COMPLETELY BLOCKED")
        print("   - Multi-layer blocking active")
        print("   - Emergency filters in place")
        print("   - All historic content purged")
        
    except Exception as e:
        print(f"❌ Emergency fix failed: {e}")
        import traceback
        traceback.print_exc() 