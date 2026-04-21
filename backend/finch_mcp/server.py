"""
Finch MCP Server — exposes portfolio tools via Model Context Protocol.

Tools available:
  - get_portfolio_summary     Returns current portfolio summary (value, P/L, etc.)
  - get_holdings              Returns all holdings with prices and allocations
  - get_stock_price           Fetches current price for any ticker
  - search_news               Searches recent financial news
  - search_knowledge          Searches the investment knowledge base (BM25)
  - calculate_risk_metrics    Computes portfolio risk metrics
  - simulate_scenario         Simulates a market scenario impact

The server is mounted as an SSE endpoint at /mcp in main.py,
so external MCP clients (Claude Desktop, etc.) can connect to it.
"""
import asyncio
import json
from typing import Any

from mcp.server.fastmcp import FastMCP

mcp_server = FastMCP("finch")


# ─── Tool: Get Portfolio Summary ─────────────────────────────────────────────

@mcp_server.tool()
async def get_portfolio_summary() -> dict:
    """
    Get the current portfolio summary including total value, invested amount,
    total gain/loss, and number of positions.
    """
    from database import async_session as AsyncSessionLocal
    from services import portfolio_service

    async with AsyncSessionLocal() as db:
        return await portfolio_service.get_summary(db)


# ─── Tool: Get Holdings ───────────────────────────────────────────────────────

@mcp_server.tool()
async def get_holdings() -> list[dict]:
    """
    Get all current portfolio holdings with prices, allocations, P/L, and asset types.
    Returns a list of holdings sorted by value.
    """
    from database import async_session as AsyncSessionLocal
    from services import portfolio_service

    async with AsyncSessionLocal() as db:
        holdings = await portfolio_service.get_holdings(db)
        return sorted(holdings, key=lambda h: h.get("value", 0), reverse=True)


# ─── Tool: Get Stock/Asset Price ──────────────────────────────────────────────

@mcp_server.tool()
async def get_asset_price(ticker: str, asset_type: str = "STOCK") -> dict:
    """
    Fetch the current price for any ticker symbol.

    Args:
        ticker: The ticker symbol (e.g., 'AAPL', 'GLD', 'TLT')
        asset_type: 'STOCK', 'GOLD', 'BOND', or 'COMMODITY'

    Returns:
        dict with ticker, currentPrice, and status
    """
    from database import async_session as AsyncSessionLocal
    from services.price_service import fetch_price_for_asset

    async with AsyncSessionLocal() as db:
        result = await fetch_price_for_asset(db, ticker.upper(), asset_type.upper())
        if result:
            return result
        return {"ticker": ticker.upper(), "currentPrice": None, "status": "unavailable"}


# ─── Tool: Search News ────────────────────────────────────────────────────────

@mcp_server.tool()
async def search_news(query: str = "", portfolio_only: bool = False) -> list[dict]:
    """
    Search recent financial news.

    Args:
        query: Optional search query to filter news
        portfolio_only: If True, only return news related to portfolio holdings

    Returns:
        List of news items with headline, source, summary, and related symbols
    """
    from database import async_session as AsyncSessionLocal
    from services import news_service, portfolio_service

    async with AsyncSessionLocal() as db:
        if portfolio_only:
            assets = await portfolio_service.get_assets(db)
            tickers = [a.ticker for a in assets]
            news = await news_service.get_portfolio_news(tickers)
        else:
            news = await news_service.get_market_news()

    if query:
        q = query.lower()
        news = [
            n for n in news
            if q in n.get("headline", "").lower() or q in n.get("summary", "").lower()
        ]

    return news[:10]


# ─── Tool: Search Knowledge Base ─────────────────────────────────────────────

@mcp_server.tool()
async def search_knowledge(query: str, top_k: int = 5) -> list[dict]:
    """
    Search the investment knowledge base using BM25 text search.
    Returns relevant investment principles, market concepts, and risk management docs.

    Args:
        query: The search query
        top_k: Number of results to return (max 10)

    Returns:
        List of knowledge documents with title and content
    """
    from ai import rag

    top_k = min(top_k, 10)
    results = rag.search(query, top_k=top_k)
    return [{"title": d.get("title", ""), "content": d.get("content", "")[:500]} for d in results]


