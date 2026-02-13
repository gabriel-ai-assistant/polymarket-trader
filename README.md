# 🏛️ Polymarket Trading Bot

A Python framework for scanning, analyzing, and trading on [Polymarket](https://polymarket.com) prediction markets.

## Features

- **Market Scanner** — Finds active markets with high volume near 50/50 odds (maximum uncertainty = maximum opportunity)
- **News Analyzer** — Searches for recent news and estimates fair probability using keyword heuristics
- **Trade Executor** — Places limit orders via CLOB API with Kelly criterion sizing and safety limits
- **P&L Tracker** — SQLite-backed trade history and position tracking
- **CLI Dashboard** — Rich terminal UI showing positions, P&L, orders, and opportunities

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Configure credentials
cp .env.example .env
# Edit .env with your Polymarket API credentials

# Scan for opportunities
python main.py scan

# Analyze a specific market
python main.py analyze <market_id>

# Place a trade (dry run without API keys)
python main.py trade <market_id> YES 25.00

# View dashboard
python main.py dashboard

# Check P&L
python main.py pnl
```

## Configuration

All config is loaded from `.env`:

| Variable | Description |
|---|---|
| `POLYMARKET_API_KEY` | Polymarket API key |
| `POLYMARKET_SECRET` | API secret |
| `POLYMARKET_PASSPHRASE` | API passphrase |
| `POLY_WALLET_ADDRESS` | Polygon wallet address |
| `POLY_PRIVATE_KEY` | Wallet private key |
| `MAX_BET_SIZE` | Maximum single bet (default: $50) |
| `MAX_DAILY_LOSS` | Stop-loss limit per day (default: $200) |
| `MIN_EDGE` | Minimum edge to trade (default: 5%) |
| `BANKROLL` | Total bankroll for Kelly sizing (default: $1000) |

## Architecture

```
main.py          → CLI entry point (Click)
├── scanner.py   → Market discovery (Gamma API)
├── analyzer.py  → News analysis & probability estimation
├── trader.py    → Order execution & P&L tracking (SQLite)
├── dashboard.py → Terminal dashboard (Rich)
└── config.py    → Environment configuration
```

## Safety

- **Dry run mode** — Runs without executing real trades when API keys are missing
- **Kelly criterion** — Half-Kelly sizing to limit risk
- **Max bet size** — Hard cap on individual trade size
- **Daily loss limit** — Stops trading after hitting daily loss threshold
- **All trades logged** — Full audit trail in SQLite

## Improving the Analyzer

The default analyzer uses simple keyword heuristics. For better results, integrate an LLM:

```python
# In analyzer.py, replace estimate_probability() with an LLM call:
# - Send the market question + news snippets to GPT-4/Claude
# - Ask for a probability estimate with reasoning
# - Parse the response
```

## Disclaimer

This is a framework for educational purposes. Trading on prediction markets involves real financial risk. Use at your own risk. Always start with small amounts and verify the bot's behavior in dry-run mode first.

## License

MIT
