#!/usr/bin/env python3
"""
Automated news fetching script for Heroku Scheduler
Fetches news from RSS feeds and caches in database
Runs every 2 hours for news sites, 12 hours for blogs
"""

import os
import sys
import time
import random
from datetime import datetime, timedelta
from app import app, get_news_sources_from_db, fetch_feed, save_articles_to_db, get_article_hash
from models import db, NewsSource, CachedArticle
import concurrent.futures

# Configuration for cost optimization
MAX_WORKERS = 3  # Reduced concurrency to avoid rate limiting
DELAY_BETWEEN_REQUESTS = 3  # Longer delay between requests
MAX_ARTICLES_PER_SOURCE = 8  # More articles per fetch since we fetch less frequently

# Source categories and their fetch frequencies
FREQUENT_SOURCES = ['tech_media']  # Every 1 hour
BLOG_SOURCES = ['research_labs', 'ai_community', 'business_funding', 'newsletters_blogs']  # Every 12 hours

def add_random_delay():
    """Add random delay to appear more human-like"""
    delay = random.uniform(2, 6)  # Random delay between 2-6 seconds
    time.sleep(delay)

def should_fetch_category(category, last_fetch_time):
    """Determine if a category should be fetched based on schedule"""
    if not last_fetch_time:
        return True
    
    now = datetime.utcnow()
    time_diff = now - last_fetch_time
    
    if category in FREQUENT_SOURCES:
        # Fetch every 1 hour for news sites
        return time_diff >= timedelta(hours=1)
    elif category in BLOG_SOURCES:
        # Fetch every 12 hours for blogs
        return time_diff >= timedelta(hours=12)
    
    return False

def get_last_fetch_time(category):
    """Get the last fetch time for a category from database"""
    try:
        latest_article = CachedArticle.query.filter_by(category=category)\
                                          .order_by(CachedArticle.created_at.desc())\
                                          .first()
        return latest_article.created_at if latest_article else None
    except:
        return None

def fetch_with_stealth(url, category):
    """Fetch feed with stealth techniques to avoid detection"""
    try:
        # Add random delay before each request
        add_random_delay()
        
        # Rotate user agents to appear more natural
        user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:89.0) Gecko/20100101 Firefox/89.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:89.0) Gecko/20100101 Firefox/89.0'
        ]
        
        # Use the existing fetch_feed function but with stealth headers
        import requests
        from urllib.parse import urlparse
        import feedparser
        
        # Respect rate limiting with longer delays
        time.sleep(DELAY_BETWEEN_REQUESTS)
        
        headers = {
            'User-Agent': random.choice(user_agents),
            'Accept': 'application/rss+xml, application/xml, text/xml, */*',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }
        
        response = requests.get(url, timeout=15, headers=headers)
        
        # Handle Hacker News API (JSON format)
        if 'hn.algolia.com' in url:
            data = response.json()
            articles = []
            for hit in data.get('hits', [])[:MAX_ARTICLES_PER_SOURCE]:
                title = hit.get('title', '')
                link = hit.get('url', f"https://news.ycombinator.com/item?id={hit.get('objectID', '')}")
                
                if title:
                    from app import is_ai_related, clean_title, get_time_ago
                    if is_ai_related(title, hit.get('story_text', '')):
                        cleaned_title = clean_title(title)
                        if cleaned_title:  # Skip if COVID filtered or None
                            article = {
                                'title': cleaned_title,
                                'link': link,
                                'published': get_time_ago(hit.get('created_at', '')),
                                'source': 'Hacker News',
                                'category': category,
                                'timestamp': hit.get('created_at', None)
                            }
                            articles.append(article)
            return articles
        
        # Handle regular RSS feeds
        feed = feedparser.parse(response.content)
        articles = []
        
        # Enhanced source mapping to match app.py
        source_map = {
            'techcrunch.com': 'TechCrunch',
            'theverge.com': 'The Verge',
            'arstechnica.com': 'Ars Technica',
            'venturebeat.com': 'VentureBeat',
            'zdnet.com': 'ZDNet',
            'wired.com': 'Wired',
            'reddit.com': 'Reddit',
            'openai.com': 'OpenAI',
            'huggingface.co': 'Hugging Face',
            'ai.meta.com': 'Meta AI',
            'stability.ai': 'Stability AI',
            'mistral.ai': 'Mistral AI',
            'arxiv.org': 'arXiv',
            'technologyreview.com': 'MIT Tech Review',
            'bensbites.co': 'Ben\'s Bites',
            'tldr.tech': 'TLDR AI',
            'therundown.ai': 'The Rundown',
            'latent.space': 'Latent Space',
            'aibusiness.com': 'AI Business',
            'theresanaiforthat.com': 'There\'s An AI',
            'news.ycombinator.com': 'Hacker News',
            # New sources
            'ai.googleblog.com': 'Google AI',
            'anthropic.com': 'Anthropic',
            'deepmind.com': 'DeepMind',
            'reuters.com': 'Reuters',
            'fastcompany.com': 'Fast Company',
            'forbes.com': 'Forbes',
            'medium.com': 'Medium',
            'paperswithcode.com': 'Papers with Code',
            'producthunt.com': 'Product Hunt',
            'a16z.com': 'Andreessen Horowitz',
            'notboring.co': 'Not Boring',
            'jack-clark.net': 'Import AI',
            'aisnakeoil.substack.com': 'AI Snake Oil',
            'artificialignorance.net': 'Artificial Ignorance',
            'allenai.org': 'Allen Institute for AI',
            'axios.com': 'Axios',
            'theregister.com': 'The Register',
            'siliconangle.com': 'SiliconANGLE',
            'the-decoder.com': 'The Decoder',
            'distill.pub': 'Distill',
            'towardsdatascience.com': 'Towards Data Science',
            'lesswrong.com': 'LessWrong',
            'wandb.ai': 'Weights & Biases'
        }
        
        for entry in feed.entries[:MAX_ARTICLES_PER_SOURCE]:
            title = entry.title
            link = entry.link
            
            from app import is_ai_related, clean_title, get_time_ago
            if is_ai_related(title, getattr(entry, 'summary', '')):
                cleaned_title = clean_title(title)
                if cleaned_title:  # Skip if COVID filtered or None
                    domain = urlparse(link).netloc.replace('www.', '')
                    source = source_map.get(domain, domain.split('.')[0].title())
                    
                    article = {
                        'title': cleaned_title,
                        'link': link,
                        'published': get_time_ago(getattr(entry, 'published_parsed', None)),
                        'source': source,
                        'category': category,
                        'timestamp': getattr(entry, 'published_parsed', None)
                    }
                    articles.append(article)
        
        return articles
        
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return []

