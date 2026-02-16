#!/usr/bin/env bash
# Quick debugging script for the expense system

echo "🔍 Expense System Debug Helper"
echo "=============================="
echo ""

# Check if server is running
echo "1️⃣  Checking if server is running on port 5012..."
if lsof -Pi :5012 -sTCP:LISTEN -t >/dev/null 2>&1 ; then
    echo "✅ Server is RUNNING"
    PID=$(lsof -Pi :5012 -sTCP:LISTEN -t | head -1)
    echo "   PID: $PID"
else
    echo "❌ Server is NOT running on port 5012"
    echo "   Start it with: uvicorn server_structured:app --host 0.0.0.0 --port 5012"
fi

echo ""
echo "2️⃣  Recent log entries (last 20 lines)..."
echo "---"

# Try to find and show recent logs
if [ -f "/tmp/expense_system.log" ]; then
    tail -20 /tmp/expense_system.log
elif [ -f "~/.local/share/uvicorn/logs" ]; then
    tail -20 ~/.local/share/uvicorn/logs
else
    echo "ℹ️  No log file found at standard locations"
    echo "   Logs are printed to stdout when running uvicorn"
    echo "   Run: uvicorn server_structured:app --log-level debug"
fi

echo ""
echo "3️⃣  Test the debug endpoint..."
curl -s -X POST http://localhost:5012/debug-test \
  -F "employee_id=999" \
  -F "receipt=@/tmp/test.txt" 2>/dev/null | python -m json.tool 2>/dev/null || echo "❌ Server not responding"

echo ""
echo "4️⃣  Troubleshooting tips:"
echo "   • Check if port 5012 is in use: lsof -i :5012"
echo "   • Restart server: killall uvicorn && uvicorn server_structured:app --port 5012"
echo "   • Enable debug logging: PYTHONUNBUFFERED=1 uvicorn server_structured:app --log-level debug"
echo "   • Watch logs in real-time: tail -f /tmp/expense_system.log"
echo ""
