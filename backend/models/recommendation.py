from datetime import datetime
from sqlalchemy import BigInteger, String, DateTime, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class RecommendationOutput(Base):
    __tablename__ = "recommendation_output"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    portfolio_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("portfolio.id"), nullable=False)
    session_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("chat_session.id"), nullable=True)
    recommendation_type: Mapped[str] = mapped_column(String(30), nullable=False)
    input_data_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    output_data: Mapped[dict] = mapped_column(JSON, nullable=False)
    output_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    previous_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
