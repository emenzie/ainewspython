#!/usr/bin/env python3
"""
Debug live article fetching to find CNBC sources
"""

import os
import sys
import feedparser
import requests
from urllib.parse import urlparse

# Add the current directory to Python path to import our models
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from models import NewsSource

def check_feed_for_cnbc(feed_url, source_name):
    """Check a single feed for CNBC content"""
    print(f"Checking {source_name}: {feed_url}")
    
    try:
        # Fetch the feed
        response = requests.get(feed_url, timeout=10)
        if response.status_code != 200:
            print(f"  ERROR: HTTP {response.status_code}")
            return []
        
        # Parse the feed
        feed = feedparser.parse(response.content)
        
        if not feed.entries:
            print(f"  No entries found")
            return []
        
        cnbc_articles = []
        
        # Check each article
        for entry in feed.entries[:10]:  # Check first 10 articles
            title = entry.get('title', '')
            link = entry.get('link', '')
            source = entry.get('source', {}).get('title', source_name)
            
            # Check for CNBC indicators
            is_cnbc = False
            cnbc_reason = ""
            
            if 'cnbc' in title.lower():
                is_cnbc = True
                cnbc_reason = "CNBC in title"
            elif 'cnbc' in link.lower():
                is_cnbc = True
                cnbc_reason = "CNBC in link"
            elif 'cnbc' in source.lower():
                is_cnbc = True
                cnbc_reason = "CNBC in source"
            
            if is_cnbc:
                cnbc_articles.append({
                    'title': title,
                    'link': link,
                    'source': source,
                    'reason': cnbc_reason
                })
                print(f"  FOUND CNBC: {title[:60]}...")
                print(f"    Reason: {cnbc_reason}")
                print(f"    Link: {link[:80]}...")
        
        if not cnbc_articles:
            print(f"  No CNBC content found")
        
        return cnbc_articles
        
    except Exception as e:
        print(f"  ERROR: {e}")
        return []

def debug_all_feeds():
    """Check all active feeds for CNBC content"""
    with app.app_context():
        print("DEBUGGING ALL FEEDS FOR CNBC CONTENT")
        print("=" * 80)
        
        # Get all active sources
        sources = NewsSource.query.filter_by(is_active=True).all()
        
        all_cnbc_articles = []
        
        for source in sources:
            cnbc_articles = check_feed_for_cnbc(source.url, source.name)
            all_cnbc_articles.extend(cnbc_articles)
            print()
        
        print("=" * 80)
        print(f"SUMMARY: Found {len(all_cnbc_articles)} CNBC articles across all feeds")
        
        if all_cnbc_articles:
            print("\nALL CNBC ARTICLES FOUND:")
            print("-" * 60)
            for i, article in enumerate(all_cnbc_articles, 1):
                print(f"{i}. {article['title']}")
                print(f"   Source: {article['source']}")
                print(f"   Reason: {article['reason']}")
                print(f"   Link: {article['link']}")
                print()
        
        return all_cnbc_articles

if __name__ == "__main__":
    print("LIVE FEED CNBC DEBUG")
    print("=" * 80)
    
    try:
        cnbc_articles = debug_all_feeds()
        
        if cnbc_articles:
            print(f"FOUND {len(cnbc_articles)} CNBC ARTICLES IN LIVE FEEDS!")
            print("These are the articles that are bypassing our blocking.")
        else:
            print("NO CNBC ARTICLES FOUND IN LIVE FEEDS")
            print("The CNBC articles you're seeing might be from cache or another source.")
        
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc() 