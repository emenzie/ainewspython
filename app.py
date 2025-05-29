from flask import Flask, render_template, jsonify
import feedparser
import requests
from datetime import datetime, timedelta
from dateutil import parser as date_parser
import re
import json
import hashlib
from urllib.parse import urljoin, urlparse
import concurrent.futures
import threading
import time
import os

app = Flask(__name__)
app.config['TEMPLATES_AUTO_RELOAD'] = True
app.jinja_env.auto_reload = True

# Enhanced caching configuration
CACHE_DURATION = 1800  # 30 minutes instead of 5
CACHE_FILE = 'articles_cache.json'
RATE_LIMIT_DELAY = 2  # 2 seconds between requests to same domain
MAX_ARTICLES_PER_SOURCE = 5  # Reduced from 10 to save bandwidth

NEWS_SOURCES = {
    'breaking': [
        'https://techcrunch.com/tag/artificial-intelligence/feed/',
        'https://www.theverge.com/ai-artificial-intelligence/rss/index.xml',
        'https://feeds.feedburner.com/venturebeat/SZYF',
        'https://bensbites.co/rss.xml',
        'https://tldr.tech/ai/rss',
        'https://www.therundown.ai/rss',
    ],
    'tech_giants': [
        'https://techcrunch.com/feed/',
        'https://www.theverge.com/rss/index.xml',
        'https://feeds.arstechnica.com/arstechnica/index',
        'https://www.zdnet.com/topic/artificial-intelligence/rss.xml',
        'https://ai.meta.com/blog/rss.xml',
        'https://wired.com/feed/category/ai/latest/rss',
    ],
    'startups_funding': [
        'https://techcrunch.com/category/startups/feed/',
        'https://venturebeat.com/category/ai/feed/',
        'https://aibusiness.com/rss.xml',
        'https://theresanaiforthat.com/rss',
    ],
    'research_development': [
        'https://openai.com/blog/rss.xml',
        'https://huggingface.co/blog/feed.xml',
        'https://export.arxiv.org/rss/cs.AI',
        'https://www.technologyreview.com/topic/artificial-intelligence/feed/',
        'https://stability.ai/blog/rss.xml',
        'https://mistral.ai/news/rss',
        'https://latent.space/rss.xml',
    ],
    'ai_community': [
        'https://hn.algolia.com/api/v1/search?query=AI&tags=story&hitsPerPage=10',
        'https://www.reddit.com/r/MachineLearning/.rss',
        'https://www.reddit.com/r/artificial/.rss',
        'https://huggingface.co/spaces/feed',
    ]
}

# Global caching and rate limiting
cached_articles = {}
cache_timestamp = None
domain_last_request = {}
seen_articles = set()  # For deduplication

def load_cache_from_disk():
    """Load cached articles from disk to persist between restarts"""
    global cached_articles, cache_timestamp
    try:
        if os.path.exists(CACHE_FILE):
            with open(CACHE_FILE, 'r') as f:
                data = json.load(f)
                cached_articles = data.get('articles', {})
                cache_timestamp = data.get('timestamp', 0)
                # Check if cache is still valid
                if time.time() - cache_timestamp > CACHE_DURATION:
                    cached_articles = {}
                    cache_timestamp = None
    except Exception as e:
        print(f"Error loading cache: {e}")
        cached_articles = {}
        cache_timestamp = None

def save_cache_to_disk():
    """Save cached articles to disk for persistence"""
    try:
        with open(CACHE_FILE, 'w') as f:
            json.dump({
                'articles': cached_articles,
                'timestamp': cache_timestamp
            }, f)
    except Exception as e:
        print(f"Error saving cache: {e}")

def get_article_hash(title, link):
    """Generate hash for deduplication"""
    content = f"{title.lower().strip()}{link}"
    return hashlib.md5(content.encode()).hexdigest()

def is_duplicate(title, link):
    """Check if article is duplicate based on hash"""
    article_hash = get_article_hash(title, link)
    if article_hash in seen_articles:
        return True
    seen_articles.add(article_hash)
    return False

