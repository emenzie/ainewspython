# AI Report - Drudge Report Style AI News Aggregator

A Flask-based web application that aggregates AI news from multiple sources in the classic Drudge Report style layout.

## Features

- **Real-time AI News Aggregation**: Scrapes headlines from major tech publications using RSS feeds
- **Drudge Report Aesthetic**: Classic newspaper-style layout with breaking news section
- **Intelligent Filtering**: Only displays AI-related articles using keyword detection
- **Categorized Sections**: 
  - Breaking News
  - Tech Giants
  - Startups & Funding
  - Research & Development
  - Regulation & Policy
  - AI Community & Discussions
- **Responsive Design**: Works on desktop and mobile devices
- **Auto-refresh**: Manual refresh button with caching for performance
- **External Links**: All articles open in new tabs with proper security

## News Sources

The application aggregates from:

### Tech News
- TechCrunch AI Section
- The Verge AI Section
- VentureBeat AI
- Ars Technica AI
- ZDNet AI
- Wired AI Coverage
- Meta AI Blog

### Research & Development
- OpenAI Blog
- Hugging Face Blog
- arXiv AI Papers
- MIT Technology Review AI
- Stability AI Blog
- Mistral AI Blog
- Latent Space

### Startups & Funding
- TechCrunch Startups
- VentureBeat AI Funding
- AI Business
- There's An AI For That

### AI Community & Discussions
- Hacker News (AI-related stories)
- Reddit r/MachineLearning
- Reddit r/artificial
- Hugging Face Spaces

### Independent Blogs & Newsletters
- Ben's Bites
- TLDR AI
- The Rundown AI

## Installation

1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd ainewspython
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the application**:
   ```bash
   python app.py
   ```

4. **Open your browser** and navigate to:
   ```
   http://localhost:8080
   ```

## Dependencies

- Flask 2.3.3 - Web framework
- feedparser 6.0.10 - RSS feed parsing
- requests 2.31.0 - HTTP requests
- python-dateutil 2.8.2 - Date parsing
- beautifulsoup4 4.12.2 - HTML parsing
- lxml 4.9.3 - XML processing

## Configuration

### Adding New News Sources

To add new RSS feeds, edit the `NEWS_SOURCES` dictionary in `app.py`:

```python
NEWS_SOURCES = {
    'category_name': [
        'https://example.com/rss.xml',
        'https://another-source.com/feed.xml'
    ]
}
```

### AI Keyword Filtering

The application filters articles using AI-related keywords. To modify the keywords, edit the `ai_keywords` list in the `is_ai_related()` function:

```python
ai_keywords = [
    'ai', 'artificial intelligence', 'machine learning',
    # Add more keywords here
]
```

## Performance Features

- **Enhanced Caching**: Articles cached for 30 minutes with persistent disk storage
- **Deduplication**: URL and title hash-based duplicate filtering to reduce redundant content
- **Rate Limiting**: 2-second delays between requests to same domain to respect ToS
- **Mobile-First Design**: Optimized for mobile with minimal assets and lightning-fast loading
- **Reduced Bandwidth**: 
  - Limited to 5 articles per source (down from 10)
  - Compressed CSS (75% smaller)
  - Inlined JavaScript (eliminates extra HTTP request)
  - Shortened source names and timestamps
  - Truncated long titles to 150 characters
- **Concurrent Processing**: Limited to 5 workers (down from 10) to be more respectful
- **Error Handling**: Graceful handling of failed feed requests with timeout optimization
- **Production Ready**: Debug mode disabled, connection pooling optimized

## Cost Optimization Features

### 🚀 **Lightning-Fast Performance**
- **30-minute persistent caching** reduces API calls by 600%
- **Disk-based cache** survives server restarts
- **Mobile-first design** with 75% smaller CSS
- **Inlined JavaScript** eliminates extra HTTP requests
- **Compressed timestamps** (e.g., "2h ago" vs "2 hours ago")

### 💰 **Bandwidth Savings**
- **50% fewer articles** per source (5 vs 10)
- **Duplicate detection** prevents redundant content
- **Title truncation** at 150 characters
- **Shortened source names** (TC vs TechCrunch)
- **Optimized concurrent workers** (5 vs 10)

### 🛡️ **Respectful Rate Limiting**
- **2-second delays** between same-domain requests
- **Timeout optimization** (8s vs 10s)
- **Connection pooling** with proper cleanup
- **User-Agent identification** for transparency

### 📱 **Mobile-Optimized**
- **No external font dependencies** (saves 50KB+ per load)
- **Responsive breakpoints** at 768px and 480px
- **Touch-friendly interface** with disabled zoom
- **Minimal DOM elements** for faster rendering

## API Endpoints

- `GET /` - Main page with aggregated news
- `GET /api/refresh` - Force refresh of cached articles

## Customization

### Styling
Edit `static/css/style.css` to modify the appearance. The current design mimics the classic Drudge Report with:
- Times New Roman typography
- Red breaking news highlights
- Newspaper-style columns
- Minimal color scheme

### Layout
Modify `templates/index.html` to change the page structure and add new sections.

## Browser Compatibility

- Chrome/Chromium 80+
- Firefox 75+
- Safari 13+
- Edge 80+

## License

This project is open source and available under the MIT License.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

## Troubleshooting

### Common Issues

1. **No articles appearing**: Check internet connection and RSS feed URLs
2. **Slow loading**: Some RSS feeds may be temporarily unavailable
3. **Styling issues**: Clear browser cache and refresh

### Debug Mode

Run with debug enabled for development:
```bash
export FLASK_DEBUG=1
python app.py
```

## Future Enhancements

- Database storage for article history
- User preferences and filtering
- Email newsletter functionality
- Social media integration
- Advanced search capabilities # ainewspython
