#!/usr/bin/env python3
"""
Update database structure to remove breaking category and redistribute sources
"""

import os
import sys
from app import app, db
from models import NewsSource, CachedArticle

def main():
    """Update the database structure"""
    print("Updating database structure...")
    
    with app.app_context():
        try:
            # Drop all tables and recreate
            db.drop_all()
            db.create_all()
            
            # Add the new redistributed sources
            from app import DEFAULT_NEWS_SOURCES
            
            for category, sources in DEFAULT_NEWS_SOURCES.items():
                for name, url in sources:
                    source = NewsSource(name=name, url=url, category=category)
                    db.session.add(source)
            
            db.session.commit()
            
            print("✅ Database structure updated successfully!")
            print("✅ Sources redistributed across 5 categories")
            
            # Print some stats
            source_count = NewsSource.query.count()
            article_count = CachedArticle.query.count()
            
            print(f"📊 Database stats:")
            print(f"   - News sources: {source_count}")
            print(f"   - Cached articles: {article_count}")
            
            # Show sources by category
            print("\n📰 Sources by category:")
            for category in ['tech_media', 'research_labs', 'ai_community', 'business_funding', 'newsletters_blogs']:
                sources = NewsSource.query.filter_by(category=category).all()
                print(f"\n{category.upper().replace('_', ' ')} ({len(sources)} sources):")
                for source in sources:
                    print(f"  - {source.name}")
            
        except Exception as e:
            print(f"❌ Error updating database structure: {e}")
            sys.exit(1)

if __name__ == '__main__':
    main() 