#!/usr/bin/env python3
"""Daily market briefing generator for HyperWaifu.

Usage:
    python3 briefing.py generate --user-id 123456
    python3 briefing.py generate-all
"""

import sys
import argparse
from utils import (
    get_user_dir, get_users_dir, load_yaml,
    api_post, output_json, output_error,
    fmt_price, fmt_pct, fmt_funding, fmt_volume, fmt_oi,
)


def _build_market_data():
    """Fetch and build a lookup of all market data."""
    data = api_post({"type": "metaAndAssetCtxs"})
    meta = data[0]
    ctxs = data[1]
    universe = meta["universe"]

    market = {}
    for i, asset in enumerate(universe):
        if i < len(ctxs):
            ctx = ctxs[i]
            mark_px = float(ctx["markPx"])
            prev_day_px = float(ctx["prevDayPx"])
            change_pct = ((mark_px - prev_day_px) / prev_day_px * 100) if prev_day_px != 0 else 0
            funding = float(ctx["funding"])
            oi = float(ctx["openInterest"])

            market[asset["name"]] = {
                "price": fmt_price(ctx["markPx"]),
                "price_raw": mark_px,
                "change_24h": fmt_pct(change_pct),
                "change_24h_raw": round(change_pct, 2),
                "funding_hourly": f"{funding * 100:.4f}%",
                "funding_annualized": f"{funding * 8760 * 100:+.1f}%",
                "open_interest": fmt_oi(str(oi * mark_px)),
                "volume_24h": fmt_volume(ctx["dayNtlVlm"]),
                "volume_raw": float(ctx["dayNtlVlm"]),
            }
    return market


def _generate_briefing(user_id, market):
    """Generate a briefing for one user based on their watchlist."""
    watchlist = load_yaml(get_user_dir(user_id) / "watchlist.yaml", default={"coins": []})
    watched_coins = [c["symbol"] for c in watchlist.get("coins", [])]

    # Watchlist data
    watchlist_data = []
    for coin in watched_coins:
        if coin in market:
            watchlist_data.append({"coin": coin, **market[coin]})

    # Overall market stats
    all_coins = list(market.values())
    total_volume = sum(c["volume_raw"] for c in all_coins)

    # Top 5 movers
    sorted_movers = sorted(all_coins, key=lambda x: abs(x.get("change_24h_raw", 0)), reverse=True)
    # We need coin names for movers
    movers_with_names = sorted(
        [{"coin": k, **v} for k, v in market.items()],
        key=lambda x: abs(x["change_24h_raw"]),
        reverse=True,
    )
    top_movers = [
        {"coin": m["coin"], "change": m["change_24h"], "price": m["price"]}
        for m in movers_with_names[:5]
    ]

    # Extreme funding
    extreme_funding = sorted(
        [{"coin": k, **v} for k, v in market.items()],
        key=lambda x: abs(float(x["funding_hourly"].rstrip("%"))),
        reverse=True,
    )[:5]
    funding_highlights = [
        {"coin": f["coin"], "rate": f["funding_hourly"], "annualized": f["funding_annualized"]}
        for f in extreme_funding
    ]

    return {
        "user_id": str(user_id),
        "watchlist": watchlist_data,
        "market_summary": {
            "total_assets": len(market),
            "total_volume_24h": fmt_volume(str(total_volume)),
        },
        "top_movers": top_movers,
        "extreme_funding": funding_highlights,
    }


def cmd_generate(user_id):
    """Generate briefing for a single user."""
    profile = load_yaml(get_user_dir(user_id) / "profile.yaml")
    if not profile.get("user_id"):
        output_error(f"User {user_id} not found")
        return

    market = _build_market_data()
    briefing = _generate_briefing(user_id, market)
    output_json({"command": "generate", "briefing": briefing})


def cmd_generate_all():
    """Generate briefings for all premium users."""
    users_dir = get_users_dir()
    if not users_dir.exists():
        output_json({"command": "generate-all", "briefings": [], "count": 0})
        return

    market = _build_market_data()  # Single API call for all users
    briefings = []

    for user_dir in users_dir.iterdir():
        if not user_dir.is_dir():
            continue
        user_id = user_dir.name
        profile = load_yaml(user_dir / "profile.yaml")

        # Only premium users get automated briefings
        if profile.get("tier") != "premium":
            continue

        briefing = _generate_briefing(user_id, market)
        briefings.append(briefing)

    output_json({
        "command": "generate-all",
        "briefings": briefings,
        "count": len(briefings),
    })


def main():
    parser = argparse.ArgumentParser(description="HyperWaifu Daily Briefing Generator")
    parser.add_argument("command", choices=["generate", "generate-all"])
    parser.add_argument("--user-id", default=None)

    args = parser.parse_args()

    if args.command == "generate":
        if not args.user_id:
            output_error("generate requires --user-id")
            sys.exit(1)
        cmd_generate(args.user_id)

    elif args.command == "generate-all":
        cmd_generate_all()


if __name__ == "__main__":
    main()
