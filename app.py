from flask import Flask, render_template, jsonify, request, redirect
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
import pytz
from models import db, NewsSource, CachedArticle

app = Flask(__name__)
app.config['TEMPLATES_AUTO_RELOAD'] = True
app.jinja_env.auto_reload = True

@app.before_request
def redirect_to_https():
    if not request.is_secure and not request.host.startswith("localhost"):
        return redirect(request.url.replace("http://", "https://"))

# Database configuration
if os.environ.get('DATABASE_URL'):
    # Production (Heroku)
    database_url = os.environ.get('DATABASE_URL')
    if database_url.startswith('postgres://'):
        database_url = database_url.replace('postgres://', 'postgresql://', 1)
    app.config['SQLALCHEMY_DATABASE_URI'] = database_url
else:
    # Development (local SQLite fallback)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///news_app.db'

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize database
db.init_app(app)

# Enhanced caching configuration
CACHE_DURATION = 1800  # 30 minutes instead of 5
CACHE_FILE = 'articles_cache.json'
RATE_LIMIT_DELAY = 2  # 2 seconds between requests to same domain
MAX_ARTICLES_PER_SOURCE = 5  # Reduced from 10 to save bandwidth

# Default news sources (will be migrated to database)
DEFAULT_NEWS_SOURCES = {
    'tech_media': [
        ('TechCrunch', 'https://techcrunch.com/feed/'),
        ('TechCrunch AI', 'https://techcrunch.com/tag/artificial-intelligence/feed/'),
        ('The Verge', 'https://www.theverge.com/rss/index.xml'),
        ('The Verge AI', 'https://www.theverge.com/ai-artificial-intelligence/rss/index.xml'),
        ('Ars Technica', 'https://feeds.arstechnica.com/arstechnica/index'),
        ('Wired', 'https://wired.com/feed/category/ai/latest/rss'),
        ('Reuters Technology', 'https://www.reuters.com/technology/rss'),
        ('Fast Company AI', 'https://www.fastcompany.com/artificial-intelligence/rss'),
        ('VentureBeat AI', 'https://feeds.feedburner.com/venturebeat/SZYF'),
        ('Axios Technology', 'https://www.axios.com/technology/rss'),
        ('The Register', 'https://www.theregister.com/headlines.atom'),
        ('SiliconANGLE', 'https://siliconangle.com/feed/'),
        ('The Decoder', 'https://the-decoder.com/feed/'),
    ],
    'research_labs': [
        ('OpenAI Blog', 'https://openai.com/blog/rss.xml'),
        ('Google AI Blog', 'https://ai.googleblog.com/feeds/posts/default'),
        ('Anthropic Blog', 'https://www.anthropic.com/news/rss'),
        ('DeepMind Blog', 'https://www.deepmind.com/blog/rss.xml'),
        ('Hugging Face Blog', 'https://huggingface.co/blog/feed.xml'),
        ('Meta AI Blog', 'https://ai.meta.com/blog/rss.xml'),
        ('Stability AI', 'https://stability.ai/blog/rss.xml'),
        ('Mistral AI', 'https://mistral.ai/news/rss'),
        ('Allen Institute AI', 'https://allenai.org/news/rss'),
    ],
    'ai_community': [
        ('Hacker News AI', 'https://hn.algolia.com/api/v1/search?query=AI&tags=story&hitsPerPage=10'),
        ('r/MachineLearning', 'https://www.reddit.com/r/MachineLearning/.rss'),
        ('r/artificial', 'https://www.reddit.com/r/artificial/.rss'),
        ('Medium AI', 'https://medium.com/feed/topic/artificial-intelligence'),
        ('Papers with Code', 'https://paperswithcode.com/latest/rss'),
        ('ArXiv AI', 'https://export.arxiv.org/rss/cs.AI'),
        ('Product Hunt AI', 'https://www.producthunt.com/topics/artificial-intelligence/rss'),
        ('Distill', 'https://distill.pub/rss.xml'),
        ('Towards Data Science', 'https://towardsdatascience.com/feed'),
        ('LessWrong', 'https://www.lesswrong.com/feed.xml'),
        ('Weights & Biases', 'https://wandb.ai/blog/rss.xml'),
    ],
    'business_funding': [
        ('TechCrunch Startups', 'https://techcrunch.com/category/startups/feed/'),
        ('VentureBeat AI', 'https://venturebeat.com/category/ai/feed/'),
        ('AI Business', 'https://aibusiness.com/rss.xml'),
        ('MIT Tech Review AI', 'https://www.technologyreview.com/topic/artificial-intelligence/feed/'),
        ('Forbes AI', 'https://www.forbes.com/ai/rss/'),
        ('Bloomberg AI', 'https://www.bloomberg.com/ai/rss'),
        ('A16Z AI', 'https://a16z.com/tag/ai/feed/'),
        ('Not Boring', 'https://www.notboring.co/feed'),
    ],
    'newsletters_blogs': [
        ('Bens Bites', 'https://bensbites.co/rss.xml'),
        ('The Rundown AI', 'https://www.therundown.ai/rss'),
        ('Latent Space', 'https://latent.space/rss.xml'),
        ('Import AI', 'https://jack-clark.net/feed/'),
        ('AI Snake Oil', 'https://aisnakeoil.substack.com/feed'),
        ('Artificial Ignorance', 'https://www.artificialignorance.net/feed'),
        ('Theres An AI For That', 'https://theresanaiforthat.com/rss'),
    ]
}

