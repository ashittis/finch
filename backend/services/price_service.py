import asyncio
from datetime import datetime, date

import httpx
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.mysql import insert as mysql_insert

from config import settings
from models.price import DailyPrice, IntradayPrice

# Tickers that must use yfinance (gold, bonds, commodities)
YFINANCE_TICKERS = {
    "GLD", "GC=F", "IAU", "SGOL",          # Gold
    "TLT", "BND", "AGG", "SHY", "IEF",     # Bonds
    "SLV", "PSLV",                           # Silver
    "USO", "OIL",                            # Oil
}


def _sync_yfinance_fetch(ticker: str) -> dict | None:
    """Synchronous yfinance fetch — runs in thread executor."""
    try:
        import yfinance as yf
        t = yf.Ticker(ticker)
        hist = t.history(period="7d")
        if hist.empty:
            return None
        # Store daily prices
        daily_data = []
        for idx, row in hist.iterrows():
            daily_data.append({
                "date": idx.date(),
                "open": float(row["Open"]) if row["Open"] else None,
                "high": float(row["High"]) if row["High"] else None,
                "low": float(row["Low"]) if row["Low"] else None,
                "close": float(row["Close"]) if row["Close"] else None,
                "volume": int(row["Volume"]) if row["Volume"] else None,
            })
        latest = daily_data[-1] if daily_data else None
        return {
            "ticker": ticker.upper(),
            "currentPrice": latest["close"] if latest else None,
            "daily_data": daily_data,
            "status": "ok",
        }
    except Exception as e:
        return None


async def fetch_yfinance_price(db: AsyncSession, ticker: str) -> dict | None:
    """Fetch price via yfinance and store in DB. Used for gold, bonds, etc."""
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(None, _sync_yfinance_fetch, ticker)
    if not result:
        return None

    # Store daily prices via upsert
    for entry in result.get("daily_data", []):
        if not entry.get("close"):
            continue
        try:
            stmt = mysql_insert(DailyPrice).values(
                ticker=ticker.upper(),
                price_date=entry["date"],
                open=entry.get("open"),
                high=entry.get("high"),
                low=entry.get("low"),
                close=entry["close"],
                volume=entry.get("volume"),
            )
            stmt = stmt.on_duplicate_key_update(
                close=stmt.inserted.close,
                high=stmt.inserted.high,
                low=stmt.inserted.low,
                volume=stmt.inserted.volume,
            )
            await db.execute(stmt)
        except Exception:
            continue

    try:
        await db.flush()
    except Exception:
        await db.rollback()

    return {"ticker": ticker.upper(), "currentPrice": result["currentPrice"], "status": "ok"}


async def fetch_price_for_asset(db: AsyncSession, ticker: str, asset_type: str = "STOCK") -> dict | None:
    """Route to yfinance or AWS Lambda based on asset type."""
    ticker_upper = ticker.upper()
    if asset_type in ("GOLD", "BOND", "COMMODITY") or ticker_upper in YFINANCE_TICKERS:
        return await fetch_yfinance_price(db, ticker_upper)
    return await fetch_and_store_prices(db, ticker_upper)


