#!/usr/bin/env python3
"""Per-user profile and watchlist management for HyperWaifu.

Usage:
    python3 user_manager.py create-profile --user-id 123456 --username trader_bob
    python3 user_manager.py get-profile --user-id 123456
    python3 user_manager.py set-tier --user-id 123456 --tier premium [--days 30]
    python3 user_manager.py get-watchlist --user-id 123456
    python3 user_manager.py add-watchlist --user-id 123456 --coin BTC
    python3 user_manager.py remove-watchlist --user-id 123456 --coin BTC
"""

import sys
import argparse
from datetime import datetime, timezone, timedelta
from utils import (
    get_user_dir, ensure_user_dir, load_yaml, save_yaml,
    output_json, output_error, now_iso,
)


def _profile_path(user_id):
    return get_user_dir(user_id) / "profile.yaml"


def _watchlist_path(user_id):
    return get_user_dir(user_id) / "watchlist.yaml"


def _alerts_path(user_id):
    return get_user_dir(user_id) / "alerts.yaml"


def _usage_path(user_id):
    return get_user_dir(user_id) / "usage.yaml"


def _memory_path(user_id):
    return get_user_dir(user_id) / "memory.md"


def cmd_create_profile(user_id, username="unknown"):
    """Create a new user profile with default settings."""
    user_dir = ensure_user_dir(user_id)

    profile = load_yaml(_profile_path(user_id))
    if profile.get("user_id"):
        output_json({"status": "exists", "message": f"User {user_id} already has a profile", "profile": profile})
        return

    profile = {
        "user_id": str(user_id),
        "username": username,
        "display_name": username,
        "tier": "free",
        "tier_expires": None,
        "joined": now_iso(),
        "last_active": now_iso(),
        "preferred_coins": ["BTC", "ETH"],
        "notification_style": "concise",
    }
    save_yaml(_profile_path(user_id), profile)

    watchlist = {"coins": [
        {"symbol": "BTC", "added": now_iso()},
        {"symbol": "ETH", "added": now_iso()},
    ]}
    save_yaml(_watchlist_path(user_id), watchlist)

    alerts = {"alerts": []}
    save_yaml(_alerts_path(user_id), alerts)

    usage = {"date": now_iso()[:10], "funding_checks": 0, "oi_checks": 0, "top_checks": 0}
    save_yaml(_usage_path(user_id), usage)

    with open(_memory_path(user_id), "w", encoding="utf-8") as f:
        f.write(f"# User Memory - {user_id}\n\nJoined: {now_iso()}\n")

    output_json({"status": "created", "profile": profile})


def cmd_get_profile(user_id):
    """Get an existing user profile."""
    profile = load_yaml(_profile_path(user_id))
    if not profile.get("user_id"):
        output_json({"exists": False, "user_id": str(user_id)})
        return

    # Update last_active
    profile["last_active"] = now_iso()
    save_yaml(_profile_path(user_id), profile)

    # Check if tier expired
    if profile.get("tier_expires"):
        expires = datetime.fromisoformat(profile["tier_expires"])
        if datetime.now(timezone.utc) > expires:
            profile["tier"] = "free"
            profile["tier_expires"] = None
            save_yaml(_profile_path(user_id), profile)

    output_json({"exists": True, "profile": profile})


def cmd_set_tier(user_id, tier, days=30):
    """Set user tier to free or premium."""
    profile = load_yaml(_profile_path(user_id))
    if not profile.get("user_id"):
        output_error(f"User {user_id} not found. Create profile first.")
        return

    profile["tier"] = tier
    if tier == "premium":
        expires = datetime.now(timezone.utc) + timedelta(days=days)
        profile["tier_expires"] = expires.isoformat()
    else:
        profile["tier_expires"] = None

    save_yaml(_profile_path(user_id), profile)
    output_json({"status": "updated", "tier": tier, "tier_expires": profile["tier_expires"]})


def cmd_get_watchlist(user_id):
    """Get user's watchlist."""
    watchlist = load_yaml(_watchlist_path(user_id), default={"coins": []})
    output_json({"user_id": str(user_id), "watchlist": watchlist["coins"]})


def cmd_add_watchlist(user_id, coin):
    """Add a coin to user's watchlist."""
    coin = coin.upper()
    watchlist = load_yaml(_watchlist_path(user_id), default={"coins": []})

    # Check if already in watchlist
    existing = [c["symbol"] for c in watchlist["coins"]]
    if coin in existing:
        output_json({"status": "already_exists", "coin": coin})
        return

    # Check tier limit
    profile = load_yaml(_profile_path(user_id))
    tier = profile.get("tier", "free")
    max_coins = 50 if tier == "premium" else 5
    if len(watchlist["coins"]) >= max_coins:
        output_json({
            "status": "limit_reached",
            "coin": coin,
            "current": len(watchlist["coins"]),
            "max": max_coins,
            "tier": tier,
            "upgrade_message": "Upgrade to premium for up to 50 watchlist coins!" if tier == "free" else None,
        })
        return

    watchlist["coins"].append({"symbol": coin, "added": now_iso()})
    save_yaml(_watchlist_path(user_id), watchlist)
    output_json({"status": "added", "coin": coin, "total": len(watchlist["coins"])})


def cmd_remove_watchlist(user_id, coin):
    """Remove a coin from user's watchlist."""
    coin = coin.upper()
    watchlist = load_yaml(_watchlist_path(user_id), default={"coins": []})

    original_len = len(watchlist["coins"])
    watchlist["coins"] = [c for c in watchlist["coins"] if c["symbol"] != coin]

    if len(watchlist["coins"]) == original_len:
        output_json({"status": "not_found", "coin": coin})
        return

    save_yaml(_watchlist_path(user_id), watchlist)
    output_json({"status": "removed", "coin": coin, "total": len(watchlist["coins"])})


def main():
    parser = argparse.ArgumentParser(description="HyperWaifu User Manager")
    parser.add_argument("command", choices=[
        "create-profile", "get-profile", "set-tier",
        "get-watchlist", "add-watchlist", "remove-watchlist",
    ])
    parser.add_argument("--user-id", required=True)
    parser.add_argument("--username", default="unknown")
    parser.add_argument("--tier", choices=["free", "premium"])
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--coin", default=None)

    args = parser.parse_args()

    if args.command == "create-profile":
        cmd_create_profile(args.user_id, args.username)
    elif args.command == "get-profile":
        cmd_get_profile(args.user_id)
    elif args.command == "set-tier":
        if not args.tier:
            output_error("--tier is required for set-tier")
            sys.exit(1)
        cmd_set_tier(args.user_id, args.tier, args.days)
    elif args.command == "get-watchlist":
        cmd_get_watchlist(args.user_id)
    elif args.command == "add-watchlist":
        if not args.coin:
            output_error("--coin is required for add-watchlist")
            sys.exit(1)
        cmd_add_watchlist(args.user_id, args.coin)
    elif args.command == "remove-watchlist":
        if not args.coin:
            output_error("--coin is required for remove-watchlist")
            sys.exit(1)
        cmd_remove_watchlist(args.user_id, args.coin)


if __name__ == "__main__":
    main()