# Global caching and rate limiting
cached_articles = {}
cache_timestamp = None
domain_last_request = {}
seen_articles = set()  # For deduplication

# Blocked domains - never fetch from these sources
BLOCKED_DOMAINS = {
    'cnbc.com',
    'www.cnbc.com',
    'tldr.tech',
    'www.tldr.tech'
}

def is_domain_blocked(url):
    """Check if a domain is in the blocklist"""
    from urllib.parse import urlparse
    domain = urlparse(url).netloc.lower()
    return domain in BLOCKED_DOMAINS

def init_database():
    """Initialize database with default news sources"""
    with app.app_context():
        db.create_all()
        
        # Check if we need to populate default sources
        if NewsSource.query.count() == 0:
            print("Populating database with default news sources...")
            for category, sources in DEFAULT_NEWS_SOURCES.items():
                for name, url in sources:
                    source = NewsSource(
                        name=name,
                        url=url,
                        category=category,
                        is_active=True
                    )
                    db.session.add(source)
            
            try:
                db.session.commit()
                print("Default news sources added successfully!")
            except Exception as e:
                print(f"Error adding default sources: {e}")
                db.session.rollback()

def get_news_sources_from_db():
    """Get active news sources from database, grouped by category"""
    try:
        sources = NewsSource.query.filter_by(is_active=True).all()
        grouped_sources = {}
        
        for source in sources:
            if source.category not in grouped_sources:
                grouped_sources[source.category] = []
            grouped_sources[source.category].append(source.url)
        
        return grouped_sources
    except Exception as e:
        print(f"Error fetching sources from database: {e}")
        # Fallback to hardcoded sources
        return {category: [url for name, url in sources] for category, sources in DEFAULT_NEWS_SOURCES.items()}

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

def save_articles_to_db(articles_dict):
    """Save articles to database for persistence"""
    try:
        with app.app_context():
            # Clear old cached articles (older than 3 days = 72 hours)
            cutoff_time = datetime.utcnow() - timedelta(hours=72)
            CachedArticle.query.filter(CachedArticle.created_at < cutoff_time).delete()
            
            # Save new articles with strict 3-day publication filter
            for category, articles in articles_dict.items():
                for article in articles:
                    # EMERGENCY CNBC BLOCKING AT DATABASE LEVEL
                    if is_cnbc_content(article['title'], article['link'], article['source']):
                        print(f"🚫 DATABASE BLOCK: CNBC article rejected: {article['title'][:50]}...")
                        continue
                    
                    # STRICT: Skip articles that don't have recent publication dates
                    article_timestamp = article.get('timestamp')
                    if article_timestamp:
                        # Check if article publication date is within 3 days
                        if not is_article_recent(article_timestamp, max_days=3):
                            continue
                    else:
                        # If no timestamp, skip the article to be safe
                        continue
                        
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
            
            db.session.commit()
    except Exception as e:
        print(f"Error saving articles to database: {e}")
        if 'db' in locals():
            db.session.rollback()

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

