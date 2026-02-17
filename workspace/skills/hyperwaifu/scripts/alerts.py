#!/usr/bin/env python3
"""Alert engine for HyperWaifu. Create, list, delete, and check alerts.

Usage:
    python3 alerts.py create --user-id 123 --coin BTC --type price_above --value 100000
    python3 alerts.py create --user-id 123 --coin ETH --type funding_above --value 0.01 --repeat
    python3 alerts.py list --user-id 123
    python3 alerts.py delete --user-id 123 --alert-id a1b2c3d4
    python3 alerts.py check-all
"""

import sys
import argparse
from pathlib import Path
from utils import (
    get_user_dir, get_users_dir, load_yaml, save_yaml,
    api_post, output_json, output_error, now_iso, short_uuid,
    fmt_price, fmt_funding,
)

VALID_ALERT_TYPES = ["price_above", "price_below", "funding_above", "funding_below", "oi_change_pct"]


def _alerts_path(user_id):
    return get_user_dir(user_id) / "alerts.yaml"


def _profile_path(user_id):
    return get_user_dir(user_id) / "profile.yaml"


def _count_active_alerts(user_id):
    alerts_data = load_yaml(_alerts_path(user_id), default={"alerts": []})
    return len([a for a in alerts_data["alerts"] if not a.get("triggered", False)])


def cmd_create(user_id, coin, alert_type, value, repeat=False):
    """Create a new alert."""
    coin = coin.upper()

    if alert_type not in VALID_ALERT_TYPES:
        output_error(f"Invalid alert type: {alert_type}. Valid: {VALID_ALERT_TYPES}")
        return

    # Check tier limits
    profile = load_yaml(_profile_path(user_id))
    tier = profile.get("tier", "free")
    active_count = _count_active_alerts(user_id)
    max_alerts = 999 if tier == "premium" else 3

    if active_count >= max_alerts:
        output_json({
            "status": "limit_reached",
            "active_alerts": active_count,
            "max_alerts": max_alerts,
            "tier": tier,
            "upgrade_message": "Upgrade to premium for unlimited alerts!" if tier == "free" else None,
        })
        return

    alerts_data = load_yaml(_alerts_path(user_id), default={"alerts": []})

    alert = {
        "id": short_uuid(),
        "coin": coin,
        "type": alert_type,
        "value": float(value),
        "created": now_iso(),
        "triggered": False,
        "triggered_at": None,
        "repeat": repeat,
    }
    alerts_data["alerts"].append(alert)
    save_yaml(_alerts_path(user_id), alerts_data)

    output_json({"status": "created", "alert": alert})


def cmd_list(user_id):
    """List all alerts for a user."""
    alerts_data = load_yaml(_alerts_path(user_id), default={"alerts": []})
    active = [a for a in alerts_data["alerts"] if not a.get("triggered", False)]
    triggered = [a for a in alerts_data["alerts"] if a.get("triggered", False)]

    output_json({
        "user_id": str(user_id),
        "active_alerts": active,
        "triggered_alerts": triggered[-10:],  # last 10 triggered
        "active_count": len(active),
    })


def cmd_delete(user_id, alert_id):
    """Delete an alert by ID."""
    alerts_data = load_yaml(_alerts_path(user_id), default={"alerts": []})
    original_len = len(alerts_data["alerts"])
    alerts_data["alerts"] = [a for a in alerts_data["alerts"] if a["id"] != alert_id]

    if len(alerts_data["alerts"]) == original_len:
        output_json({"status": "not_found", "alert_id": alert_id})
        return

    save_yaml(_alerts_path(user_id), alerts_data)
    output_json({"status": "deleted", "alert_id": alert_id})


