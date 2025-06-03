#!/usr/bin/env python3
"""
Check for CNBC articles in database
"""

import os
import sys

# Add the current directory to Python path to import our models
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from models import NewsSource, CachedArticle

def check_cnbc_articles():
    """Check for CNBC articles"""
    with app.app_context():
        print("CHECKING FOR CNBC ARTICLES")
        print("=" * 50)
        
        # Find ALL articles with CNBC in any field
        cnbc_patterns = ['cnbc', 'CNBC', 'Cnbc']
        found_articles = []
        
        # Search by source
        for pattern in cnbc_patterns:
            articles = CachedArticle.query.filter(
                CachedArticle.source.contains(pattern)
            ).all()
            
            for article in articles:
                found_articles.append({
                    'title': article.title,
                    'source': article.source,
                    'link': article.link,
                    'found_by': f'source contains {pattern}'
                })
        
        # Search by title
        for pattern in cnbc_patterns:
            articles = CachedArticle.query.filter(
                CachedArticle.title.contains(pattern)
            ).all()
            
            for article in articles:
                found_articles.append({
                    'title': article.title,
                    'source': article.source,
                    'link': article.link,
                    'found_by': f'title contains {pattern}'
                })
        
        # Search by link
        for pattern in cnbc_patterns:
            articles = CachedArticle.query.filter(
                CachedArticle.link.contains(pattern)
            ).all()
            
            for article in articles:
                found_articles.append({
                    'title': article.title,
                    'source': article.source,
                    'link': article.link,
                    'found_by': f'link contains {pattern}'
                })
        
        print(f"FOUND {len(found_articles)} CNBC ARTICLES:")
        print("-" * 50)
        
        for i, article in enumerate(found_articles, 1):
            print(f"{i}. TITLE: {article['title'][:80]}")
            print(f"   SOURCE: {article['source']}")
            print(f"   LINK: {article['link'][:80]}")
            print(f"   FOUND BY: {article['found_by']}")
            print()
        
        return found_articles

def remove_cnbc_articles():
    """Remove CNBC articles"""
    with app.app_context():
        print("REMOVING CNBC ARTICLES")
        print("=" * 50)
        
        removed_count = 0
        cnbc_patterns = ['cnbc', 'CNBC', 'Cnbc']
        
        # Remove by source
        for pattern in cnbc_patterns:
            articles = CachedArticle.query.filter(
                CachedArticle.source.contains(pattern)
            ).all()
            
            for article in articles:
                print(f"REMOVING: {article.title[:60]}")
                db.session.delete(article)
                removed_count += 1
        
        # Remove by title
        for pattern in cnbc_patterns:
            articles = CachedArticle.query.filter(
                CachedArticle.title.contains(pattern)
            ).all()
            
            for article in articles:
                print(f"REMOVING BY TITLE: {article.title[:60]}")
                db.session.delete(article)
                removed_count += 1
        
        # Remove by link
        for pattern in cnbc_patterns:
            articles = CachedArticle.query.filter(
                CachedArticle.link.contains(pattern)
            ).all()
            
            for article in articles:
                print(f"REMOVING BY LINK: {article.title[:60]}")
                db.session.delete(article)
                removed_count += 1
        
        db.session.commit()
        print(f"REMOVED {removed_count} CNBC ARTICLES")
        return removed_count

if __name__ == "__main__":
    print("CNBC ARTICLE CHECK")
    print("=" * 60)
    
    try:
        # Check for CNBC articles
        articles = check_cnbc_articles()
        
        if articles:
            print(f"FOUND {len(articles)} CNBC ARTICLES - REMOVING THEM NOW")
            removed = remove_cnbc_articles()
            print(f"SUCCESSFULLY REMOVED {removed} CNBC ARTICLES")
        else:
            print("NO CNBC ARTICLES FOUND IN DATABASE")
        
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc() 