def is_english(text):
    """Simple English language detection"""
    if not text:
        return False
    
    # Common English words and patterns
    english_indicators = [
        'the', 'and', 'for', 'are', 'but', 'not', 'you', 'all', 'can', 'had', 'her', 'was', 'one', 'our', 'out', 'day', 'get', 'has', 'him', 'his', 'how', 'man', 'new', 'now', 'old', 'see', 'two', 'way', 'who', 'boy', 'did', 'its', 'let', 'put', 'say', 'she', 'too', 'use'
    ]
    
    # Non-English character patterns (basic check)
    non_english_chars = ['中', '日', '한', 'ñ', 'ü', 'ö', 'ä', 'é', 'è', 'à', 'ç', 'ß', 'ø', 'å', 'æ', 'ł', 'ń', 'ś', 'ź', 'ż', 'ą', 'ę', 'ć', 'ó']
    
    text_lower = text.lower()
    
    # Check for non-English characters
    if any(char in text for char in non_english_chars):
        return False
    
    # Check for English indicators
    words = text_lower.split()
    english_word_count = sum(1 for word in words if word in english_indicators)
    
    # If more than 10% of words are common English words, consider it English
    if len(words) > 0 and (english_word_count / len(words)) > 0.1:
        return True
    
    # Additional check: if it contains common English patterns
    english_patterns = ['ai', 'artificial intelligence', 'machine learning', 'deep learning', 'neural', 'algorithm', 'data', 'technology', 'research', 'study', 'analysis', 'model', 'system']
    if any(pattern in text_lower for pattern in english_patterns):
        return True
    
    return False

