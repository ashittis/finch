from datetime import datetime, timedelta
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from models.portfolio import Portfolio, PortfolioAsset
from models.audit import PortfolioAuditLog
from models.price import DailyPrice, IntradayPrice
from services.hash_service import compute_audit_hash
from services.ticker_map import get_ticker_name, get_ticker_sector

# Default portfolio ID (single-portfolio system)
DEFAULT_PORTFOLIO_ID = 1


async def get_or_create_portfolio(db: AsyncSession) -> Portfolio:
    result = await db.execute(select(Portfolio).where(Portfolio.id == DEFAULT_PORTFOLIO_ID))
    portfolio = result.scalar_one_or_none()
    if not portfolio:
        portfolio = Portfolio(created_at=datetime.utcnow())
        db.add(portfolio)
        await db.flush()
    return portfolio


async def get_assets(db: AsyncSession) -> list[PortfolioAsset]:
    portfolio = await get_or_create_portfolio(db)
    result = await db.execute(
        select(PortfolioAsset).where(PortfolioAsset.portfolio_id == portfolio.id)
    )
    return list(result.scalars().all())


async def get_holdings(db: AsyncSession) -> list[dict]:
    assets = await get_assets(db)
    total_value = sum(a.current_value for a in assets)

    holdings = []
    for a in assets:
        allocation = (a.current_value / total_value * 100) if total_value > 0 else 0
        price = a.current_price if a.current_price else a.avg_buy_price
        daily_change = 0.0
        daily_change_pct = 0.0

        holdings.append({
            "id": str(a.id),
            "symbol": a.ticker,
            "name": get_ticker_name(a.ticker),
            "shares": a.quantity,
            "avgCost": a.avg_buy_price,
            "currentPrice": price,
            "value": a.current_value,
            "allocation": round(allocation, 2),
            "dailyChange": round(daily_change, 2),
            "dailyChangePercent": round(daily_change_pct, 2),
            "profitLoss": round(a.profit_loss, 2),
            "profitLossPercent": round(a.profit_loss_percent, 2),
            "sector": get_ticker_sector(a.ticker),
            "assetType": getattr(a, "asset_type", "STOCK"),
        })
    return holdings


async def get_summary(db: AsyncSession) -> dict:
    assets = await get_assets(db)
    total_value = sum(a.current_value for a in assets)
    total_invested = sum(a.invested_value for a in assets)
    total_gain = total_value - total_invested
    total_gain_pct = (total_gain / total_invested * 100) if total_invested > 0 else 0

    return {
        "totalValue": round(total_value, 2),
        "totalInvested": round(total_invested, 2),
        "totalGain": round(total_gain, 2),
        "totalGainPercent": round(total_gain_pct, 2),
        "dailyChange": 0.0,
        "dailyChangePercent": 0.0,
        "holdingsCount": len(assets),
    }


async def get_allocation(db: AsyncSession) -> list[dict]:
    assets = await get_assets(db)
    total_value = sum(a.current_value for a in assets)
    if total_value == 0:
        return []

    return [
        {
            "name": a.ticker,
            "fullName": get_ticker_name(a.ticker),
            "value": round(a.current_value / total_value * 100, 2),
            "sector": get_ticker_sector(a.ticker),
            "assetType": getattr(a, "asset_type", "STOCK"),
        }
        for a in assets
    ]


