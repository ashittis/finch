from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from services import portfolio_service
from services.price_service import fetch_price_for_asset

router = APIRouter()


class AddAssetRequest(BaseModel):
    ticker: str
    quantity: int
    avgBuyPrice: float
    assetType: str = "STOCK"


class RemoveAssetRequest(BaseModel):
    ticker: str
    quantity: int


@router.get("/holdings")
async def get_holdings(db: AsyncSession = Depends(get_db)):
    return await portfolio_service.get_holdings(db)


@router.get("/summary")
async def get_summary(db: AsyncSession = Depends(get_db)):
    return await portfolio_service.get_summary(db)


@router.get("/growth")
async def get_growth(
    range: str = Query("1W", pattern="^(1D|1W|1M|3M|6M|1Y|ALL)$"),
    db: AsyncSession = Depends(get_db),
):
    data = await portfolio_service.get_growth(db, range)
    # If no price data exists, fetch prices for all holdings first
    if not data:
        assets = await portfolio_service.get_assets(db)
        for a in assets:
            asset_type = getattr(a, "asset_type", "STOCK")
            await fetch_price_for_asset(db, a.ticker, asset_type)
        await db.commit()
        data = await portfolio_service.get_growth(db, range)
    return data


@router.get("/allocation")
async def get_allocation(db: AsyncSession = Depends(get_db)):
    return await portfolio_service.get_allocation(db)


@router.get("/assets")
async def get_assets(db: AsyncSession = Depends(get_db)):
    assets = await portfolio_service.get_assets(db)
    return [
        {
            "id": a.id,
            "ticker": a.ticker,
            "quantity": a.quantity,
            "avgBuyPrice": a.avg_buy_price,
            "currentPrice": a.current_price,
        }
        for a in assets
    ]


@router.get("/assets/detailed")
async def get_assets_detailed(db: AsyncSession = Depends(get_db)):
    return await portfolio_service.get_holdings(db)


@router.post("/assets")
async def add_asset(req: AddAssetRequest, db: AsyncSession = Depends(get_db)):
    return await portfolio_service.add_asset(db, req.ticker, req.quantity, req.avgBuyPrice, req.assetType)


@router.delete("/assets")
async def remove_asset(req: RemoveAssetRequest, db: AsyncSession = Depends(get_db)):
    try:
        return await portfolio_service.remove_asset(db, req.ticker, req.quantity)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/refresh-prices")
async def refresh_prices(db: AsyncSession = Depends(get_db)):
    """Fetch and store latest prices for all portfolio holdings."""
    import math
    from sqlalchemy import update
    from models.portfolio import PortfolioAsset

    assets = await portfolio_service.get_assets(db)
    results = []
    for a in assets:
        asset_type = getattr(a, "asset_type", "STOCK")
        try:
            result = await fetch_price_for_asset(db, a.ticker, asset_type)
            price = result.get("currentPrice") if result else None
            # Filter out NaN and None
            if price is not None and not math.isnan(price):
                await db.execute(
                    update(PortfolioAsset)
                    .where(PortfolioAsset.id == a.id)
                    .values(current_price=price)
                )
                results.append({"ticker": a.ticker, "price": round(price, 2), "status": "ok"})
            else:
                results.append({"ticker": a.ticker, "price": None, "status": "no_data"})
        except Exception as e:
            results.append({"ticker": a.ticker, "price": None, "status": f"error: {e}"})
    return {"refreshed": len(results), "results": results}


@router.get("/prices/{ticker}")
async def get_price(ticker: str, db: AsyncSession = Depends(get_db)):
    # For now, return from portfolio asset's current_price
    assets = await portfolio_service.get_assets(db)
    for a in assets:
        if a.ticker.upper() == ticker.upper():
            return {
                "ticker": a.ticker,
                "currentPrice": a.current_price or a.avg_buy_price,
                "status": "ok",
            }
    return {"ticker": ticker.upper(), "currentPrice": None, "status": "not_found"}
