"""News analyzer — estimates fair probability for a market question."""

import asyncio
import logging
import re
from dataclasses import dataclass

import httpx

from config import cfg
from scanner import fetch_markets, parse_opportunity

log = logging.getLogger(__name__)


@dataclass
class Analysis:
    market_id: str
    question: str
    market_yes_price: float
    estimated_prob: float
    edge: float  # estimated_prob - market_yes_price (positive = YES is underpriced)
    side: str  # "YES" or "NO"
    confidence: str  # "low", "medium", "high"
    reasoning: str
    news_snippets: list[str]

    @property
    def abs_edge(self) -> float:
        return abs(self.edge)

    def __str__(self) -> str:
        return (
            f"Market: {self.question[:80]}\n"
            f"  Market YES: {self.market_yes_price:.1%}\n"
            f"  Estimated:  {self.estimated_prob:.1%}\n"
            f"  Edge:       {self.edge:+.1%}\n"
            f"  Signal:     {self.side} ({self.confidence} confidence)\n"
            f"  Reasoning:  {self.reasoning[:120]}"
        )


async def search_news(query: str, num_results: int = 5) -> list[dict]:
    """Search for recent news about a topic using DuckDuckGo HTML."""
    clean = re.sub(r"[^\w\s]", "", query)[:100]
    url = "https://html.duckduckgo.com/html/"
    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
        try:
            resp = await client.post(url, data={"q": clean})
            # Parse simple snippets from HTML
            snippets = re.findall(
                r'class="result__snippet">(.*?)</a>', resp.text, re.DOTALL
            )
            results = []
            for s in snippets[:num_results]:
                text = re.sub(r"<.*?>", "", s).strip()
                if text:
                    results.append({"snippet": text})
            return results
        except Exception as e:
            log.warning(f"News search failed: {e}")
            return []


def estimate_probability(question: str, snippets: list[str]) -> tuple[float, str, str]:
    """Heuristic probability estimation from news snippets.

    Returns (probability, confidence, reasoning).

    This is a simple keyword-based heuristic. For production use,
    plug in an LLM (GPT-4, Claude) for much better estimates.
    """
    if not snippets:
        return 0.5, "low", "No news found — defaulting to 50/50"

    text = " ".join(snippets).lower()

    # Count positive vs negative signals
    positive_words = [
        "likely", "expected", "will", "confirmed", "approved", "passed",
        "agreed", "yes", "winning", "ahead", "leads", "surging", "certain",
    ]
    negative_words = [
        "unlikely", "rejected", "failed", "denied", "no", "losing",
        "behind", "trailing", "doubt", "uncertain", "collapsed",
    ]

    pos = sum(text.count(w) for w in positive_words)
    neg = sum(text.count(w) for w in negative_words)
    total = pos + neg

    if total == 0:
        return 0.5, "low", "News found but no clear directional signals"

    raw_prob = pos / total
    # Shrink toward 50% to be conservative
    prob = 0.5 + (raw_prob - 0.5) * 0.6

    confidence = "low" if total < 3 else ("medium" if total < 8 else "high")
    reasoning = f"Found {pos} positive and {neg} negative signals in {len(snippets)} snippets"

    return round(prob, 3), confidence, reasoning


async def analyze_market(market_id: str) -> Analysis | None:
    """Analyze a specific market by ID."""
    # Fetch market data
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(f"{cfg.gamma_api}/markets/{market_id}")
        if resp.status_code != 200:
            log.error(f"Market {market_id} not found")
            return None
        market = resp.json()

    opp = parse_opportunity(market)
    if not opp:
        log.warning("Could not parse market data")
        return None

    # Search for news
    news = await search_news(opp.question)
    snippets = [n["snippet"] for n in news]

    # Estimate probability
    prob, confidence, reasoning = estimate_probability(opp.question, snippets)

    edge = prob - opp.yes_price
    side = "YES" if edge > 0 else "NO"

    return Analysis(
        market_id=market_id,
        question=opp.question,
        market_yes_price=opp.yes_price,
        estimated_prob=prob,
        edge=edge,
        side=side,
        confidence=confidence,
        reasoning=reasoning,
        news_snippets=snippets,
    )


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)
    mid = sys.argv[1] if len(sys.argv) > 1 else ""
    if not mid:
        print("Usage: python analyzer.py <market_id>")
    else:
        result = asyncio.run(analyze_market(mid))
        print(result or "Analysis failed")
