from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from services import integrity_service

router = APIRouter()


@router.get("/all")
async def verify_all(db: AsyncSession = Depends(get_db)):
    return await integrity_service.verify_all(db)