# ─── Tool: Calculate Risk Metrics ────────────────────────────────────────────

@mcp_server.tool()
async def calculate_risk_metrics() -> dict:
    """
    Calculate portfolio risk metrics including concentration risk,
    sector exposure, asset type breakdown, and top/worst performers.

    Returns:
        dict with risk analysis data
    """
    from database import async_session as AsyncSessionLocal
    from services import portfolio_service

    async with AsyncSessionLocal() as db:
        holdings = await portfolio_service.get_holdings(db)

    if not holdings:
        return {"error": "No holdings in portfolio"}

    sectors: dict[str, float] = {}
    asset_types: dict[str, float] = {}
    for h in holdings:
        s = h.get("sector", "Unknown")
        at = h.get("assetType", "STOCK")
        sectors[s] = sectors.get(s, 0) + h.get("allocation", 0)
        asset_types[at] = asset_types.get(at, 0) + h.get("allocation", 0)

    top_holdings = sorted(holdings, key=lambda h: h.get("allocation", 0), reverse=True)[:5]
    best = sorted(holdings, key=lambda h: h.get("profitLossPercent", 0), reverse=True)[:3]
    worst = sorted(holdings, key=lambda h: h.get("profitLossPercent", 0))[:3]

    return {
        "totalPositions": len(holdings),
        "topConcentration": {
            "symbol": top_holdings[0]["symbol"] if top_holdings else None,
            "allocation": top_holdings[0]["allocation"] if top_holdings else 0,
        },
        "sectorBreakdown": sectors,
        "assetTypeBreakdown": asset_types,
        "top5Holdings": [{"symbol": h["symbol"], "allocation": h["allocation"]} for h in top_holdings],
        "bestPerformers": [{"symbol": h["symbol"], "pnlPercent": h.get("profitLossPercent", 0)} for h in best],
        "worstPerformers": [{"symbol": h["symbol"], "pnlPercent": h.get("profitLossPercent", 0)} for h in worst],
    }


# ─── Tool: Simulate Scenario ─────────────────────────────────────────────────

@mcp_server.tool()
async def simulate_scenario(drawdown_percent: float, affected_sectors: list[str] | None = None) -> dict:
    """
    Simulate the impact of a market scenario on the portfolio.

    Args:
        drawdown_percent: Portfolio decline percentage (e.g., -20 for a 20% crash)
        affected_sectors: Optional list of sectors affected (if None, applies to all)

    Returns:
        dict with before/after portfolio values and per-holding impacts
    """
    from database import async_session as AsyncSessionLocal
    from services import portfolio_service

    async with AsyncSessionLocal() as db:
        holdings = await portfolio_service.get_holdings(db)
        summary = await portfolio_service.get_summary(db)

    if not holdings:
        return {"error": "No holdings"}

    total_value = summary.get("totalValue", 0)
    impacts = []

    for h in holdings:
        sector = h.get("sector", "Unknown")
        if affected_sectors and sector not in affected_sectors:
            impact = 0.0  # Unaffected sector
        else:
            # Higher-allocation positions have amplified impact in scenarios
            impact = drawdown_percent * (1 + h.get("allocation", 0) / 100 * 0.5)

        new_value = h["value"] * (1 + impact / 100)
        impacts.append({
            "symbol": h["symbol"],
            "currentValue": h["value"],
            "estimatedValue": round(new_value, 2),
            "change": round(impact, 2),
            "valueChange": round(new_value - h["value"], 2),
        })

    total_new_value = sum(i["estimatedValue"] for i in impacts)

    return {
        "currentPortfolioValue": total_value,
        "estimatedPortfolioValue": round(total_new_value, 2),
        "portfolioChange": round(total_new_value - total_value, 2),
        "portfolioChangePercent": round((total_new_value - total_value) / total_value * 100 if total_value else 0, 2),
        "holdingImpacts": sorted(impacts, key=lambda x: x["change"]),
    }
