from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from services import news_service, portfolio_service

router = APIRouter()


@router.get("/market")
async def get_market_news():
    return await news_service.get_market_news()


@router.get("/portfolio")
async def get_portfolio_news(db: AsyncSession = Depends(get_db)):
    assets = await portfolio_service.get_assets(db)
    tickers = [a.ticker for a in assets]
    return await news_service.get_portfolio_news(tickers)
