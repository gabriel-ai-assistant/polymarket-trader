"""CLI dashboard — Rich-powered terminal UI."""

import asyncio
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.layout import Layout
from rich.text import Text

from trader import get_trades, get_positions, get_pnl_summary
from scanner import scan

console = Console()


def render_pnl() -> Panel:
    """Render P&L summary panel."""
    s = get_pnl_summary()
    daily_color = "green" if s["daily_pnl"] >= 0 else "red"
    total_color = "green" if s["total_pnl"] >= 0 else "red"

    text = Text()
    text.append("Daily P&L:  ", style="bold")
    text.append(f"${s['daily_pnl']:+.2f}\n", style=daily_color)
    text.append("Total P&L:  ", style="bold")
    text.append(f"${s['total_pnl']:+.2f}\n", style=total_color)
    text.append("Trades:     ", style="bold")
    text.append(f"{s['trade_count']}")

    return Panel(text, title="📊 P&L Summary")


def render_positions() -> Table:
    """Render positions table."""
    table = Table(title="📈 Current Positions")
    table.add_column("Market", max_width=50)
    table.add_column("Side", justify="center")
    table.add_column("Size", justify="right")
    table.add_column("Avg Price", justify="right")
    table.add_column("Current", justify="right")
    table.add_column("P&L", justify="right")

    for p in get_positions():
        pnl = p.get("unrealized_pnl", 0)
        pnl_style = "green" if pnl >= 0 else "red"
        table.add_row(
            (p.get("question", "") or p["market_id"])[:50],
            p["side"],
            f"${p['size']:.2f}",
            f"{p['avg_price']:.2f}",
            f"{p.get('current_price', 0):.2f}",
            Text(f"${pnl:+.2f}", style=pnl_style),
        )

    if not get_positions():
        table.add_row("No positions", "", "", "", "", "")

    return table


def render_trades(limit: int = 10) -> Table:
    """Render recent trades table."""
    table = Table(title="🔄 Recent Trades")
    table.add_column("Time", max_width=19)
    table.add_column("Market", max_width=40)
    table.add_column("Side", justify="center")
    table.add_column("Amount", justify="right")
    table.add_column("Price", justify="right")
    table.add_column("Status", justify="center")

    for t in get_trades(limit):
        status_style = {
            "submitted": "yellow",
            "filled": "green",
            "dry_run": "dim",
            "failed": "red",
        }.get(t.get("status", ""), "white")
        table.add_row(
            t["timestamp"][:19],
            (t.get("question", "") or t["market_id"])[:40],
            t["side"],
            f"${t['amount']:.2f}",
            f"{t['price']:.2f}",
            Text(t.get("status", "unknown"), style=status_style),
        )

    if not get_trades(limit):
        table.add_row("No trades yet", "", "", "", "", "")

    return table


async def render_opportunities(limit: int = 10) -> Table:
    """Render top market opportunities."""
    table = Table(title="🎯 Top Opportunities")
    table.add_column("Market", max_width=50)
    table.add_column("YES", justify="right")
    table.add_column("NO", justify="right")
    table.add_column("Volume", justify="right")
    table.add_column("ID", max_width=12)

    try:
        opps = await scan(limit)
        for o in opps:
            table.add_row(
                o.question[:50],
                f"{o.yes_price:.0%}",
                f"{o.no_price:.0%}",
                f"${o.volume:,.0f}",
                o.market_id[:12],
            )
    except Exception as e:
        table.add_row(f"Error: {e}", "", "", "", "")

    return table


async def show_dashboard():
    """Display the full dashboard."""
    console.clear()
    console.print("[bold cyan]🏛️  Polymarket Trading Bot[/bold cyan]\n")

    console.print(render_pnl())
    console.print()
    console.print(render_positions())
    console.print()
    console.print(render_trades())
    console.print()
    console.print(await render_opportunities())


if __name__ == "__main__":
    asyncio.run(show_dashboard())