def clean_title(title):
    """Clean and format article titles"""
    # Remove common prefixes and clean up
    title = re.sub(r'^(AI|Artificial Intelligence):\s*', '', title, flags=re.IGNORECASE)
    title = re.sub(r'\s+', ' ', title).strip()
    
    # Filter out COVID-related headlines
    if 'covid' in title.lower():
        return None
    
    # Filter out non-English titles
    if not is_english(title):
        return None
    
    # EMERGENCY CNBC BLOCKING - STRENGTHENED
    cnbc_patterns = ['cnbc', 'CNBC', 'Cnbc']
    if any(pattern in title for pattern in cnbc_patterns):
        print(f"🚫 EMERGENCY BLOCK: CNBC in title: {title}")
        return None
    
    # Block Bloomberg unless AI-related
    bloomberg_patterns = ['bloomberg', 'Bloomberg', 'BLOOMBERG']
    if any(pattern in title for pattern in bloomberg_patterns):
        if 'AI' not in title and 'artificial intelligence' not in title.lower():
            print(f"🚫 EMERGENCY BLOCK: Bloomberg non-AI: {title}")
            return None
    
    return title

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
    """Fetch and parse RSS feed with enhanced error handling and caching"""
    try:
        # Check if domain is blocked
        if is_domain_blocked(url):
            print(f"🚫 Skipping blocked domain: {url}")
            return []
        
        respect_rate_limit(url)
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'application/rss+xml, application/xml, text/xml, */*',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate',
            'DNT': '1',
            'Connection': 'keep-alive',
        }
        
        response = requests.get(url, timeout=10, headers=headers)
        response.raise_for_status()
        
        # Handle Hacker News API (JSON format)
        if 'hn.algolia.com' in url:
            data = response.json()
            articles = []
            for hit in data.get('hits', [])[:MAX_ARTICLES_PER_SOURCE]:
                title = hit.get('title', '')
                link = hit.get('url', f"https://news.ycombinator.com/item?id={hit.get('objectID', '')}")
                created_at = hit.get('created_at', None)
                
                # STRICT: Check if article is within 3 days
                if created_at and not is_article_recent(created_at, max_days=3):
                    continue
                
                if title and is_ai_related(title, hit.get('story_text', '')):
                    cleaned_title = clean_title(title)
                    if cleaned_title:  # Skip if COVID filtered
                        article = {
                            'title': cleaned_title,
                            'link': link,
                            'published': get_time_ago(created_at),
                            'source': 'Hacker News',
                            'timestamp': created_at
                        }
                        articles.append(article)
            return articles
        
        # Handle regular RSS feeds
        feed = feedparser.parse(response.content)
        articles = []
        
        # Enhanced source mapping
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
            'therundown.ai': 'The Rundown',
            'latent.space': 'Latent Space',
            'aibusiness.com': 'AI Business',
            'theresanaiforthat.com': 'There\'s An AI',
            'news.ycombinator.com': 'Hacker News',
            'axios.com': 'Axios',
            'theregister.com': 'The Register',
            'siliconangle.com': 'SiliconANGLE',
            'the-decoder.com': 'The Decoder',
            'distill.pub': 'Distill',
            'towardsdatascience.com': 'Towards Data Science',
            'lesswrong.com': 'LessWrong',
            'wandb.ai': 'Weights & Biases',
            'bloomberg.com': 'Bloomberg'
        }
        
        for entry in feed.entries[:MAX_ARTICLES_PER_SOURCE]:
            title = entry.title
            link = entry.link
            published_parsed = getattr(entry, 'published_parsed', None)
            
            # STRICT: Check if article is within 3 days
            if published_parsed and not is_article_recent(published_parsed, max_days=3):
                continue
            
            if is_ai_related(title, getattr(entry, 'summary', '')):
                cleaned_title = clean_title(title)
                if cleaned_title:  # Skip if COVID filtered
                    # Get source from URL
                    from urllib.parse import urlparse
                    domain = urlparse(link).netloc.replace('www.', '')
                    source = source_map.get(domain, domain.split('.')[0].title())
                    
                    # Block CNBC content completely
                    if is_cnbc_content(cleaned_title, link, source):
                        print(f"🚫 Blocked CNBC content: {cleaned_title[:50]}...")
                        continue
                    
                    article = {
                        'title': cleaned_title,
                        'link': link,
                        'published': get_time_ago(published_parsed),
                        'source': source,
                        'timestamp': published_parsed
                    }
                    articles.append(article)
        
        return articles
        
    except requests.exceptions.RequestException as e:
        print(f"Network error fetching {url}: {e}")
        return []
    except Exception as e:
        print(f"Error parsing feed {url}: {e}")
        return []

def get_all_articles():
    """Enhanced article aggregation with persistent caching and database integration"""
    global cached_articles, cache_timestamp, seen_articles
    
    # Load cache from disk on startup
    if cache_timestamp is None:
        load_cache_from_disk()
    
    # Return cached articles if still valid
    if cache_timestamp and time.time() - cache_timestamp < CACHE_DURATION:
        return cached_articles
    
    # Reset deduplication set for fresh fetch
    seen_articles = set()
    
    # Get news sources from database
    news_sources = get_news_sources_from_db()
    all_articles = {category: [] for category in news_sources.keys()}
    
    # Reduced concurrency to be more respectful
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        future_to_category = {}
        
        for category, urls in news_sources.items():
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
    
    # Save to database for persistence
    save_articles_to_db(all_articles)
    
    return all_articles

def get_last_scheduler_run():
    """Get the timestamp of the last scheduler run"""
    try:
        timestamp_record = CachedArticle.query.filter_by(
            title='__SCHEDULER_TIMESTAMP__',
            category='system'
        ).first()
        
        if timestamp_record:
            return timestamp_record.created_at
        return None
    except:
        return None