def respect_rate_limit(url):
    """Implement rate limiting per domain"""
    domain = urlparse(url).netloc
    current_time = time.time()
    
    if domain in domain_last_request:
        time_since_last = current_time - domain_last_request[domain]
        if time_since_last < RATE_LIMIT_DELAY:
            sleep_time = RATE_LIMIT_DELAY - time_since_last
            time.sleep(sleep_time)
    
    domain_last_request[domain] = time.time()

def is_ai_related(title, description=""):
    """Optimized AI keyword detection"""
    ai_keywords = [
        'ai', 'artificial intelligence', 'machine learning', 'ml', 'deep learning',
        'neural network', 'chatgpt', 'gpt', 'llm', 'large language model',
        'openai', 'anthropic', 'claude', 'gemini', 'bard', 'copilot',
        'automation', 'robotics', 'computer vision', 'nlp', 'natural language',
        'algorithm', 'data science', 'predictive', 'autonomous'
    ]
    
    text = f"{title} {description}".lower()
    return any(keyword in text for keyword in ai_keywords)

def clean_title(title):
    """Optimized title cleaning"""
    title = re.sub(r'\s+', ' ', title).strip()
    title = re.sub(r'^(BREAKING:|Breaking:|breaking:)\s*', '', title, flags=re.IGNORECASE)
    return title[:150]  # Truncate long titles to save bandwidth

def get_time_ago(published_date):
    """Optimized time calculation"""
    try:
        if isinstance(published_date, str):
            pub_date = date_parser.parse(published_date)
        else:
            pub_date = datetime(*published_date[:6])
        
        now = datetime.now(pub_date.tzinfo) if pub_date.tzinfo else datetime.now()
        diff = now - pub_date
        
        if diff.days > 0:
            return f"{diff.days}d ago"
        elif diff.seconds > 3600:
            hours = diff.seconds // 3600
            return f"{hours}h ago"
        elif diff.seconds > 60:
            minutes = diff.seconds // 60
            return f"{minutes}m ago"
        else:
            return "now"
    except:
        return ""

def fetch_feed(url):
    """Enhanced feed fetching with rate limiting and deduplication"""
    try:
        # Respect rate limiting
        respect_rate_limit(url)
        
        response = requests.get(url, timeout=8, headers={
            'User-Agent': 'Mozilla/5.0 (compatible; AIReport/1.0)',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'close'  # Don't keep connections open
        })
        
        # Handle Hacker News API (JSON format)
        if 'hn.algolia.com' in url:
            data = response.json()
            articles = []
            for hit in data.get('hits', [])[:MAX_ARTICLES_PER_SOURCE]:
                title = hit.get('title', '')
                link = hit.get('url', f"https://news.ycombinator.com/item?id={hit.get('objectID', '')}")
                
                if title and is_ai_related(title, hit.get('story_text', '')) and not is_duplicate(title, link):
                    article = {
                        'title': clean_title(title),
                        'link': link,
                        'published': get_time_ago(hit.get('created_at', '')),
                        'source': 'HN',
                        'timestamp': hit.get('created_at', None)
                    }
                    articles.append(article)
            return articles
        
        # Handle regular RSS feeds
        feed = feedparser.parse(response.content)
        
        articles = []
        for entry in feed.entries[:MAX_ARTICLES_PER_SOURCE]:
            title = entry.title
            link = entry.link
            
            if is_ai_related(title, getattr(entry, 'summary', '')) and not is_duplicate(title, link):
                source = urlparse(link).netloc.replace('www.', '')
                # Shorten source names for mobile
                source_map = {
                    'techcrunch.com': 'TC',
                    'theverge.com': 'VERGE',
                    'arstechnica.com': 'ARS',
                    'venturebeat.com': 'VB',
                    'zdnet.com': 'ZD',
                    'wired.com': 'WIRED',
                    'reddit.com': 'REDDIT'
                }
                source = source_map.get(source, source[:6].upper())
                
                article = {
                    'title': clean_title(title),
                    'link': link,
                    'published': get_time_ago(getattr(entry, 'published_parsed', None)),
                    'source': source,
                    'timestamp': getattr(entry, 'published_parsed', None)
                }
                articles.append(article)
        
        return articles
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return []

