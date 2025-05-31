#!/usr/bin/env python3
"""
Clear and reinitialize database with new expanded sources
"""

import os
import sys
from app import app, db
from models import NewsSource, CachedArticle

def main():
    """Clear and reinitialize the database"""
    print("Clearing and reinitializing database...")
    
    with app.app_context():
        try:
            # Drop all tables and recreate
            db.drop_all()
            db.create_all()
            
            # Add the new expanded sources
            from app import DEFAULT_NEWS_SOURCES
            
            for category, sources in DEFAULT_NEWS_SOURCES.items():
                for name, url in sources:
                    source = NewsSource(name=name, url=url, category=category)
                    db.session.add(source)
            
            db.session.commit()
            
            print("✅ Database cleared and reinitialized successfully!")
            print("✅ New expanded news sources have been added")
            
            # Print some stats
            source_count = NewsSource.query.count()
            article_count = CachedArticle.query.count()
            
            print(f"📊 Database stats:")
            print(f"   - News sources: {source_count}")
            print(f"   - Cached articles: {article_count}")
            
            # Show sources by category
            print("\n📰 Sources by category:")
            for category in ['breaking', 'tech_media', 'research_labs', 'ai_community', 'business_funding', 'newsletters_blogs']:
                sources = NewsSource.query.filter_by(category=category).all()
                print(f"\n{category.upper().replace('_', ' ')} ({len(sources)} sources):")
                for source in sources:
                    print(f"  - {source.name}")
            
        except Exception as e:
            print(f"❌ Error clearing and reinitializing database: {e}")
            sys.exit(1)

if __name__ == '__main__':
    main() 