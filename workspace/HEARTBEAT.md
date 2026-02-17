# Heartbeat Tasks

## Check Price Alerts
Run the alert check script to scan all users' alerts against live market data:

```bash
python3 skills/hyperwaifu/scripts/alerts.py check-all
```

Parse the JSON output. For each triggered alert, send a Telegram message to the
corresponding user with the alert message. Use the user's chat to deliver the notification.

Format triggered alerts conversationally:
- Price alerts: "Hey! BTC just hit $100,234 — your $100K alert triggered! (~_^)"
- Funding alerts: "Heads up! ETH funding spiked to 0.05%/hr — your threshold was hit (o_O)"

## Monitor Extreme Funding
If any asset returned by `check-all` has funding rate above 0.05% hourly (>438% annualized)
or below -0.05% hourly, note it internally. Mention it to the next user who asks about
funding or market conditions.