def save_articles_to_database(articles_by_category):
    """Save fetched articles to database with deduplication"""
    try:
        # Clear old cached articles (older than 48 hours to save space)
        cutoff_time = datetime.utcnow() - timedelta(hours=48)
        deleted_count = CachedArticle.query.filter(CachedArticle.created_at < cutoff_time).delete()
        print(f"Cleaned up {deleted_count} old articles")
        
        total_new_articles = 0
        
        for category, articles in articles_by_category.items():
            for article in articles:
                article_hash = get_article_hash(article['title'], article['link'])
                
                # Check if article already exists
                existing = CachedArticle.query.filter_by(article_hash=article_hash).first()
                if not existing:
                    cached_article = CachedArticle(
                        title=article['title'],
                        link=article['link'],
                        source=article['source'],
                        category=category,
                        published=article.get('published', ''),
                        article_hash=article_hash
                    )
                    db.session.add(cached_article)
                    total_new_articles += 1
        
        db.session.commit()
        print(f"Saved {total_new_articles} new articles to database")
        
        return total_new_articles
        
    except Exception as e:
        print(f"Error saving articles to database: {e}")
        db.session.rollback()
        return 0

def update_last_fetch_timestamp():
    """Update a timestamp record for when the scheduler last ran"""
    try:
        # Store the last fetch time in a special record
        timestamp_record = CachedArticle.query.filter_by(
            title='__SCHEDULER_TIMESTAMP__',
            category='system'
        ).first()
        
        if timestamp_record:
            timestamp_record.created_at = datetime.utcnow()
        else:
            timestamp_record = CachedArticle(
                title='__SCHEDULER_TIMESTAMP__',
                link='system://scheduler',
                source='SYSTEM',
                category='system',
                published='',
                article_hash='scheduler_timestamp'
            )
            db.session.add(timestamp_record)
        
        db.session.commit()
        print(f"Updated scheduler timestamp: {datetime.utcnow()}")
        
    except Exception as e:
        print(f"Error updating timestamp: {e}")
        db.session.rollback()

def main():
    """Main function to fetch news based on schedule"""
    print(f"Starting scheduled news fetch at {datetime.utcnow()}")
    
    with app.app_context():
        try:
            # Get news sources from database
            news_sources = get_news_sources_from_db()
            
            # Determine which categories to fetch
            categories_to_fetch = {}
            
            for category, urls in news_sources.items():
                last_fetch = get_last_fetch_time(category)
                if should_fetch_category(category, last_fetch):
                    categories_to_fetch[category] = urls
                    print(f"Will fetch category: {category} (last fetch: {last_fetch})")
                else:
                    print(f"Skipping category: {category} (last fetch: {last_fetch})")
            
            if not categories_to_fetch:
                print("No categories need fetching at this time")
                return
            
            # Fetch articles with reduced concurrency
            all_articles = {category: [] for category in categories_to_fetch.keys()}
            
            with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
                future_to_info = {}
                
                for category, urls in categories_to_fetch.items():
                    for url in urls:
                        future = executor.submit(fetch_with_stealth, url, category)
                        future_to_info[future] = (category, url)
                
                for future in concurrent.futures.as_completed(future_to_info):
                    category, url = future_to_info[future]
                    try:
                        articles = future.result()
                        all_articles[category].extend(articles)
                        print(f"Fetched {len(articles)} articles from {url}")
                    except Exception as e:
                        print(f"Error processing {url}: {e}")
            
            # Save articles to database
            total_articles = sum(len(articles) for articles in all_articles.values())
            print(f"Total articles fetched: {total_articles}")
            
            if total_articles > 0:
                new_articles = save_articles_to_database(all_articles)
                print(f"Successfully saved {new_articles} new articles")
            
            # Update timestamp
            update_last_fetch_timestamp()
            
            print(f"Scheduled news fetch completed at {datetime.utcnow()}")
            
        except Exception as e:
            print(f"Error in main fetch process: {e}")
            sys.exit(1)

if __name__ == '__main__':
    main() 