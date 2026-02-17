#!/usr/bin/env python3
"""Telegram Stars payment integration for HyperWaifu.

Usage:
    python3 payment.py send-invoice --user-id 123456 --chat-id 123456
    python3 payment.py confirm-payment --user-id 123456 --days 30
"""

import sys
import os
import argparse
import requests
from utils import output_json, output_error

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"

PREMIUM_PRICE_STARS = 250  # ~$5 equivalent
PREMIUM_TITLE = "HyperWaifu Premium"
PREMIUM_DESCRIPTION = (
    "Unlimited alerts, daily market briefings, full orderbook data, "
    "expanded watchlist (50 coins), and priority responses. 30-day access."
)


def cmd_send_invoice(user_id, chat_id):
    """Send a Telegram Stars invoice to a user."""
    if not BOT_TOKEN:
        output_error("TELEGRAM_BOT_TOKEN not set in environment")
        return

    payload = {
        "chat_id": int(chat_id),
        "title": PREMIUM_TITLE,
        "description": PREMIUM_DESCRIPTION,
        "payload": f"premium_upgrade_{user_id}_{chat_id}",
        "provider_token": "",  # Empty string for Telegram Stars
        "currency": "XTR",     # Telegram Stars currency code
        "prices": [{"label": "Monthly Premium (30 days)", "amount": PREMIUM_PRICE_STARS}],
    }

    try:
        resp = requests.post(f"{TELEGRAM_API}/sendInvoice", json=payload, timeout=10)
        resp.raise_for_status()
        result = resp.json()
        if result.get("ok"):
            output_json({"status": "invoice_sent", "chat_id": chat_id, "amount": PREMIUM_PRICE_STARS})
        else:
            output_error(f"Telegram API error: {result.get('description', 'Unknown error')}")
    except requests.exceptions.RequestException as e:
        output_error(f"Failed to send invoice: {e}")


def cmd_confirm_payment(user_id, days=30):
    """Confirm payment and upgrade user tier. Called after successful_payment event."""
    # This delegates to user_manager for the actual tier update
    import subprocess
    script_dir = os.path.dirname(os.path.abspath(__file__))
    result = subprocess.run(
        [sys.executable, os.path.join(script_dir, "user_manager.py"),
         "set-tier", "--user-id", str(user_id), "--tier", "premium", "--days", str(days)],
        capture_output=True, text=True,
    )
    if result.returncode == 0:
        output_json({"status": "payment_confirmed", "user_id": str(user_id), "tier": "premium", "days": days})
    else:
        output_error(f"Failed to update tier: {result.stderr}")


def main():
    parser = argparse.ArgumentParser(description="HyperWaifu Payment Handler")
    parser.add_argument("command", choices=["send-invoice", "confirm-payment"])
    parser.add_argument("--user-id", required=True)
    parser.add_argument("--chat-id", default=None)
    parser.add_argument("--days", type=int, default=30)

    args = parser.parse_args()

    if args.command == "send-invoice":
        if not args.chat_id:
            # Default chat_id to user_id for DMs
            args.chat_id = args.user_id
        cmd_send_invoice(args.user_id, args.chat_id)

    elif args.command == "confirm-payment":
        cmd_confirm_payment(args.user_id, args.days)


if __name__ == "__main__":
    main()
