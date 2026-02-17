#!/usr/bin/env python3
"""Shared helpers for HyperWaifu skill scripts."""

import json
import os
import sys
import time
import tempfile
import hashlib
from pathlib import Path
from datetime import datetime, timezone

import requests
import yaml

# --- Constants ---

HYPERLIQUID_API_URL = "https://api.hyperliquid.xyz/info"
CACHE_DIR = Path(tempfile.gettempdir()) / "hyperwaifu_cache"
CACHE_TTL_SECONDS = 10
REQUEST_TIMEOUT = 15

# Resolve workspace paths relative to this script's location
# Scripts live at: ~/.openclaw/workspace/skills/hyperwaifu/scripts/
# Workspace root:  ~/.openclaw/workspace/
_SCRIPT_DIR = Path(__file__).resolve().parent
_SKILL_DIR = _SCRIPT_DIR.parent
WORKSPACE_DIR = _SKILL_DIR.parent.parent
USERS_DIR = WORKSPACE_DIR / "users"


# --- Path Helpers ---

def get_users_dir() -> Path:
    USERS_DIR.mkdir(parents=True, exist_ok=True)
    return USERS_DIR


def get_user_dir(user_id: str) -> Path:
    user_dir = get_users_dir() / str(user_id)
    return user_dir


def ensure_user_dir(user_id: str) -> Path:
    user_dir = get_user_dir(user_id)
    user_dir.mkdir(parents=True, exist_ok=True)
    return user_dir


# --- YAML I/O (atomic writes) ---

def load_yaml(path: Path, default=None):
    if default is None:
        default = {}
    if not path.exists():
        return default
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data if data is not None else default


def save_yaml(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".yaml.tmp")
    with open(tmp_path, "w", encoding="utf-8") as f:
        yaml.dump(data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
    tmp_path.replace(path)


# --- Hyperliquid API ---

def _cache_key(payload: dict) -> str:
    raw = json.dumps(payload, sort_keys=True)
    return hashlib.md5(raw.encode()).hexdigest()


def _read_cache(key: str):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = CACHE_DIR / f"{key}.json"
    if not cache_file.exists():
        return None
    mtime = cache_file.stat().st_mtime
    if time.time() - mtime > CACHE_TTL_SECONDS:
        return None
    with open(cache_file, "r", encoding="utf-8") as f:
        return json.load(f)


def _write_cache(key: str, data):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = CACHE_DIR / f"{key}.json"
    with open(cache_file, "w", encoding="utf-8") as f:
        json.dump(data, f)


def api_post(payload: dict) -> dict:
    key = _cache_key(payload)
    cached = _read_cache(key)
    if cached is not None:
        return cached
    try:
        resp = requests.post(
            HYPERLIQUID_API_URL,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        _write_cache(key, data)
        return data
    except requests.exceptions.Timeout:
        output_error("Hyperliquid API timeout. Please try again.")
        sys.exit(1)
    except requests.exceptions.RequestException as e:
        output_error(f"Hyperliquid API error: {e}")
        sys.exit(1)


# --- Output Helpers ---

def output_json(data):
    print(json.dumps(data, indent=2, default=str))


def output_error(message: str):
    print(json.dumps({"error": True, "message": message}))


# --- Time Helpers ---

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def today_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


# --- Formatting Helpers ---

def fmt_price(price_str: str) -> str:
    price = float(price_str)
    if price >= 1000:
        return f"${price:,.2f}"
    elif price >= 1:
        return f"${price:.4f}"
    else:
        return f"${price:.6f}"


def fmt_pct(value: float) -> str:
    sign = "+" if value >= 0 else ""
    return f"{sign}{value:.2f}%"


def fmt_funding(hourly_rate: float) -> str:
    annualized = hourly_rate * 8760 * 100
    hourly_pct = hourly_rate * 100
    return f"{hourly_pct:.4f}%/hr ({annualized:+.1f}% ann.)"


def fmt_volume(volume_str: str) -> str:
    vol = float(volume_str)
    if vol >= 1_000_000_000:
        return f"${vol / 1_000_000_000:.2f}B"
    elif vol >= 1_000_000:
        return f"${vol / 1_000_000:.2f}M"
    elif vol >= 1_000:
        return f"${vol / 1_000:.2f}K"
    return f"${vol:.2f}"


def fmt_oi(oi_str: str) -> str:
    return fmt_volume(oi_str)


def short_uuid() -> str:
    import uuid
    return uuid.uuid4().hex[:8]
