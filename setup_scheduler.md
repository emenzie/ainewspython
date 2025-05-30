# Heroku Scheduler Setup Instructions

## 1. Add Heroku Scheduler Add-on

```bash
& "C:\Program Files\heroku\bin\heroku.cmd" addons:create scheduler:standard
```

## 2. Configure Scheduled Jobs

### Job 1: Frequent News Fetching (Every 2 Hours)
- **Command**: `python fetch_news.py`
- **Frequency**: Every 2 hours
- **Description**: Fetches breaking news and tech giant updates

### Job 2: Blog Fetching (Every 12 Hours)  
- **Command**: `python fetch_news.py`
- **Frequency**: Every 12 hours at 6:00 AM UTC
- **Description**: Fetches startup, research, and community content

## 3. Open Scheduler Dashboard

```bash
& "C:\Program Files\heroku\bin\heroku.cmd" addons:open scheduler
```

## 4. Add the Jobs in Heroku Dashboard

1. Click "Add Job"
2. Enter command: `python fetch_news.py`
3. Set frequency: "Every 2 hours"
4. Save

The script automatically determines which categories to fetch based on timing.

## 5. Monitor Scheduler

```bash
# View scheduler logs
& "C:\Program Files\heroku\bin\heroku.cmd" logs --tail --source scheduler

# Check scheduler status
& "C:\Program Files\heroku\bin\heroku.cmd" addons:info scheduler
```

## Cost Optimization Features

- **Smart Scheduling**: News sites every 2h, blogs every 12h
- **Stealth Fetching**: Random delays, rotating user agents
- **Database Caching**: Serves from cache, reduces live requests
- **Automatic Cleanup**: Removes articles older than 48 hours
- **Deduplication**: Prevents storing duplicate articles

## Expected Costs

- **Scheduler Add-on**: FREE (up to 550 dyno hours/month)
- **Database**: $9/month (Essential-1)
- **Web Dyno**: $7/month (Eco)
- **Total**: ~$16/month 