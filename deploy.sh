#!/bin/bash
# HyperWaifu VPS Deployment Script
# Run as root on a fresh Ubuntu 20.04 VPS
# Usage: bash deploy.sh

set -e

echo "=============================="
echo " HyperWaifu VPS Setup"
echo "=============================="

# --- 1. Create dedicated user ---
echo "[1/8] Creating openclaw user..."
if id "openclaw" &>/dev/null; then
    echo "  User 'openclaw' already exists, skipping."
else
    adduser --disabled-password --gecos "" openclaw
    usermod -aG sudo openclaw
    echo "openclaw ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/openclaw
    echo "  User 'openclaw' created."
fi

# --- 2. Install Node.js 22 ---
echo "[2/8] Installing Node.js 22..."
if node --version 2>/dev/null | grep -q "v22"; then
    echo "  Node.js 22 already installed."
else
    curl -fsSL https://deb.nodesource.com/setup_22.x | bash -
    apt-get install -y nodejs
    echo "  Node.js $(node --version) installed."
fi

# --- 3. Install Python 3.10 ---
echo "[3/8] Installing Python 3.10..."
if python3.10 --version 2>/dev/null; then
    echo "  Python 3.10 already installed."
else
    apt-get install -y software-properties-common
    add-apt-repository -y ppa:deadsnakes/ppa
    apt-get update
    apt-get install -y python3.10 python3.10-venv python3.10-distutils
    curl -sS https://bootstrap.pypa.io/get-pip.py | python3.10
    echo "  Python $(python3.10 --version) installed."
fi

# --- 4. Install Python dependencies ---
echo "[4/8] Installing Python dependencies..."
python3.10 -m pip install --quiet --ignore-installed requests pyyaml
echo "  Python deps installed."

# --- 5. Install OpenClaw ---
echo "[5/8] Installing OpenClaw..."
if command -v openclaw &>/dev/null; then
    echo "  OpenClaw already installed: $(openclaw --version)"
else
    npm i -g openclaw@latest
    echo "  OpenClaw installed: $(openclaw --version)"
fi

# --- 6. Enable linger for 24/7 daemon ---
echo "[6/8] Enabling linger for openclaw user..."
loginctl enable-linger openclaw
echo "  Linger enabled."

# --- 7. Create directory structure ---
echo "[7/8] Setting up workspace..."
OPENCLAW_HOME="/home/openclaw/.openclaw"
WORKSPACE="$OPENCLAW_HOME/workspace"
SKILL_DIR="$WORKSPACE/skills/hyperwaifu"

su - openclaw -c "mkdir -p $WORKSPACE/users"
su - openclaw -c "mkdir -p $SKILL_DIR/scripts"
su - openclaw -c "mkdir -p $SKILL_DIR/references"

echo "  Directory structure created."

# --- 8. Copy project files ---
echo "[8/8] Copying project files..."
PROJ_DIR="$(cd "$(dirname "$0")" && pwd)"

# Copy workspace files
cp "$PROJ_DIR/workspace/SOUL.md" "$WORKSPACE/"
cp "$PROJ_DIR/workspace/IDENTITY.md" "$WORKSPACE/"
cp "$PROJ_DIR/workspace/AGENTS.md" "$WORKSPACE/"
cp "$PROJ_DIR/workspace/HEARTBEAT.md" "$WORKSPACE/"

# Copy skill files
cp "$PROJ_DIR/workspace/skills/hyperwaifu/SKILL.md" "$SKILL_DIR/"
cp "$PROJ_DIR/workspace/skills/hyperwaifu/scripts/"*.py "$SKILL_DIR/scripts/"
cp "$PROJ_DIR/workspace/skills/hyperwaifu/references/"*.md "$SKILL_DIR/references/"

# Copy config template
cp "$PROJ_DIR/config/openclaw.json" "$OPENCLAW_HOME/openclaw.json"

# Make scripts executable
chmod +x "$SKILL_DIR/scripts/"*.py

# Fix ownership
chown -R openclaw:openclaw "$OPENCLAW_HOME"

echo "  Files copied."

echo ""
echo "=============================="
echo " Setup Complete!"
echo "=============================="
echo ""
echo "Next steps:"
echo "  1. Switch to openclaw user:  su - openclaw"
echo "  2. Run OpenClaw onboarding:  openclaw onboard --install-daemon"
echo "     - Select Anthropic as provider"
echo "     - Enter your API key"
echo "  3. Edit config with your Telegram bot token:"
echo "     nano ~/.openclaw/openclaw.json"
echo "     - Replace PASTE_YOUR_BOTFATHER_TOKEN_HERE"
echo "     - Replace CHANGE_ME_TO_A_STRONG_RANDOM_TOKEN"
echo "  4. Set environment variables:"
echo "     echo 'ANTHROPIC_API_KEY=your_key' >> ~/.openclaw/.env"
echo "     echo 'ANTHROPIC_BASE_URL=https://go.trybons.ai' >> ~/.openclaw/.env"
echo "     echo 'TELEGRAM_BOT_TOKEN=your_token' >> ~/.openclaw/.env"
echo "  5. Restart gateway:"
echo "     systemctl --user restart openclaw-gateway"
echo "  6. Check logs:"
echo "     journalctl --user -u openclaw-gateway -f"
echo ""
echo "Create your Telegram bot first:"
echo "  Message @BotFather on Telegram -> /newbot"
echo ""