def get_source_display_name(source):
    """Get the proper display name for a source"""
    # Enhanced source mapping for display
    source_display_map = {
        'TechCrunch': 'TechCrunch',
        'The Verge': 'The Verge',
        'Ars Technica': 'Ars Technica',
        'VentureBeat': 'VentureBeat',
        'ZDNet': 'ZDNet',
        'Wired': 'Wired',
        'Reddit': 'Reddit',
        'OpenAI': 'OpenAI',
        'Hugging Face': 'Hugging Face',
        'Meta AI': 'Meta AI',
        'Stability AI': 'Stability AI',
        'Mistral AI': 'Mistral AI',
        'arXiv': 'arXiv',
        'MIT Tech Review': 'MIT Tech Review',
        'Ben\'s Bites': 'Ben\'s Bites',
        'The Rundown': 'The Rundown',
        'Latent Space': 'Latent Space',
        'AI Business': 'AI Business',
        'There\'s An AI': 'There\'s An AI',
        'Hacker News': 'Hacker News',
        # New sources
        'Google AI': 'Google AI',
        'Anthropic': 'Anthropic',
        'DeepMind': 'DeepMind',
        'Reuters': 'Reuters',
        'Fast Company': 'Fast Company',
        'Forbes': 'Forbes',
        'Medium': 'Medium',
        'Papers with Code': 'Papers with Code',
        'Product Hunt': 'Product Hunt',
        'A16Z': 'Andreessen Horowitz',
        'Not Boring': 'Not Boring',
        'Import AI': 'Import AI',
        'AI Snake Oil': 'AI Snake Oil',
        'Artificial Ignorance': 'Artificial Ignorance',
        'Allen Institute': 'Allen Institute for AI',
        # Legacy mappings for old data
        'TC': 'TechCrunch',
        'VERGE': 'The Verge',
        'ARS': 'Ars Technica',
        'VB': 'VentureBeat',
        'ZD': 'ZDNet',
        'WIRED': 'Wired',
        'REDDIT': 'Reddit',
        'AIBUSI': 'AI Business',
        'ARXIV': 'arXiv',
        'OPENAI': 'OpenAI',
        'HUGGIN': 'Hugging Face',
        'METAAI': 'Meta AI',
        'STABIL': 'Stability AI',
        'MISTRAL': 'Mistral AI',
        'BENBIT': 'Ben\'s Bites',
        'RUNDOWN': 'The Rundown',
        'LATENT': 'Latent Space',
        'THERESANAI': 'There\'s An AI',
        # Additional common abbreviations
        'TECHCRUNCH': 'TechCrunch',
        'THEVERGE': 'The Verge',
        'ARSTECHNICA': 'Ars Technica',
        'VENTUREBEAT': 'VentureBeat',
        'REUTERS': 'Reuters',
        'FORBES': 'Forbes',
        'MEDIUM': 'Medium',
        # New Tech & Media sources
        'Axios': 'Axios',
        'The Register': 'The Register',
        'SiliconANGLE': 'SiliconANGLE',
        'The Decoder': 'The Decoder',
        'Distill': 'Distill',
        'Towards Data Science': 'Towards Data Science',
        'LessWrong': 'LessWrong',
        'Weights & Biases': 'Weights & Biases',
        'Bloomberg': 'Bloomberg'
    }
    
    return source_display_map.get(source, source)

def parse_time_ago_string(time_ago_str):
    """Parse time ago strings like '2d ago', '5h ago', '30m ago' and return days"""
    if not time_ago_str or time_ago_str == '':
        return None
    
    try:
        # Remove 'ago' and strip whitespace
        time_part = time_ago_str.replace('ago', '').strip()
        
        # Extract number and unit
        import re
        match = re.match(r'(\d+)([dhm])', time_part)
        if not match:
            return None
        
        number = int(match.group(1))
        unit = match.group(2)
        
        # Convert to days
        if unit == 'd':
            return number
        elif unit == 'h':
            return number / 24.0
        elif unit == 'm':
            return number / (24.0 * 60.0)
        else:
            return None
    except:
        return None

def is_article_recent_by_published_string(published_str, max_days=3):
    """Check if article is recent based on published string like '2d ago'"""
    if not published_str:
        return False
    
    days_ago = parse_time_ago_string(published_str)
    if days_ago is None:
        return False
    
    return days_ago <= max_days

