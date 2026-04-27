# README.md

# SnippetHub AI — Local YouTube Shorts Maker

A full-featured clone of Opus Pro's YouTube Shorts Maker that runs entirely locally using Ollama for AI analysis. Upload any video or paste a YouTube URL, and the AI will find the most viral-worthy moments and create perfectly formatted shorts with subtitles.

## ✨ Features

- **AI-Powered Clip Detection** — Ollama analyzes transcripts to find viral moments
- **YouTube Integration** — Paste any YouTube URL to process
- **Auto Subtitles** — Whisper-powered transcription with multiple styles (Bold, Minimal, Karaoke, Boxed)
- **Smart Reframing** — Automatic portrait crop for landscape videos
- **Virality Scoring** — Each clip gets a score based on engagement potential
- **Multiple Aspect Ratios** — 9:16, 1:1, 16:9, 4:5
- **100% Local** — All processing happens on your machine
- **Real-time Progress** — WebSocket-based progress updates

## 📋 Prerequisites

- **Python 3.9+**
- **FFmpeg** (required for video processing)
- **Ollama** (for AI analysis, optional but recommended)
- **~4GB RAM** minimum (8GB+ recommended)

## 🚀 Quick Start

### 1. Install Prerequisites

```bash
# macOS
brew install ffmpeg
curl -fsSL https://ollama.ai/install.sh | sh

# Ubuntu/Debian
sudo apt update && sudo apt install ffmpeg
curl -fsSL https://ollama.ai/install.sh | sh

# Windows
# Download FFmpeg: https://ffmpeg.org/download.html
# Download Ollama: https://ollama.ai/download