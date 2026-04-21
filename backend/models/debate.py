from datetime import datetime
from sqlalchemy import BigInteger, String, Text, Float, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class DebateRound(Base):
    __tablename__ = "debate_round"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("chat_session.id"), nullable=False)
    message_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("chat_message.id"), nullable=False)
    agent_role: Mapped[str] = mapped_column(String(20), nullable=False)  # BULL, BEAR, ANALYST, SYNTHESIZER
    perspective: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    evidence_used: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON array as text
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
