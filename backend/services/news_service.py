import time
from datetime import datetime, timedelta

import httpx

from config import settings

# In-memory cache: { key: (data, timestamp) }
_cache: dict[str, tuple[list[dict], float]] = {}
CACHE_TTL = settings.CACHE_TTL_MINUTES * 60  # seconds


def _relative_time(unix_ts: int) -> str:
    dt = datetime.utcfromtimestamp(unix_ts)
    diff = datetime.utcnow() - dt
    seconds = int(diff.total_seconds())
    if seconds < 60:
        return "just now"
    elif seconds < 3600:
        m = seconds // 60
        return f"{m} minute{'s' if m != 1 else ''} ago"
    elif seconds < 86400:
        h = seconds // 3600
        return f"{h} hour{'s' if h != 1 else ''} ago"
    else:
        d = seconds // 86400
        return f"{d} day{'s' if d != 1 else ''} ago"


def _parse_news_item(item: dict) -> dict:
    return {
        "id": str(item.get("id", "")),
        "headline": item.get("headline", ""),
        "source": item.get("source", ""),
        "publishedAt": _relative_time(item.get("datetime", 0)),
        "summary": item.get("summary", ""),
        "url": item.get("url", ""),
        "relatedSymbols": item.get("related", "").split(",") if item.get("related") else [],
        "thumbnail": item.get("image", ""),
    }


DEMO_NEWS = [
    {
        "id": "demo-1",
        "headline": "Markets Rally on Strong Earnings Reports",
        "source": "Finch News",
        "publishedAt": "2 hours ago",
        "summary": "Major indices climbed as tech companies reported better-than-expected quarterly earnings.",
        "url": "#",
        "relatedSymbols": ["AAPL", "MSFT", "GOOGL"],
        "thumbnail": "",
    },
    {
        "id": "demo-2",
        "headline": "Fed Signals Steady Rate Path Through 2026",
        "source": "Finch News",
        "publishedAt": "5 hours ago",
        "summary": "Federal Reserve officials indicated rates would remain stable, boosting investor confidence.",
        "url": "#",
        "relatedSymbols": [],
        "thumbnail": "",
    },
    {
        "id": "demo-3",
        "headline": "AI Chip Demand Drives Semiconductor Surge",
        "source": "Finch News",
        "publishedAt": "1 day ago",
        "summary": "NVIDIA and AMD shares jumped as data center spending continues to accelerate.",
        "url": "#",
        "relatedSymbols": ["NVDA", "AMD"],
        "thumbnail": "",
    },
    {
        "id": "demo-4",
        "headline": "Tesla Expands Manufacturing Capacity in Europe",
        "source": "Finch News",
        "publishedAt": "1 day ago",
        "summary": "Tesla announced new production lines at its Berlin Gigafactory to meet growing demand.",
        "url": "#",
        "relatedSymbols": ["TSLA"],
        "thumbnail": "",
    },
    {
        "id": "demo-5",
        "headline": "Apple Unveils Next-Generation Vision Products",
        "source": "Finch News",
        "publishedAt": "2 days ago",
        "summary": "Apple previewed upcoming spatial computing devices at a special event.",
        "url": "#",
        "relatedSymbols": ["AAPL"],
        "thumbnail": "",
    },
]


async def get_market_news() -> list[dict]:
    cache_key = "market_news"
    cached = _cache.get(cache_key)
    if cached and (time.time() - cached[1]) < CACHE_TTL and cached[0]:
        return cached[0]

    if not settings.FINNHUB_API_KEY:
        return DEMO_NEWS

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(
                "https://finnhub.io/api/v1/news",
                params={"category": "general", "token": settings.FINNHUB_API_KEY},
            )
            resp.raise_for_status()
            items = resp.json()
            news = [_parse_news_item(i) for i in items[:20]]
            if news:
                _cache[cache_key] = (news, time.time())
            return news
    except Exception as e:
        print(f"[NEWS] Market news fetch error: {e}")
        return DEMO_NEWS


async def get_portfolio_news(tickers: list[str]) -> list[dict]:
    if not tickers:
        return []

    cache_key = f"portfolio_news_{'_'.join(sorted(tickers))}"
    cached = _cache.get(cache_key)
    if cached and (time.time() - cached[1]) < CACHE_TTL:
        return cached[0]

    if not settings.FINNHUB_API_KEY:
        return [n for n in DEMO_NEWS if any(t in n["relatedSymbols"] for t in tickers)]

    today = datetime.utcnow().date()
    from_date = (today - timedelta(days=settings.NEWS_DAYS_BACK)).isoformat()
    to_date = today.isoformat()

    all_news = []
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            for ticker in tickers[:10]:  # Limit to avoid rate limits
                resp = await client.get(
                    "https://finnhub.io/api/v1/company-news",
                    params={
                        "symbol": ticker,
                        "from": from_date,
                        "to": to_date,
                        "token": settings.FINNHUB_API_KEY,
                    },
                )
                if resp.status_code == 200:
                    items = resp.json()
                    for item in items[:5]:
                        parsed = _parse_news_item(item)
                        if ticker not in parsed["relatedSymbols"]:
                            parsed["relatedSymbols"].append(ticker)
                        all_news.append(parsed)

        # Deduplicate by id
        seen = set()
        unique = []
        for n in all_news:
            if n["id"] not in seen:
                seen.add(n["id"])
                unique.append(n)

        _cache[cache_key] = (unique[:20], time.time())
        return unique[:20]
    except Exception:
        return [n for n in DEMO_NEWS if any(t in n["relatedSymbols"] for t in tickers)]
