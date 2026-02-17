#!/usr/bin/env python3
"""Hyperliquid market data fetcher for HyperWaifu.

Usage:
    python3 market_data.py price BTC [ETH SOL ...]
    python3 market_data.py funding BTC
    python3 market_data.py funding-all
    python3 market_data.py oi BTC
    python3 market_data.py top-movers [N]
    python3 market_data.py top-volume [N]
    python3 market_data.py orderbook ETH
    python3 market_data.py meta
"""

import sys
from utils import api_post, output_json, output_error, fmt_price, fmt_pct, fmt_funding, fmt_volume, fmt_oi


def _get_meta_and_ctxs():
    """Fetch combined metadata + asset contexts. Returns (universe, ctxs) tuple."""
    data = api_post({"type": "metaAndAssetCtxs"})
    meta = data[0]
    ctxs = data[1]
    universe = meta["universe"]
    return universe, ctxs


def _get_all_mids():
    """Fetch all mid prices as dict."""
    return api_post({"type": "allMids"})


def _build_asset_map(universe, ctxs):
    """Build dict: coin_name -> {meta, ctx}."""
    result = {}
    for i, asset in enumerate(universe):
        if i < len(ctxs):
            result[asset["name"]] = {"meta": asset, "ctx": ctxs[i]}
    return result


def cmd_price(coins):
    """Get price + 24h change for one or more coins."""
    universe, ctxs = _get_meta_and_ctxs()
    asset_map = _build_asset_map(universe, ctxs)

    results = []
    for coin in coins:
        coin_upper = coin.upper()
        if coin_upper not in asset_map:
            results.append({"coin": coin_upper, "error": f"Asset {coin_upper} not found on Hyperliquid"})
            continue
        ctx = asset_map[coin_upper]["ctx"]
        mark_px = float(ctx["markPx"])
        prev_day_px = float(ctx["prevDayPx"])
        change_pct = ((mark_px - prev_day_px) / prev_day_px * 100) if prev_day_px != 0 else 0
        results.append({
            "coin": coin_upper,
            "price": fmt_price(ctx["markPx"]),
            "price_raw": mark_px,
            "change_24h": fmt_pct(change_pct),
            "change_24h_raw": round(change_pct, 2),
            "volume_24h": fmt_volume(ctx["dayNtlVlm"]),
            "funding_rate": fmt_funding(float(ctx["funding"])),
        })
    output_json({"command": "price", "results": results})


def cmd_funding(coin):
    """Get funding rate for a specific coin."""
    universe, ctxs = _get_meta_and_ctxs()
    asset_map = _build_asset_map(universe, ctxs)

    coin_upper = coin.upper()
    if coin_upper not in asset_map:
        output_error(f"Asset {coin_upper} not found on Hyperliquid")
        return
    ctx = asset_map[coin_upper]["ctx"]
    hourly = float(ctx["funding"])
    premium = float(ctx["premium"])
    output_json({
        "command": "funding",
        "coin": coin_upper,
        "funding_hourly": hourly,
        "funding_hourly_pct": f"{hourly * 100:.4f}%",
        "funding_annualized": f"{hourly * 8760 * 100:+.1f}%",
        "premium": f"{premium * 100:.4f}%",
        "open_interest": fmt_oi(ctx["openInterest"]),
        "mark_price": fmt_price(ctx["markPx"]),
    })


def cmd_funding_all():
    """Get all funding rates, sorted by absolute value."""
    universe, ctxs = _get_meta_and_ctxs()
    asset_map = _build_asset_map(universe, ctxs)

    funding_list = []
    for name, data in asset_map.items():
        ctx = data["ctx"]
        hourly = float(ctx["funding"])
        funding_list.append({
            "coin": name,
            "funding_hourly_pct": f"{hourly * 100:.4f}%",
            "funding_annualized": f"{hourly * 8760 * 100:+.1f}%",
            "open_interest": fmt_oi(ctx["openInterest"]),
        })
    funding_list.sort(key=lambda x: abs(float(x["funding_hourly_pct"].rstrip("%"))), reverse=True)
    output_json({"command": "funding-all", "results": funding_list[:20]})


def cmd_oi(coin):
    """Get open interest for a coin."""
    universe, ctxs = _get_meta_and_ctxs()
    asset_map = _build_asset_map(universe, ctxs)

    coin_upper = coin.upper()
    if coin_upper not in asset_map:
        output_error(f"Asset {coin_upper} not found on Hyperliquid")
        return
    ctx = asset_map[coin_upper]["ctx"]
    mark_px = float(ctx["markPx"])
    oi_coins = float(ctx["openInterest"])
    oi_usd = oi_coins * mark_px
    output_json({
        "command": "oi",
        "coin": coin_upper,
        "open_interest_coins": f"{oi_coins:,.2f}",
        "open_interest_usd": fmt_volume(str(oi_usd)),
        "mark_price": fmt_price(ctx["markPx"]),
        "volume_24h": fmt_volume(ctx["dayNtlVlm"]),
    })


