# Heroku Deployment Guide for AI News Aggregator

## Prerequisites

1. **Heroku Account**: Sign up at [heroku.com](https://heroku.com)
2. **Heroku CLI**: Install from [devcenter.heroku.com/articles/heroku-cli](https://devcenter.heroku.com/articles/heroku-cli)
3. **Git**: Make sure your project is in a Git repository

## Step-by-Step Deployment

### 1. Login to Heroku
```bash
heroku login
```

### 2. Create a New Heroku App
```bash
heroku create your-app-name-here
# Example: heroku create ai-news-aggregator-2024
```

### 3. Add PostgreSQL Database
```bash
heroku addons:create heroku-postgresql:mini
```

### 4. Set Environment Variables (Optional)
```bash
heroku config:set FLASK_ENV=production
```

### 5. Deploy Your Application
```bash
git add .
git commit -m "Prepare for Heroku deployment"
git push heroku main
```

### 6. Initialize the Database
```bash
heroku run python init_db.py
```

### 7. Open Your Application
```bash
heroku open
```

## Important Files Created for Deployment

- **Procfile**: Tells Heroku how to run your app
- **runtime.txt**: Specifies Python version
- **requirements.txt**: Updated with production dependencies
- **app.json**: Heroku app configuration
- **models.py**: Database models for PostgreSQL
- **init_db.py**: Database initialization script

## Database Features Added

### News Sources Management
- All RSS feed URLs are now stored in PostgreSQL
- Add/edit/delete news sources via API endpoints:
  - `GET /api/sources` - List all sources
  - `POST /api/sources` - Add new source
  - `PUT /api/sources/<id>` - Update source
  - `DELETE /api/sources/<id>` - Delete source

### Article Caching
- Articles are cached in both memory and database
- Automatic cleanup of old articles (24+ hours)
- Improved performance and reliability

## API Endpoints

### Status & Management
- `GET /api/status` - App status and database connection
- `GET /api/refresh` - Force refresh articles
- `GET /api/sources` - Manage news sources

### Adding a New News Source
```bash
curl -X POST https://your-app.herokuapp.com/api/sources \
  -H "Content-Type: application/json" \
  -d '{
    "name": "New AI Blog",
    "url": "https://example.com/feed.xml",
    "category": "research_development",
    "is_active": true
  }'
```

## Environment Variables

The app automatically detects:
- `DATABASE_URL` - PostgreSQL connection (set by Heroku)
- `PORT` - Port number (set by Heroku)
- `FLASK_ENV` - Environment mode

## Monitoring & Maintenance

### View Logs
```bash
heroku logs --tail
```

### Check Database
```bash
heroku pg:info
heroku pg:psql
```

### Scale Application
```bash
heroku ps:scale web=1
```

### Restart Application
```bash
heroku restart
```

## Troubleshooting

### Common Issues

1. **Build Failures**: Check `requirements.txt` for version conflicts
2. **Database Errors**: Ensure PostgreSQL addon is attached
3. **Port Issues**: App uses `PORT` environment variable automatically

### Debug Commands
```bash
# Check app status
heroku ps

# View configuration
heroku config

# Check database connection
heroku pg:info

# Run database initialization manually
heroku run python init_db.py
```

## Cost Optimization

- **Eco Dyno**: $5/month for basic hosting
- **Mini PostgreSQL**: $5/month for database
- **Total**: ~$10/month for production deployment

## Local Development vs Production

- **Local**: Uses SQLite database (`news_app.db`)
- **Production**: Uses PostgreSQL on Heroku
- **Automatic Detection**: App detects environment and configures accordingly

## Next Steps

1. Set up custom domain (optional)
2. Configure SSL certificate (automatic with custom domain)
3. Set up monitoring and alerts
4. Add more news sources via API
5. Implement user authentication (future enhancement)

## Support

If you encounter issues:
1. Check Heroku logs: `heroku logs --tail`
2. Verify database connection: `heroku pg:info`
3. Restart the app: `heroku restart`
4. Re-initialize database: `heroku run python init_db.py` 