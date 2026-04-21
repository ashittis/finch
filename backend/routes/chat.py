import json
import asyncio

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from services import chat_service

router = APIRouter()


class SendMessageRequest(BaseModel):
    message: str
    mode: str = "standard"
    # Backwards compat: if old client sends enableDebate=true, map to debate mode
    enableDebate: bool = False


@router.post("/sessions")
async def create_session(db: AsyncSession = Depends(get_db)):
    return await chat_service.create_session(db)


@router.get("/sessions")
async def get_sessions(db: AsyncSession = Depends(get_db)):
    return await chat_service.get_sessions(db)


@router.post("/sessions/{session_id}/messages")
async def send_message(
    session_id: int, req: SendMessageRequest, db: AsyncSession = Depends(get_db)
):
    # Backwards compat
    mode = req.mode
    if req.enableDebate and mode == "standard":
        mode = "debate"
    try:
        return await chat_service.send_message(db, session_id, req.message, mode)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/sessions/{session_id}/messages/stream")
async def send_message_stream(
    session_id: int, req: SendMessageRequest, db: AsyncSession = Depends(get_db)
):
    """SSE endpoint that streams AI response word by word."""
    mode = req.mode
    if req.enableDebate and mode == "standard":
        mode = "debate"

    async def event_generator():
        try:
            async for event in chat_service.send_message_stream(db, session_id, req.message, mode):
                yield f"data: {json.dumps(event)}\n\n"
        except ValueError as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': 'Internal error'})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/sessions/{session_id}/messages")
async def get_messages(session_id: int, db: AsyncSession = Depends(get_db)):
    return await chat_service.get_messages(db, session_id)


@router.get("/sessions/{session_id}/integrity")
async def verify_integrity(session_id: int, db: AsyncSession = Depends(get_db)):
    return await chat_service.verify_integrity(db, session_id)