def cmd_top_movers(n=10):
    """Get top N movers by 24h price change."""
    universe, ctxs = _get_meta_and_ctxs()
    asset_map = _build_asset_map(universe, ctxs)

    movers = []
    for name, data in asset_map.items():
        ctx = data["ctx"]
        mark_px = float(ctx["markPx"])
        prev_day_px = float(ctx["prevDayPx"])
        if prev_day_px == 0:
            continue
        change_pct = (mark_px - prev_day_px) / prev_day_px * 100
        movers.append({
            "coin": name,
            "price": fmt_price(ctx["markPx"]),
            "change_24h": fmt_pct(change_pct),
            "change_24h_raw": round(change_pct, 2),
            "volume_24h": fmt_volume(ctx["dayNtlVlm"]),
        })
    movers.sort(key=lambda x: abs(x["change_24h_raw"]), reverse=True)
    output_json({"command": "top-movers", "results": movers[:n]})


def cmd_top_volume(n=10):
    """Get top N assets by 24h volume."""
    universe, ctxs = _get_meta_and_ctxs()
    asset_map = _build_asset_map(universe, ctxs)

    volume_list = []
    for name, data in asset_map.items():
        ctx = data["ctx"]
        vol = float(ctx["dayNtlVlm"])
        mark_px = float(ctx["markPx"])
        prev_day_px = float(ctx["prevDayPx"])
        change_pct = ((mark_px - prev_day_px) / prev_day_px * 100) if prev_day_px != 0 else 0
        volume_list.append({
            "coin": name,
            "volume_24h": fmt_volume(ctx["dayNtlVlm"]),
            "volume_24h_raw": vol,
            "price": fmt_price(ctx["markPx"]),
            "change_24h": fmt_pct(change_pct),
        })
    volume_list.sort(key=lambda x: x["volume_24h_raw"], reverse=True)
    for item in volume_list:
        del item["volume_24h_raw"]
    output_json({"command": "top-volume", "results": volume_list[:n]})


def cmd_orderbook(coin):
    """Get L2 orderbook snapshot for a coin."""
    coin_upper = coin.upper()
    data = api_post({"type": "l2Book", "coin": coin_upper})
    if "levels" not in data:
        output_error(f"Could not fetch orderbook for {coin_upper}")
        return
    levels = data["levels"]
    bids = levels[0][:5] if len(levels) > 0 else []
    asks = levels[1][:5] if len(levels) > 1 else []

    best_bid = float(bids[0]["px"]) if bids else 0
    best_ask = float(asks[0]["px"]) if asks else 0
    spread = best_ask - best_bid if (best_bid and best_ask) else 0
    spread_pct = (spread / best_ask * 100) if best_ask else 0

    output_json({
        "command": "orderbook",
        "coin": coin_upper,
        "bids": [{"price": fmt_price(b["px"]), "size": b["sz"], "orders": b["n"]} for b in bids],
        "asks": [{"price": fmt_price(a["px"]), "size": a["sz"], "orders": a["n"]} for a in asks],
        "spread": fmt_price(str(spread)),
        "spread_pct": f"{spread_pct:.4f}%",
    })


def cmd_meta():
    """Get overall market summary."""
    universe, ctxs = _get_meta_and_ctxs()
    asset_map = _build_asset_map(universe, ctxs)

    total_oi_usd = 0
    total_volume = 0
    for name, data in asset_map.items():
        ctx = data["ctx"]
        mark_px = float(ctx["markPx"])
        total_oi_usd += float(ctx["openInterest"]) * mark_px
        total_volume += float(ctx["dayNtlVlm"])

    output_json({
        "command": "meta",
        "total_assets": len(universe),
        "total_open_interest_usd": fmt_volume(str(total_oi_usd)),
        "total_volume_24h": fmt_volume(str(total_volume)),
    })


def main():
    if len(sys.argv) < 2:
        output_error("Usage: market_data.py <command> [args...]")
        sys.exit(1)

    command = sys.argv[1].lower()

    if command == "price":
        if len(sys.argv) < 3:
            output_error("Usage: market_data.py price <COIN> [COIN2 ...]")
            sys.exit(1)
        cmd_price(sys.argv[2:])

    elif command == "funding":
        if len(sys.argv) < 3:
            output_error("Usage: market_data.py funding <COIN>")
            sys.exit(1)
        cmd_funding(sys.argv[2])

    elif command == "funding-all":
        cmd_funding_all()

    elif command == "oi":
        if len(sys.argv) < 3:
            output_error("Usage: market_data.py oi <COIN>")
            sys.exit(1)
        cmd_oi(sys.argv[2])

    elif command == "top-movers":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
        cmd_top_movers(n)

    elif command == "top-volume":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
        cmd_top_volume(n)

    elif command == "orderbook":
        if len(sys.argv) < 3:
            output_error("Usage: market_data.py orderbook <COIN>")
            sys.exit(1)
        cmd_orderbook(sys.argv[2])

    elif command == "meta":
        cmd_meta()

    else:
        output_error(f"Unknown command: {command}. Available: price, funding, funding-all, oi, top-movers, top-volume, orderbook, meta")
        sys.exit(1)


if __name__ == "__main__":
    main()