def cmd_check_all():
    """Check all users' alerts against live market data. Output triggered alerts."""
    users_dir = get_users_dir()
    if not users_dir.exists():
        output_json({"triggered": [], "checked": 0})
        return

    # Single API call for all market data
    data = api_post({"type": "metaAndAssetCtxs"})
    meta = data[0]
    ctxs = data[1]
    universe = meta["universe"]

    # Build lookup
    market = {}
    for i, asset in enumerate(universe):
        if i < len(ctxs):
            ctx = ctxs[i]
            market[asset["name"]] = {
                "markPx": float(ctx["markPx"]),
                "funding": float(ctx["funding"]),
                "openInterest": float(ctx["openInterest"]),
            }

    triggered_alerts = []
    total_checked = 0

    for user_dir in users_dir.iterdir():
        if not user_dir.is_dir():
            continue

        user_id = user_dir.name
        alerts_path = user_dir / "alerts.yaml"
        alerts_data = load_yaml(alerts_path, default={"alerts": []})
        modified = False

        for alert in alerts_data["alerts"]:
            if alert.get("triggered", False) and not alert.get("repeat", False):
                continue

            # Reset repeat alerts that were previously triggered
            if alert.get("triggered", False) and alert.get("repeat", False):
                alert["triggered"] = False
                alert["triggered_at"] = None

            total_checked += 1
            coin = alert["coin"]
            if coin not in market:
                continue

            coin_data = market[coin]
            alert_type = alert["type"]
            value = alert["value"]
            triggered = False
            current_value = None
            message = ""

            if alert_type == "price_above":
                current_value = coin_data["markPx"]
                if current_value >= value:
                    triggered = True
                    message = f"{coin} hit {fmt_price(str(current_value))} — above your target of {fmt_price(str(value))}"

            elif alert_type == "price_below":
                current_value = coin_data["markPx"]
                if current_value <= value:
                    triggered = True
                    message = f"{coin} dropped to {fmt_price(str(current_value))} — below your target of {fmt_price(str(value))}"

            elif alert_type == "funding_above":
                current_value = coin_data["funding"]
                if current_value >= value:
                    triggered = True
                    message = f"{coin} funding rate is {fmt_funding(current_value)} — above your threshold of {value * 100:.4f}%"

            elif alert_type == "funding_below":
                current_value = coin_data["funding"]
                if current_value <= value:
                    triggered = True
                    message = f"{coin} funding rate is {fmt_funding(current_value)} — below your threshold of {value * 100:.4f}%"

            if triggered:
                alert["triggered"] = True
                alert["triggered_at"] = now_iso()
                modified = True
                triggered_alerts.append({
                    "user_id": user_id,
                    "alert_id": alert["id"],
                    "coin": coin,
                    "type": alert_type,
                    "target_value": value,
                    "current_value": current_value,
                    "message": message,
                    "repeat": alert.get("repeat", False),
                })

        if modified:
            save_yaml(alerts_path, alerts_data)

    output_json({
        "triggered": triggered_alerts,
        "total_checked": total_checked,
        "total_triggered": len(triggered_alerts),
    })


def main():
    parser = argparse.ArgumentParser(description="HyperWaifu Alert Engine")
    parser.add_argument("command", choices=["create", "list", "delete", "check-all"])
    parser.add_argument("--user-id", default=None)
    parser.add_argument("--coin", default=None)
    parser.add_argument("--type", dest="alert_type", default=None)
    parser.add_argument("--value", type=float, default=None)
    parser.add_argument("--alert-id", default=None)
    parser.add_argument("--repeat", action="store_true", default=False)

    args = parser.parse_args()

    if args.command == "create":
        if not all([args.user_id, args.coin, args.alert_type, args.value is not None]):
            output_error("create requires: --user-id, --coin, --type, --value")
            sys.exit(1)
        cmd_create(args.user_id, args.coin, args.alert_type, args.value, args.repeat)

    elif args.command == "list":
        if not args.user_id:
            output_error("list requires: --user-id")
            sys.exit(1)
        cmd_list(args.user_id)

    elif args.command == "delete":
        if not all([args.user_id, args.alert_id]):
            output_error("delete requires: --user-id, --alert-id")
            sys.exit(1)
        cmd_delete(args.user_id, args.alert_id)

    elif args.command == "check-all":
        cmd_check_all()


if __name__ == "__main__":
    main()
