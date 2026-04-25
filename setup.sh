#!/usr/bin/env bash
set -e

echo "=== AI Coder Setup ==="

# ── Python dependencies ────────────────────────────────────────────────────────
echo ""
echo "Installing Python dependencies..."
pip install -r requirements.txt

# ── Ollama ─────────────────────────────────────────────────────────────────────
echo ""
if command -v ollama &>/dev/null; then
    echo "Ollama already installed: $(ollama --version)"
else
    echo "Installing Ollama..."
    if [[ "$OSTYPE" == "darwin"* ]]; then
        if command -v brew &>/dev/null; then
            brew install ollama
        else
            curl -fsSL https://ollama.com/install.sh | sh
        fi
    elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
        curl -fsSL https://ollama.com/install.sh | sh
    else
        echo "  Windows detected. Download Ollama from https://ollama.com/download"
        echo "  Then re-run this script."
        exit 1
    fi
fi

# ── Start Ollama (if not already running) ─────────────────────────────────────
if ! curl -s http://localhost:11434/api/tags &>/dev/null; then
    echo ""
    echo "Starting Ollama server..."
    ollama serve &>/dev/null &
    sleep 3
fi

# ── Pull models ────────────────────────────────────────────────────────────────
echo ""
echo "Pulling local models (this may take a while on first run)..."
echo ""

echo "  [1/3] qwen2.5-coder:1.5b  (~1 GB)  — fast tasks"
ollama pull qwen2.5-coder:1.5b

echo ""
echo "  [2/3] qwen2.5-coder:7b    (~4.7 GB) — balanced tasks (default)"
ollama pull qwen2.5-coder:7b

echo ""
echo "  [3/3] qwen2.5-coder:14b   (~9 GB)   — complex tasks (optional, skip with Ctrl+C)"
ollama pull qwen2.5-coder:14b || echo "  Skipped qwen2.5-coder:14b"

# ── Env file ──────────────────────────────────────────────────────────────────
if [ ! -f .env ]; then
    cp .env.example .env
    echo ""
    echo "Created .env from .env.example"
    echo "  → Add your ANTHROPIC_API_KEY to .env to enable Claude fallback (optional)"
fi

echo ""
echo "=== Setup complete! Run with: python main.py ==="
