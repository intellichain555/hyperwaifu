# HyperWaifu Tier Limits

## Free Tier
- Price checks: Unlimited
- Funding rate checks: 10/day
- Open interest checks: 5/day
- Top movers/volume: 3/day
- Active alerts: 3 max
- Watchlist: 5 coins max
- Daily briefings: Not available
- Orderbook depth: Not available

## Premium Tier ($5/month via Telegram Stars)
- Price checks: Unlimited
- Funding rate checks: Unlimited
- Open interest checks: Unlimited
- Top movers/volume: Unlimited
- Active alerts: Unlimited
- Watchlist: 50 coins max
- Daily briefings: Yes (08:00 UTC daily)
- Orderbook depth: Yes

## Upgrade Flow
1. User asks to upgrade or hits a limit
2. Explain premium benefits
3. Call `payment.py send-invoice` to send Telegram Stars payment
4. On successful payment, call `payment.py confirm-payment`
5. User gets 30 days of premium access