def is_article_recent(published_date, max_days=3):
    """Check if article is within the last N days - STRICT filtering"""
    try:
        if isinstance(published_date, str):
            pub_date = date_parser.parse(published_date)
        elif hasattr(published_date, '__iter__') and len(published_date) >= 6:
            pub_date = datetime(*published_date[:6])
        elif isinstance(published_date, datetime):
            pub_date = published_date
        else:
            # If we can't parse the date, REJECT it to be safe
            return False
        
        # Ensure we have timezone info for comparison
        if pub_date.tzinfo is None:
            pub_date = pytz.UTC.localize(pub_date)
        
        now = datetime.now(pytz.UTC)
        diff = now - pub_date
        
        # STRICT: Only allow articles within max_days
        return diff.days <= max_days and diff.total_seconds() >= 0
    except Exception as e:
        # If parsing fails, REJECT the article to be safe
        print(f"Date parsing failed for {published_date}: {e}")
        return False

def get_articles_from_database():
    """Get articles from database cache with category-specific filtering and source variety"""
    try:
        # Get articles from database, excluding system records
        articles_query = CachedArticle.query.filter(
            CachedArticle.category != 'system'
        ).order_by(CachedArticle.created_at.desc()).limit(2000)  # Get more to filter properly
        
        cached_articles = articles_query.all()
        
        # Group articles by category with 7-day filtering for all categories
        articles_by_category = {}
        all_recent_articles = []  # For breaking news selection (7-day limit)
        
        # Categories that get combined into 'research_business' 
        extended_categories = ['research_labs', 'business_funding', 'newsletters_blogs']
        # Categories that keep separate
        strict_categories = ['tech_media', 'ai_community']
        
        for article in cached_articles:
            # EMERGENCY CNBC FILTERING AT DATABASE READ LEVEL
            if is_cnbc_content(article.title, article.link, article.source):
                print(f"🚫 DATABASE READ BLOCK: CNBC article filtered: {article.title[:50]}...")
                continue
            
            # Use 7-day filtering for all categories now
            if not is_article_recent_by_published_string(article.published, max_days=7):
                continue
            
            # Parse days ago for sorting
            days_ago = parse_time_ago_string(article.published)
            if days_ago is None or days_ago > 7:
                continue
            
            # Determine display category
            if article.category in extended_categories:
                display_category = 'research_business'
            elif article.category in strict_categories:
                display_category = article.category
            else:
                # Skip unknown categories
                continue
            
            # Create article data for sorting (with days_ago for internal use)
            article_data = {
                'title': article.title,
                'link': article.link,
                'source': get_source_display_name(article.source),
                'published': article.published,
                'timestamp': article.created_at,
                'category': display_category,
                'original_category': article.category,  # Keep track of original
                'days_ago': days_ago  # Keep for sorting
            }
            
            # Add to category-specific list
            if display_category not in articles_by_category:
                articles_by_category[display_category] = []
            articles_by_category[display_category].append(article_data)
            
            # Add to breaking news (all categories now use 7-day limit)
            all_recent_articles.append(article_data)
        
        # Define the new category structure
        all_categories = ['tech_media', 'ai_community', 'research_business']
        result = {}
        
        for category in all_categories:
            if category in articles_by_category:
                # Group by source to ensure variety
                articles_by_source = {}
                for article in articles_by_category[category]:
                    source = article['source']
                    if source not in articles_by_source:
                        articles_by_source[source] = []
                    articles_by_source[source].append(article)
                
                # Sort articles within each source by recency
                for source in articles_by_source:
                    articles_by_source[source] = sorted(
                        articles_by_source[source],
                        key=lambda x: x.get('days_ago', 999),
                        reverse=False  # Most recent first
                    )
                
                # Distribute articles from different sources with category-specific limits
                distributed_articles = []
                if category == 'tech_media':
                    max_per_source = 3  # 3 articles per source for Tech & Media
                elif category == 'ai_community':
                    max_per_source = 5  # 5 articles per source for AI Community
                else:  # research_business
                    max_per_source = 3  # Keep 3 for research_business
                
                # Take up to max_per_source articles from each source
                for source, source_articles in articles_by_source.items():
                    distributed_articles.extend(source_articles[:max_per_source])
                
                # Sort the distributed articles by recency
                sorted_articles = sorted(
                    distributed_articles,
                    key=lambda x: x.get('days_ago', 999),
                    reverse=False  # Most recent first
                )
                
                # Different limits for different categories
                if category == 'research_business':
                    sorted_articles = sorted_articles[:50]  # 50 articles for research_business
                else:
                    sorted_articles = sorted_articles[:30]  # 30 articles for other categories
                
                # Create clean copies without internal fields for output
                clean_articles = []
                for article in sorted_articles:
                    clean_article = {
                        'title': article['title'],
                        'link': article['link'],
                        'source': article['source'],
                        'published': article['published'],
                        'timestamp': article['timestamp'],
                        'category': article['category']
                    }
                    clean_articles.append(clean_article)
                
                result[category] = clean_articles
            else:
                result[category] = []
        
        # Store all recent articles for breaking news selection (sorted by recency)
        breaking_news_sorted = sorted(
            all_recent_articles,
            key=lambda x: x.get('days_ago', 999),
            reverse=False  # Most recent first
        )
        
        # Limit breaking news to 1 article per source for diversity
        breaking_news_by_source = {}
        for article in breaking_news_sorted:
            source = article['source']
            if source not in breaking_news_by_source:
                breaking_news_by_source[source] = article
        
        # Take up to 5 articles from different sources
        breaking_news_final = list(breaking_news_by_source.values())[:5]
        
        # Create clean copies for breaking news
        breaking_news_clean = []
        for article in breaking_news_final:
            clean_article = {
                'title': article['title'],
                'link': article['link'],
                'source': article['source'],
                'published': article['published'],
                'timestamp': article['timestamp'],
                'category': article['category']
            }
            breaking_news_clean.append(clean_article)
        
        result['_all_recent'] = breaking_news_clean
        
        return result
        
    except Exception as e:
        print(f"Error getting articles from database: {e}")
        # Fallback to empty structure with new categories
        return {
            'tech_media': [],
            'ai_community': [],
            'research_business': [],
            '_all_recent': []
        }

