#!/bin/bash
# ── Resume Match Scorer - Start Script ──────────────────────────────────────
set -e

echo ""
echo "  ███████╗ ██████╗ ██████╗ ██████╗ ███████╗"
echo "  Resume Match Scorer — Starting up..."
echo ""

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is required but not found."
    exit 1
fi

# Check .env
if [ ! -f ".env" ]; then
    echo "❌ .env file not found. Create one with GROQ_API_KEY=your_key"
    exit 1
fi

# Check if API key is set
if grep -q "your_groq_api_key_here" .env; then
    echo "❌ Please set your GROQ_API_KEY in the .env file."
    exit 1
fi

echo "✅ .env found"

# Install dependencies
echo ""
echo "📦 Installing dependencies..."
python3 -m pip install -r requirements.txt -q

echo ""
echo "🚀 Starting server on http://localhost:8000/"
echo "   Press Ctrl+C to stop"
echo ""

python3 -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload