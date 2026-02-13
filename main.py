#!/usr/bin/env python3
"""Polymarket Trading Bot CLI."""

import asyncio
import logging

import click
from rich.console import Console

console = Console()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


@click.group()
@click.option("--debug", is_flag=True, help="Enable debug logging")
def cli(debug: bool):
    """🏛️  Polymarket Trading Bot — scan, analyze, and trade prediction markets."""
    if debug:
        logging.getLogger().setLevel(logging.DEBUG)


@cli.command()
@click.option("-n", "--limit", default=20, help="Number of results")
def scan(limit: int):
    """Scan markets for mispriced opportunities."""
    from scanner import scan as do_scan

    console.print("[bold]Scanning markets...[/bold]")
    opps = asyncio.run(do_scan(limit))

    if not opps:
        console.print("[yellow]No opportunities found[/yellow]")
        return

    for i, o in enumerate(opps, 1):
        color = "green" if o.spread < 0.1 else "yellow"
        console.print(f"[{color}]{i:2}. {o}[/{color}]")
        console.print(f"    ID: {o.market_id}  |  {o.url}")


@cli.command()
@click.argument("market_id")
def analyze(market_id: str):
    """Analyze a specific market for edge."""
    from analyzer import analyze_market

    console.print(f"[bold]Analyzing market {market_id}...[/bold]")
    result = asyncio.run(analyze_market(market_id))

    if not result:
        console.print("[red]Analysis failed[/red]")
        return

    edge_color = "green" if result.abs_edge >= 0.05 else "yellow"
    console.print(f"\n[bold]{result.question}[/bold]")
    console.print(f"  Market YES price: {result.market_yes_price:.1%}")
    console.print(f"  Estimated prob:   {result.estimated_prob:.1%}")
    console.print(f"  [{edge_color}]Edge: {result.edge:+.1%}[/{edge_color}]")
    console.print(f"  Signal: [bold]{result.side}[/bold] ({result.confidence} confidence)")
    console.print(f"  Reasoning: {result.reasoning}")

    if result.news_snippets:
        console.print("\n[dim]News snippets:[/dim]")
        for s in result.news_snippets[:3]:
            console.print(f"  • {s[:120]}")


@cli.command()
@click.argument("market_id")
@click.argument("side", type=click.Choice(["YES", "NO"], case_sensitive=False))
@click.argument("amount", type=float)
@click.option("--price", type=float, help="Limit price (default: market price)")
@click.option("--dry-run", is_flag=True, help="Simulate without executing")
def trade(market_id: str, side: str, amount: float, price: float | None, dry_run: bool):
    """Place a trade on a market."""
    from trader import place_order
    from config import cfg

    if dry_run or not cfg.validate():
        console.print("[yellow]⚠️  Dry run mode (no API keys or --dry-run)[/yellow]")

    console.print(f"Placing {side.upper()} order for ${amount:.2f} on {market_id}...")
    result = place_order(market_id, side.upper(), amount, price)

    if result.success:
        console.print(f"[green]✅ {result.message}[/green]")
        console.print(f"   Order ID: {result.order_id}")
        console.print(f"   Amount: ${result.amount:.2f} @ {result.price:.2f}")
    else:
        console.print(f"[red]❌ {result.message}[/red]")


@cli.command()
def dashboard():
    """Show the trading dashboard."""
    from dashboard import show_dashboard
    asyncio.run(show_dashboard())


@cli.command()
def pnl():
    """Show P&L summary."""
    from trader import get_pnl_summary, get_trades

    s = get_pnl_summary()
    daily_color = "green" if s["daily_pnl"] >= 0 else "red"
    total_color = "green" if s["total_pnl"] >= 0 else "red"

    console.print("\n[bold]📊 P&L Summary[/bold]")
    console.print(f"  Daily P&L:  [{daily_color}]${s['daily_pnl']:+.2f}[/{daily_color}]")
    console.print(f"  Total P&L:  [{total_color}]${s['total_pnl']:+.2f}[/{total_color}]")
    console.print(f"  Total trades: {s['trade_count']}")

    trades = get_trades(5)
    if trades:
        console.print("\n[bold]Recent trades:[/bold]")
        for t in trades:
            console.print(
                f"  {t['timestamp'][:16]} | {t['side']:3} | "
                f"${t['amount']:.2f} @ {t['price']:.2f} | {t.get('status', '?')}"
            )


if __name__ == "__main__":
    cli()