@app.route('/')
def index():
    # Get articles from database cache instead of fetching live
    articles = get_articles_from_database()
    
    # Get last scheduler run time
    last_scheduler_run = get_last_scheduler_run()
    if last_scheduler_run:
        # Send UTC timestamp as ISO string for client-side conversion
        if last_scheduler_run.tzinfo is None:
            utc = pytz.UTC
            last_scheduler_run = utc.localize(last_scheduler_run)
        
        # Convert to UTC and format as ISO string for JavaScript
        utc_time = last_scheduler_run.astimezone(pytz.UTC)
        current_time = utc_time.isoformat()
    else:
        current_time = None
    
    # Get breaking news from the 5 most recent articles (by database insertion time, which reflects fetch recency)
    breaking_news = articles.get('_all_recent', [])[:5]
    
    # Remove the internal _all_recent key before sending to template
    if '_all_recent' in articles:
        del articles['_all_recent']
    
    return render_template('index.html', 
                         articles=articles, 
                         breaking_news=breaking_news,
                         current_time=current_time)

@app.route('/test')
def test():
    return render_template('index.html', 
                         articles={'tech_media': [], 'ai_community': [], 'research_business': []}, 
                         breaking_news=[],
                         current_time="TEST TIME")

@app.route('/api/status')
def status():
    """Enhanced status endpoint with scheduler information"""
    last_run = get_last_scheduler_run()
    
    # Count articles in database
    try:
        article_count = CachedArticle.query.filter(CachedArticle.category != 'system').count()
        source_count = NewsSource.query.filter_by(is_active=True).count()
    except:
        article_count = 0
        source_count = 0
    
    return jsonify({
        'status': 'running',
        'database': 'connected' if db else 'disconnected',
        'last_scheduler_run': last_run.isoformat() if last_run else None,
        'cached_articles': article_count,
        'active_sources': source_count,
        'scheduler_enabled': True
    })