def get_all_articles():
    """Enhanced article aggregation with persistent caching"""
    global cached_articles, cache_timestamp, seen_articles
    
    # Load cache from disk on startup
    if cache_timestamp is None:
        load_cache_from_disk()
    
    # Return cached articles if still valid
    if cache_timestamp and time.time() - cache_timestamp < CACHE_DURATION:
        return cached_articles
    
    # Reset deduplication set for fresh fetch
    seen_articles = set()
    
    all_articles = {category: [] for category in NEWS_SOURCES.keys()}
    
    # Reduced concurrency to be more respectful
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        future_to_category = {}
        
        for category, urls in NEWS_SOURCES.items():
            for url in urls:
                future = executor.submit(fetch_feed, url)
                future_to_category[future] = category
        
        for future in concurrent.futures.as_completed(future_to_category):
            category = future_to_category[future]
            try:
                articles = future.result()
                all_articles[category].extend(articles)
            except Exception as e:
                print(f"Error processing category {category}: {e}")
    
    # Sort and limit articles per category
    for category in all_articles:
        def get_sort_key(article):
            timestamp = article.get('timestamp')
            if timestamp is None:
                return 0
            if isinstance(timestamp, str):
                try:
                    return date_parser.parse(timestamp).timestamp()
                except:
                    return 0
            elif hasattr(timestamp, '__iter__') and len(timestamp) >= 6:
                try:
                    return datetime(*timestamp[:6]).timestamp()
                except:
                    return 0
            return 0
        
        all_articles[category] = sorted(
            all_articles[category],
            key=get_sort_key,
            reverse=True
        )[:8]  # Reduced from 15 to 8 for faster loading
    
    # Cache results
    cached_articles = all_articles
    cache_timestamp = time.time()
    
    # Save to disk for persistence
    save_cache_to_disk()
    
    return all_articles

@app.route('/')
def index():
    articles = get_all_articles()
    current_time = datetime.now().strftime("%a, %b %d, %Y %I:%M %p EDT")
    
    # Optimized breaking news selection
    breaking_news = []
    for category_articles in articles.values():
        breaking_news.extend(category_articles[:2])  # Reduced from 3 to 2
    
    breaking_news = sorted(breaking_news, key=lambda x: x.get('timestamp', 0), reverse=True)[:3]
    
    return render_template('index.html', 
                         articles=articles, 
                         breaking_news=breaking_news,
                         current_time=current_time)

@app.route('/test')
def test():
    return render_template('index.html', 
                         articles={'tech_giants': [], 'ai_community': [], 'startups_funding': [], 'research_development': []}, 
                         breaking_news=[],
                         current_time="TEST TIME")

@app.route('/api/refresh')
def refresh_articles():
    """Force refresh with cache invalidation"""
    global cache_timestamp, seen_articles
    cache_timestamp = None
    seen_articles = set()
    
    # Remove cache file
    try:
        if os.path.exists(CACHE_FILE):
            os.remove(CACHE_FILE)
    except:
        pass
    
    articles = get_all_articles()
    return jsonify({
        'status': 'success', 
        'articles_count': sum(len(cat) for cat in articles.values()),
        'cache_duration': CACHE_DURATION
    })

@app.route('/api/status')
def status():
    """Lightweight status endpoint"""
    return jsonify({
        'status': 'running',
        'cached': cache_timestamp is not None,
        'cache_age': int(time.time() - cache_timestamp) if cache_timestamp else 0
    })

if __name__ == '__main__':
    # Load cache on startup
    load_cache_from_disk()
    app.run(debug=True, host='0.0.0.0', port=8080) 