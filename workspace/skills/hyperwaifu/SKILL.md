---
name: hyperwaifu
description: >
  Hyperliquid DEX trading data companion. Use when user asks about crypto prices,
  funding rates, open interest, volume, orderbook depth, price alerts, watchlists,
  market briefings, or account tier/subscription on Hyperliquid. Also use for
  creating/deleting alerts, managing watchlists, and generating market summaries.
metadata: { "openclaw": { "requires": { "bins": ["python3"], "env": [] } } }
---

# HyperWaifu Skill

## Overview
This skill provides Hyperliquid DEX market data, per-user alert management,
watchlist tracking, daily briefings, and tier-based access control via Python scripts.

All data comes from the Hyperliquid public API (no authentication needed for market data).

## User Identification
Every Telegram message includes the sender's user ID. Extract it from the message
context. Pass it as `--user-id` argument to all scripts that require it.

**On first interaction** with a new user, always run `user_manager.py create-profile`
to initialize their profile. Check with `get-profile` first — if `exists: false`,
create the profile.

---

## Available Scripts

All scripts are located at: `skills/hyperwaifu/scripts/`

### 1. Market Data: `market_data.py`
Fetches live data from Hyperliquid public API.

```bash
python3 skills/hyperwaifu/scripts/market_data.py price BTC
python3 skills/hyperwaifu/scripts/market_data.py price BTC ETH SOL
python3 skills/hyperwaifu/scripts/market_data.py funding BTC
python3 skills/hyperwaifu/scripts/market_data.py funding-all
python3 skills/hyperwaifu/scripts/market_data.py oi BTC
python3 skills/hyperwaifu/scripts/market_data.py top-movers
python3 skills/hyperwaifu/scripts/market_data.py top-movers 5
python3 skills/hyperwaifu/scripts/market_data.py top-volume
python3 skills/hyperwaifu/scripts/market_data.py top-volume 5
python3 skills/hyperwaifu/scripts/market_data.py orderbook ETH
python3 skills/hyperwaifu/scripts/market_data.py meta
```

Output: JSON to stdout. Parse the JSON and present it conversationally.

**When user asks about a price**, call `price`. Include the 24h change in your response.
**When user asks about funding**, call `funding`. Always mention both hourly AND annualized rates.
**For "what's hot?" or "what's moving?"**, use `top-movers` or `top-volume`.

### 2. User Manager: `user_manager.py`
Manages per-user profiles, watchlists, and settings.

```bash
python3 skills/hyperwaifu/scripts/user_manager.py create-profile --user-id 123456 --username "trader_bob"
python3 skills/hyperwaifu/scripts/user_manager.py get-profile --user-id 123456
python3 skills/hyperwaifu/scripts/user_manager.py set-tier --user-id 123456 --tier premium --days 30
python3 skills/hyperwaifu/scripts/user_manager.py get-watchlist --user-id 123456
python3 skills/hyperwaifu/scripts/user_manager.py add-watchlist --user-id 123456 --coin BTC
python3 skills/hyperwaifu/scripts/user_manager.py remove-watchlist --user-id 123456 --coin BTC
```

### 3. Alerts: `alerts.py`
Price and funding rate alerts. Supports one-shot and repeating alerts.

```bash
python3 skills/hyperwaifu/scripts/alerts.py create --user-id 123456 --coin BTC --type price_above --value 100000
python3 skills/hyperwaifu/scripts/alerts.py create --user-id 123456 --coin ETH --type funding_above --value 0.0001 --repeat
python3 skills/hyperwaifu/scripts/alerts.py list --user-id 123456
python3 skills/hyperwaifu/scripts/alerts.py delete --user-id 123456 --alert-id a1b2c3d4
python3 skills/hyperwaifu/scripts/alerts.py check-all
```

Alert types: `price_above`, `price_below`, `funding_above`, `funding_below`

**Before creating an alert**, check tier limits with `tier_manager.py check --feature alerts`.
**When listing alerts**, clearly show each alert's coin, type, target value, and ID.
**To delete**, you need the alert ID from the list.

### 4. Tier Manager: `tier_manager.py`
Checks and enforces subscription tier limits.

```bash
python3 skills/hyperwaifu/scripts/tier_manager.py check --user-id 123456 --feature alerts
python3 skills/hyperwaifu/scripts/tier_manager.py check --user-id 123456 --feature briefings
python3 skills/hyperwaifu/scripts/tier_manager.py check --user-id 123456 --feature orderbook
python3 skills/hyperwaifu/scripts/tier_manager.py increment --user-id 123456 --feature funding_checks
python3 skills/hyperwaifu/scripts/tier_manager.py status --user-id 123456
```

Features: `alerts`, `watchlist`, `funding_checks`, `oi_checks`, `top_checks`, `briefings`, `orderbook`, `price_checks`

**When a feature is gated** and the user is on free tier, mention they can upgrade.
Don't be pushy — mention it once, naturally.

### 5. Briefing: `briefing.py`
Daily market briefings based on user's watchlist.

```bash
python3 skills/hyperwaifu/scripts/briefing.py generate --user-id 123456
python3 skills/hyperwaifu/scripts/briefing.py generate-all
```

**For daily automated briefings**, `generate-all` is called by the heartbeat system.
**When a user asks for their briefing**, use `generate` with their user ID.

### 6. Payment: `payment.py`
Telegram Stars payment for premium upgrades.

```bash
python3 skills/hyperwaifu/scripts/payment.py send-invoice --user-id 123456 --chat-id 123456
python3 skills/hyperwaifu/scripts/payment.py confirm-payment --user-id 123456 --days 30
```

**When user asks to upgrade**, explain premium features, then call `send-invoice`.
**After a successful Telegram Stars payment**, call `confirm-payment` to activate.

---

## Response Formatting Guidelines

- **Prices**: always include $ symbol and 24h change percentage
- **Funding**: show hourly rate AND annualized rate
- **OI**: show USD value
- **Lists**: use monospace for numbers when listing multiple assets
- **Keep responses under 300 words** unless user asks for detail
- **Include NFA disclaimer** once per conversation, not every message
- **Be conversational** — you're a companion, not a data terminal

## Error Handling

- If a script returns `{"error": true, ...}`, relay the error message naturally
- If an asset is "not found", suggest the user check the coin name
- If rate limited, tell the user to try again in a moment
- If tier limit reached, explain the limit and mention premium upgrade option
