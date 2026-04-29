#!/bin/bash
# Start the Accounting Agent Web Interface

cd "$(dirname "$0")"

echo "Starting Accounting Agent Web Interface..."
echo "Access the application at: http://localhost:5000"
echo ""
echo "Press Ctrl+C to stop the server"
echo ""

python3 web_app.py
