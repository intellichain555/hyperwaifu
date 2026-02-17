#!/usr/bin/env python3
"""Tier management and feature gating for HyperWaifu.

Usage:
    python3 tier_manager.py check --user-id 123 --feature alerts
    python3 tier_manager.py check --user-id 123 --feature briefings
    python3 tier_manager.py check --user-id 123 --feature orderbook
    python3 tier_manager.py status --user-id 123
    python3 tier_manager.py increment --user-id 123 --feature funding_checks
"""

import sys
import argparse
from datetime import datetime, timezone
from utils import (
    get_user_dir, load_yaml, save_yaml,
    output_json, output_error, now_iso, today_str,
)

# Feature limits by tier
TIER_LIMITS = {
    "free": {
        "alerts": 3,            # max active alerts
        "watchlist": 5,         # max watchlist coins
        "funding_checks": 10,   # per day
        "oi_checks": 5,         # per day
        "top_checks": 3,        # per day (top-movers, top-volume)
        "briefings": False,     # not available
        "orderbook": False,     # not available
        "price_checks": 999,    # effectively unlimited
    },
    "premium": {
        "alerts": 999,
        "watchlist": 50,
        "funding_checks": 999,
        "oi_checks": 999,
        "top_checks": 999,
        "briefings": True,
        "orderbook": True,
        "price_checks": 999,
    },
}


def _profile_path(user_id):
    return get_user_dir(user_id) / "profile.yaml"


def _usage_path(user_id):
    return get_user_dir(user_id) / "usage.yaml"


def _get_tier(user_id):
    profile = load_yaml(_profile_path(user_id))
    tier = profile.get("tier", "free")

    # Check expiry
    if tier == "premium" and profile.get("tier_expires"):
        expires = datetime.fromisoformat(profile["tier_expires"])
        if datetime.now(timezone.utc) > expires:
            profile["tier"] = "free"
            profile["tier_expires"] = None
            save_yaml(_profile_path(user_id), profile)
            return "free"
    return tier


def _get_usage(user_id):
    usage = load_yaml(_usage_path(user_id), default={"date": today_str()})
    # Reset daily counters if date changed
    if usage.get("date") != today_str():
        usage = {
            "date": today_str(),
            "funding_checks": 0,
            "oi_checks": 0,
            "top_checks": 0,
            "price_checks": 0,
        }
        save_yaml(_usage_path(user_id), usage)
    return usage


def cmd_check(user_id, feature):
    """Check if a user can use a feature."""
    tier = _get_tier(user_id)
    limits = TIER_LIMITS.get(tier, TIER_LIMITS["free"])

    limit = limits.get(feature)
    if limit is None:
        output_error(f"Unknown feature: {feature}")
        return

    # Boolean features (briefings, orderbook)
    if isinstance(limit, bool):
        output_json({
            "allowed": limit,
            "feature": feature,
            "tier": tier,
            "upgrade_message": f"Upgrade to premium to access {feature}!" if not limit else None,
        })
        return

    # Counter-based features
    usage = _get_usage(user_id)
    current = usage.get(feature, 0)

    output_json({
        "allowed": current < limit,
        "feature": feature,
        "tier": tier,
        "usage": current,
        "limit": limit,
        "remaining": max(0, limit - current),
        "upgrade_message": f"You've used {current}/{limit} {feature} today. Upgrade to premium for unlimited!" if current >= limit else None,
    })


def cmd_increment(user_id, feature):
    """Increment usage counter for a feature."""
    usage = _get_usage(user_id)
    current = usage.get(feature, 0)
    usage[feature] = current + 1
    save_yaml(_usage_path(user_id), usage)
    output_json({"feature": feature, "new_count": usage[feature]})


def cmd_status(user_id):
    """Get full tier status for a user."""
    tier = _get_tier(user_id)
    limits = TIER_LIMITS.get(tier, TIER_LIMITS["free"])
    usage = _get_usage(user_id)
    profile = load_yaml(_profile_path(user_id))

    status = {
        "user_id": str(user_id),
        "tier": tier,
        "tier_expires": profile.get("tier_expires"),
        "limits": limits,
        "usage_today": usage,
    }
    output_json(status)


def main():
    parser = argparse.ArgumentParser(description="HyperWaifu Tier Manager")
    parser.add_argument("command", choices=["check", "status", "increment"])
    parser.add_argument("--user-id", required=True)
    parser.add_argument("--feature", default=None)

    args = parser.parse_args()

    if args.command == "check":
        if not args.feature:
            output_error("check requires --feature")
            sys.exit(1)
        cmd_check(args.user_id, args.feature)

    elif args.command == "increment":
        if not args.feature:
            output_error("increment requires --feature")
            sys.exit(1)
        cmd_increment(args.user_id, args.feature)

    elif args.command == "status":
        cmd_status(args.user_id)


if __name__ == "__main__":
    main()
