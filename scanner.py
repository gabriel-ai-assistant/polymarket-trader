"""Market scanner — finds mispriced opportunities on Polymarket."""

import asyncio
import logging
from dataclasses import dataclass
from typing import Optional

import httpx

from config import cfg

log = logging.getLogger(__name__)

GAMMA_MARKETS = f"{cfg.gamma_api}/markets"
MIN_VOLUME = 10_000  # $10k minimum volume


@dataclass
class Opportunity:
    market_id: str
    question: str
    volume: float
    yes_price: float
    no_price: float
    spread: float  # distance from 50/50 — lower = more uncertain
    url: str

    @property
    def midpoint(self) -> float:
        return (self.yes_price + self.no_price) / 2

    def __str__(self) -> str:
        return (f"[{self.yes_price:.0%}/{self.no_price:.0%}] "
                f"vol=${self.volume:,.0f} — {self.question[:80]}")


async def fetch_markets(limit: int = 100, offset: int = 0) -> list[dict]:
    """Fetch active markets from Gamma API."""
    params = {
        "active": "true",
        "closed": "false",
        "limit": limit,
        "offset": offset,
        "order": "volume",
        "ascending": "false",
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(GAMMA_MARKETS, params=params)
        resp.raise_for_status()
        return resp.json()


async def fetch_all_markets(max_pages: int = 5) -> list[dict]:
    """Paginate through markets."""
    all_markets: list[dict] = []
    for page in range(max_pages):
        batch = await fetch_markets(limit=100, offset=page * 100)
        if not batch:
            break
        all_markets.extend(batch)
    return all_markets


def parse_opportunity(m: dict) -> Optional[Opportunity]:
    """Parse a market dict into an Opportunity if it qualifies."""
    try:
        volume = float(m.get("volume", 0) or 0)
        if volume < MIN_VOLUME:
            return None

        # Get best yes/no prices from outcomes
        outcomes = m.get("outcomePrices", "")
        if not outcomes:
            return None

        # outcomePrices is a JSON string like '["0.55","0.45"]'
        import json
        prices = json.loads(outcomes) if isinstance(outcomes, str) else outcomes
        if len(prices) < 2:
            return None

        yes_price = float(prices[0])
        no_price = float(prices[1])
        spread = abs(yes_price - 0.5)

        return Opportunity(
            market_id=m.get("id", m.get("conditionId", "")),
            question=m.get("question", "Unknown"),
            volume=volume,
            yes_price=yes_price,
            no_price=no_price,
            spread=spread,
            url=f"https://polymarket.com/event/{m.get('slug', '')}",
        )
    except (ValueError, KeyError, TypeError) as e:
        log.debug(f"Skipping market: {e}")
        return None


async def scan(max_results: int = 20) -> list[Opportunity]:
    """Scan markets and return top opportunities ranked by closeness to 50/50.

    Markets near 50/50 with high volume are most likely to have exploitable edges
    since they represent maximum uncertainty.
    """
    markets = await fetch_all_markets()
    log.info(f"Fetched {len(markets)} markets")

    opportunities = []
    for m in markets:
        opp = parse_opportunity(m)
        if opp:
            opportunities.append(opp)

    # Sort by spread (closest to 50/50 first — most uncertain = most opportunity)
    opportunities.sort(key=lambda o: o.spread)
    return opportunities[:max_results]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    for opp in asyncio.run(scan()):
        print(opp)
