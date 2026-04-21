from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.audit import PortfolioAuditLog
from models.chat import ChatMessage, ChatSession
from models.knowledge import KnowledgeDocument
from models.recommendation import RecommendationOutput
from services.hash_service import compute_audit_hash, compute_chat_hash, compute_content_hash


async def verify_portfolio_chain(db: AsyncSession) -> str:
    """Verify portfolio audit log hash chain."""
    try:
        result = await db.execute(
            select(PortfolioAuditLog).order_by(PortfolioAuditLog.id)
        )
        logs = result.scalars().all()
        if not logs:
            return "OK"

        for i, log in enumerate(logs):
            expected_prev = logs[i - 1].current_hash if i > 0 else "GENESIS"
            if log.previous_hash != expected_prev:
                return "FAILED"

            expected_hash = compute_audit_hash(
                log.portfolio_id, log.action, log.ticker,
                log.quantity, log.avg_buy_price, log.previous_hash,
            )
            if log.current_hash != expected_hash:
                return "FAILED"

        return "OK"
    except Exception:
        return "ERROR"


async def verify_chat_chains(db: AsyncSession) -> str:
    """Verify all chat session hash chains."""
    try:
        sessions_result = await db.execute(select(ChatSession))
        sessions = sessions_result.scalars().all()

        for session in sessions:
            result = await db.execute(
                select(ChatMessage)
                .where(ChatMessage.session_id == session.id)
                .order_by(ChatMessage.id)
            )
            messages = result.scalars().all()

            for i, msg in enumerate(messages):
                expected_prev = messages[i - 1].current_hash if i > 0 else "GENESIS"
                if msg.previous_hash != expected_prev:
                    return "FAILED"

                expected_hash = compute_chat_hash(
                    msg.session_id, msg.role, msg.content, msg.previous_hash,
                )
                if msg.current_hash != expected_hash:
                    return "FAILED"

        return "OK"
    except Exception:
        return "ERROR"


async def verify_knowledge(db: AsyncSession) -> str:
    """Verify knowledge document content hashes."""
    try:
        result = await db.execute(select(KnowledgeDocument))
        docs = result.scalars().all()
        if not docs:
            return "OK"

        for doc in docs:
            expected = compute_content_hash(doc.content)
            if doc.content_hash != expected:
                return "FAILED"

        return "OK"
    except Exception:
        return "ERROR"


async def verify_recommendations(db: AsyncSession) -> str:
    """Verify recommendation output hash chain."""
    try:
        result = await db.execute(
            select(RecommendationOutput).order_by(RecommendationOutput.id)
        )
        recs = result.scalars().all()
        if not recs:
            return "OK"

        for i, rec in enumerate(recs):
            if i > 0 and rec.previous_hash and rec.previous_hash != recs[i - 1].output_hash:
                return "FAILED"

        return "OK"
    except Exception:
        return "ERROR"


async def verify_all(db: AsyncSession) -> dict:
    """Verify all hash chains."""
    return {
        "portfolio": await verify_portfolio_chain(db),
        "chat": await verify_chat_chains(db),
        "knowledge": await verify_knowledge(db),
        "recommendations": await verify_recommendations(db),
        "verifiedAt": datetime.utcnow().isoformat(),
    }