async def get_growth(db: AsyncSession, range_type: str = "1W") -> list[dict]:
    assets = await get_assets(db)
    if not assets:
        return []

    tickers = [a.ticker for a in assets]
    quantities = {a.ticker: a.quantity for a in assets}

    if range_type == "1D":
        # Intraday: group into 15-min buckets
        since = datetime.utcnow() - timedelta(days=1)
        result = await db.execute(
            select(IntradayPrice)
            .where(IntradayPrice.ticker.in_(tickers), IntradayPrice.timestamp >= since)
            .order_by(IntradayPrice.timestamp)
        )
        prices = result.scalars().all()
        if not prices:
            return []

        buckets: dict[str, float] = {}
        for p in prices:
            bucket = p.timestamp.replace(minute=(p.timestamp.minute // 15) * 15, second=0, microsecond=0)
            key = bucket.isoformat()
            if key not in buckets:
                buckets[key] = 0
            if p.close:
                buckets[key] += p.close * quantities.get(p.ticker, 0)

        return [{"time": k, "value": round(v, 2)} for k, v in buckets.items()]
    else:
        # Map range to lookback days and max data points
        range_config = {
            "1W": (10, 5),
            "1M": (35, 22),
            "3M": (100, 65),
            "6M": (200, 130),
            "1Y": (380, 252),
            "ALL": (3650, 1000),
        }
        lookback_days, max_points = range_config.get(range_type, (10, 5))

        since = datetime.utcnow().date() - timedelta(days=lookback_days)
        result = await db.execute(
            select(DailyPrice)
            .where(DailyPrice.ticker.in_(tickers), DailyPrice.price_date >= since)
            .order_by(DailyPrice.price_date)
        )
        prices = result.scalars().all()
        if not prices:
            return []

        daily: dict[str, float] = {}
        for p in prices:
            key = p.price_date.isoformat()
            if key not in daily:
                daily[key] = 0
            if p.close:
                daily[key] += p.close * quantities.get(p.ticker, 0)

        items = [{"time": k, "value": round(v, 2)} for k, v in daily.items()]
        return items[-max_points:]


async def add_asset(
    db: AsyncSession, ticker: str, quantity: int, avg_buy_price: float, asset_type: str = "STOCK"
) -> dict:
    portfolio = await get_or_create_portfolio(db)
    ticker = ticker.upper()

    # Check if asset exists
    result = await db.execute(
        select(PortfolioAsset).where(
            PortfolioAsset.portfolio_id == portfolio.id,
            PortfolioAsset.ticker == ticker,
        )
    )
    asset = result.scalar_one_or_none()

    if asset:
        # Average the price
        total_qty = asset.quantity + quantity
        new_avg = (asset.avg_buy_price * asset.quantity + avg_buy_price * quantity) / total_qty
        asset.quantity = total_qty
        asset.avg_buy_price = round(new_avg, 4)
        if not asset.current_price:
            asset.current_price = avg_buy_price
    else:
        asset = PortfolioAsset(
            portfolio_id=portfolio.id,
            ticker=ticker,
            quantity=quantity,
            avg_buy_price=avg_buy_price,
            current_price=avg_buy_price,
            asset_type=asset_type.upper(),
            created_at=datetime.utcnow(),
        )
        db.add(asset)

    # Create audit log with hash chain
    await _create_audit_log(db, portfolio.id, "ADD", ticker, quantity, avg_buy_price)
    await db.flush()

    return {
        "id": str(asset.id),
        "symbol": asset.ticker,
        "name": get_ticker_name(asset.ticker),
        "shares": asset.quantity,
        "avgCost": asset.avg_buy_price,
        "currentPrice": asset.current_price or asset.avg_buy_price,
        "value": asset.current_value,
        "assetType": getattr(asset, "asset_type", "STOCK"),
    }


async def remove_asset(db: AsyncSession, ticker: str, quantity: int) -> dict:
    portfolio = await get_or_create_portfolio(db)
    ticker = ticker.upper()

    result = await db.execute(
        select(PortfolioAsset).where(
            PortfolioAsset.portfolio_id == portfolio.id,
            PortfolioAsset.ticker == ticker,
        )
    )
    asset = result.scalar_one_or_none()
    if not asset:
        raise ValueError(f"Asset {ticker} not found in portfolio")

    if quantity >= asset.quantity:
        await db.delete(asset)
        removed_qty = asset.quantity
    else:
        asset.quantity -= quantity
        removed_qty = quantity

    await _create_audit_log(db, portfolio.id, "REMOVE", ticker, removed_qty, asset.avg_buy_price)
    await db.flush()

    return {"message": f"Removed {removed_qty} shares of {ticker}"}


async def _create_audit_log(
    db: AsyncSession, portfolio_id: int, action: str, ticker: str, quantity: int, price: float
):
    # Get previous hash
    result = await db.execute(
        select(PortfolioAuditLog)
        .where(PortfolioAuditLog.portfolio_id == portfolio_id)
        .order_by(PortfolioAuditLog.id.desc())
        .limit(1)
    )
    last_log = result.scalar_one_or_none()
    previous_hash = last_log.current_hash if last_log else "GENESIS"

    current_hash = compute_audit_hash(portfolio_id, action, ticker, quantity, price, previous_hash)

    log = PortfolioAuditLog(
        portfolio_id=portfolio_id,
        action=action,
        ticker=ticker,
        quantity=quantity,
        avg_buy_price=price,
        timestamp=datetime.utcnow(),
        previous_hash=previous_hash,
        current_hash=current_hash,
    )
    db.add(log)