@app.route('/api/force-fetch')
def force_fetch():
    """Emergency manual fetch endpoint (for admin use only)"""
    try:
        # Import and run the fetch script
        from fetch_news import main as fetch_main
        fetch_main()
        return jsonify({'status': 'success', 'message': 'Manual fetch completed'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/cleanup-old-articles')
def cleanup_old_articles():
    """Remove old articles based on 7-day filtering for all categories"""
    try:
        with app.app_context():
            # Get all articles to check their published dates
            all_articles = CachedArticle.query.filter(
                CachedArticle.category != 'system'
            ).all()
            
            articles_to_delete = []
            
            for article in all_articles:
                # Apply 7-day filtering for all categories
                if not is_article_recent_by_published_string(article.published, max_days=7):
                    articles_to_delete.append(article.id)
            
            # Delete old articles
            if articles_to_delete:
                CachedArticle.query.filter(CachedArticle.id.in_(articles_to_delete)).delete(synchronize_session=False)
            
            db.session.commit()
            
            return jsonify({
                'status': 'success', 
                'message': f'Removed {len(articles_to_delete)} old articles (7-day limit for all categories)',
                'removed_count': len(articles_to_delete)
            })
    except Exception as e:
        db.session.rollback()
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/debug-articles')
def debug_articles():
    """Debug endpoint to check article published dates"""
    try:
        with app.app_context():
            # Get sample articles to debug
            articles = CachedArticle.query.filter(
                CachedArticle.category != 'system'
            ).limit(10).all()
            
            debug_info = []
            for article in articles:
                days_ago = parse_time_ago_string(article.published)
                is_recent = is_article_recent_by_published_string(article.published, max_days=7)
                
                debug_info.append({
                    'title': article.title[:50] + '...',
                    'published': article.published,
                    'days_ago': days_ago,
                    'is_recent': is_recent,
                    'created_at': article.created_at.isoformat()
                })
            
            return jsonify({
                'status': 'success',
                'total_articles': CachedArticle.query.filter(CachedArticle.category != 'system').count(),
                'sample_articles': debug_info
            })
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

# Database management routes
@app.route('/api/sources')
def get_sources():
    """Get all news sources"""
    try:
        sources = NewsSource.query.all()
        return jsonify({
            'status': 'success',
            'sources': [source.to_dict() for source in sources]
        })
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/sources', methods=['POST'])
def add_source():
    """Add a new news source"""
    try:
        from flask import request
        data = request.get_json()
        
        source = NewsSource(
            name=data['name'],
            url=data['url'],
            category=data['category'],
            is_active=data.get('is_active', True)
        )
        
        db.session.add(source)
        db.session.commit()
        
        return jsonify({
            'status': 'success',
            'source': source.to_dict()
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/sources/<int:source_id>', methods=['PUT'])
def update_source(source_id):
    """Update a news source"""
    try:
        from flask import request
        data = request.get_json()
        
        source = NewsSource.query.get_or_404(source_id)
        source.name = data.get('name', source.name)
        source.url = data.get('url', source.url)
        source.category = data.get('category', source.category)
        source.is_active = data.get('is_active', source.is_active)
        source.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        return jsonify({
            'status': 'success',
            'source': source.to_dict()
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/sources/<int:source_id>', methods=['DELETE'])
def delete_source(source_id):
    """Delete a news source"""
    try:
        source = NewsSource.query.get_or_404(source_id)
        db.session.delete(source)
        db.session.commit()
        
        return jsonify({'status': 'success'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'status': 'error', 'message': str(e)}), 500

def is_cnbc_content(title, link, source):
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
    
    return False

if __name__ == '__main__':
    # Initialize database and load cache on startup
    init_database()
    load_cache_from_disk()
    
    # Get port from environment variable for Heroku
    port = int(os.environ.get('PORT', 8080))
    app.run(debug=False, host='0.0.0.0', port=port) 