#!/bin/bash
# setup.sh - SnippetHub AI Setup Script

echo "==========================================="
echo "  SnippetHub AI - Local Setup Script"
echo "=========================================="
echo ""

# Check for Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is required but not installed."
    echo "   Install: https://www.python.org/downloads/"
    exit 1
fi
echo "✅ Python 3 found: $(python3 --version)"

# Check for FFmpeg
if ! command -v ffmpeg &> /dev/null; then
    echo "❌ FFmpeg is required but not installed."
    echo "   Install:"
    echo "     macOS:  brew install ffmpeg"
    echo "     Ubuntu: sudo apt install ffmpeg"
    echo "     Windows: https://ffmpeg.org/download.html"
    exit 1
fi
echo "✅ FFmpeg found: $(ffmpeg -version | head -1)"

# Check for Ollama
if ! command -v ollama &> /dev/null; then
    echo "⚠️  Ollama not found. AI analysis will use fallback mode."
    echo "   Install: https://ollama.ai/download"
    echo "   Then run: ollama pull llama3.1:8b"
else
    echo "✅ Ollama found"
    
    # Check if Ollama is running
    if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
        echo "✅ Ollama is running"
    else
        echo "⚠️  Ollama is installed but not running."
        echo "   Start it with: ollama serve"
    fi
fi

echo ""
echo "Setting up Python virtual environment..."
cd backend

# Create virtual environment
python3 -m venv venv
source venv/bin/activate 2>/dev/null || source venv/Scripts/activate 2>/dev/null

echo "Installing Python dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

echo ""
echo "Creating directories..."
mkdir -p uploads outputs temp

echo ""
echo "=========================================="
echo "  Setup Complete!"
echo "=========================================="
echo ""
echo "To run the application:"
echo ""
echo "  1. Start Ollama (if not running):"
echo "     ollama serve"
echo "     ollama pull llama3.1:8b"
echo ""
echo "  2. Start the backend:"
echo "     cd backend"
echo "     source venv/bin/activate"
echo "     python app.py"
echo ""
echo "  3. Open the frontend:"
echo "     Open frontend/index.html in your browser"
echo "     Or serve it: cd frontend && python -m http.server 3000"
echo ""
echo "  4. Open http://localhost:5000 in your browser"
echo ""
echo "=========================================="
