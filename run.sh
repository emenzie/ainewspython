#!/bin/bash

echo "Starting AI Report - Drudge Style AI News Aggregator..."
echo "Installing dependencies if needed..."
pip3 install -r requirements.txt --quiet

echo "Starting Flask application on http://localhost:8080"
echo "Press Ctrl+C to stop the server"
echo ""

python3 app.py 