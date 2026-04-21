import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models.recommendation import RecommendationOutput
from services import portfolio_service
from services.hash_service import compute_recommendation_input_hash, compute_recommendation_output_hash
from services.price_service import get_daily_prices
from ai import recommend_engine

router = APIRouter()


class RecommendationRequest(BaseModel):
    type: str | None = None
    monthlyInvestment: float = 500
    riskProfile: str | None = None


@router.post("/{rec_type}")
async def get_recommendation(rec_type: str, req: RecommendationRequest, db: AsyncSession = Depends(get_db)):
    holdings = await portfolio_service.get_holdings(db)
    if not holdings:
        raise HTTPException(status_code=400, detail="No holdings in portfolio")

    # Fetch price history for models that need it
    price_history = {}
    if rec_type.upper() in ("MPT", "RISK", "CORRELATION"):
        for h in holdings:
            prices = await get_daily_prices(db, h["symbol"], days=90)
            if prices:
                price_history[h["symbol"]] = prices

    result = await recommend_engine.generate_recommendation(
        rec_type=rec_type,
        holdings=holdings,
        price_history=price_history if price_history else None,
        monthly_investment=req.monthlyInvestment,
    )

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    # Store with hash chain
    portfolio = await portfolio_service.get_or_create_portfolio(db)
    input_payload = {"type": rec_type, "holdings": holdings, "monthly_investment": req.monthlyInvestment}
    input_hash = compute_recommendation_input_hash(input_payload)
    output_hash = compute_recommendation_output_hash(result["data"])

    # Get previous hash
    prev_result = await db.execute(
        select(RecommendationOutput)
        .where(RecommendationOutput.portfolio_id == portfolio.id)
        .order_by(RecommendationOutput.id.desc())
        .limit(1)
    )
    last_rec = prev_result.scalar_one_or_none()
    previous_hash = last_rec.output_hash if last_rec else "GENESIS"

    rec_output = RecommendationOutput(
        portfolio_id=portfolio.id,
        recommendation_type=result["type"],
        input_data_hash=input_hash,
        output_data=result["data"],
        output_hash=output_hash,
        previous_hash=previous_hash,
        created_at=datetime.utcnow(),
    )
    db.add(rec_output)
    await db.flush()

    return {
        "id": rec_output.id,
        "type": result["type"],
        "data": result["data"],
        "explanation": result.get("explanation", ""),
        "integrityVerified": True,
        "createdAt": rec_output.created_at.isoformat(),
    }


@router.get("/history")
async def get_history(db: AsyncSession = Depends(get_db)):
    portfolio = await portfolio_service.get_or_create_portfolio(db)
    result = await db.execute(
        select(RecommendationOutput)
        .where(RecommendationOutput.portfolio_id == portfolio.id)
        .order_by(RecommendationOutput.created_at.desc())
    )
    recs = result.scalars().all()
    return [
        {
            "id": r.id,
            "type": r.recommendation_type,
            "data": r.output_data,
            "createdAt": r.created_at.isoformat(),
        }
        for r in recs
    ]


@router.get("/integrity")
async def verify_integrity(db: AsyncSession = Depends(get_db)):
    from services.integrity_service import verify_recommendations
    status = await verify_recommendations(db)
    return {"status": status, "verifiedAt": datetime.utcnow().isoformat()}