async def fetch_and_store_prices(db: AsyncSession, ticker: str) -> dict | None:
    """Fetch price data from AWS Lambda and store in DB. Returns latest price info."""
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                settings.PRICE_API_URL,
                params={"ticker": ticker.upper()},
            )
            resp.raise_for_status()
            data = resp.json()
    except Exception:
        return None

    if not data:
        return None

    latest_close = None

    # The API returns { "ticker": "...", "price_data": { "open": [...], "close": [...], "timestamp": [...], ... } }
    price_data = data.get("price_data", data) if isinstance(data, dict) else None

    # Convert parallel arrays into list of row dicts
    entries = []
    if isinstance(price_data, dict) and "close" in price_data:
        timestamps = price_data.get("timestamp", [])
        closes = price_data.get("close", [])
        opens = price_data.get("open", [])
        highs = price_data.get("high", [])
        lows = price_data.get("low", [])
        volumes = price_data.get("volume", [])
        n = len(closes)
        for i in range(n):
            entries.append({
                "timestamp": timestamps[i] if i < len(timestamps) else None,
                "open": opens[i] if i < len(opens) else None,
                "high": highs[i] if i < len(highs) else None,
                "low": lows[i] if i < len(lows) else None,
                "close": closes[i] if i < len(closes) else None,
                "volume": volumes[i] if i < len(volumes) else None,
            })
    elif isinstance(data, list):
        entries = data

    import math

    # Track seen dates to avoid duplicate daily entries
    seen_dates = set()

    for entry in entries:
        ts = entry.get("timestamp") or entry.get("date")
        if not ts:
            continue

        close_val = entry.get("close")
        # Skip NaN values
        if close_val is not None and (isinstance(close_val, float) and math.isnan(close_val)):
            continue
        if close_val:
            latest_close = close_val

        try:
            if isinstance(ts, (int, float)):
                dt = datetime.utcfromtimestamp(ts)
            else:
                ts_str = str(ts).replace("Z", "").replace("+00:00", "")
                dt = datetime.fromisoformat(ts_str)

            # Use upsert (INSERT ON DUPLICATE KEY UPDATE) for both tables
            intraday_stmt = mysql_insert(IntradayPrice).values(
                ticker=ticker.upper(),
                open=entry.get("open"),
                high=entry.get("high"),
                low=entry.get("low"),
                close=close_val,
                volume=entry.get("volume"),
                timestamp=dt,
            )
            intraday_stmt = intraday_stmt.on_duplicate_key_update(
                close=intraday_stmt.inserted.close,
                high=intraday_stmt.inserted.high,
                low=intraday_stmt.inserted.low,
                volume=intraday_stmt.inserted.volume,
            )
            await db.execute(intraday_stmt)

            # Store one daily entry per date
            d = dt.date()
            if d not in seen_dates:
                seen_dates.add(d)
                daily_stmt = mysql_insert(DailyPrice).values(
                    ticker=ticker.upper(),
                    price_date=d,
                    open=entry.get("open"),
                    high=entry.get("high"),
                    low=entry.get("low"),
                    close=close_val,
                    volume=entry.get("volume"),
                )
                daily_stmt = daily_stmt.on_duplicate_key_update(
                    close=daily_stmt.inserted.close,
                    high=daily_stmt.inserted.high,
                    low=daily_stmt.inserted.low,
                    volume=daily_stmt.inserted.volume,
                )
                await db.execute(daily_stmt)
        except Exception:
            continue

    try:
        await db.flush()
    except Exception:
        await db.rollback()

    return {"ticker": ticker.upper(), "currentPrice": latest_close, "status": "ok"} if latest_close else None


async def get_latest_price(db: AsyncSession, ticker: str) -> float | None:
    """Get the most recent close price from DB."""
    # Try intraday first
    result = await db.execute(
        select(IntradayPrice.close)
        .where(IntradayPrice.ticker == ticker.upper())
        .order_by(IntradayPrice.timestamp.desc())
        .limit(1)
    )
    price = result.scalar_one_or_none()
    if price:
        return price

    # Fall back to daily
    result = await db.execute(
        select(DailyPrice.close)
        .where(DailyPrice.ticker == ticker.upper())
        .order_by(DailyPrice.price_date.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


async def get_daily_prices(db: AsyncSession, ticker: str, days: int = 90) -> list[dict]:
    """Get daily price history for a ticker."""
    result = await db.execute(
        select(DailyPrice)
        .where(DailyPrice.ticker == ticker.upper())
        .order_by(DailyPrice.price_date.desc())
        .limit(days)
    )
    prices = result.scalars().all()
    return [
        {
            "date": p.price_date.isoformat(),
            "open": p.open,
            "high": p.high,
            "low": p.low,
            "close": p.close,
            "volume": p.volume,
        }
        for p in reversed(prices)
    ]
