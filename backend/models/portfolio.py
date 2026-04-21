from datetime import datetime
from sqlalchemy import BigInteger, String, Integer, Float, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


class Portfolio(Base):
    __tablename__ = "portfolio"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    assets: Mapped[list["PortfolioAsset"]] = relationship(back_populates="portfolio", cascade="all, delete-orphan")


class PortfolioAsset(Base):
    __tablename__ = "portfolio_asset"
    __table_args__ = (UniqueConstraint("portfolio_id", "ticker", name="uq_portfolio_ticker"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    portfolio_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("portfolio.id"), nullable=False)
    ticker: Mapped[str] = mapped_column(String(10), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    avg_buy_price: Mapped[float] = mapped_column(Float, nullable=False)
    current_price: Mapped[float] = mapped_column(Float, nullable=True)
    asset_type: Mapped[str] = mapped_column(String(20), nullable=False, default="STOCK")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    portfolio: Mapped["Portfolio"] = relationship(back_populates="assets")

    @property
    def current_value(self) -> float:
        price = self.current_price if self.current_price else self.avg_buy_price
        return self.quantity * price

    @property
    def invested_value(self) -> float:
        return self.quantity * self.avg_buy_price

    @property
    def profit_loss(self) -> float:
        return self.current_value - self.invested_value

    @property
    def profit_loss_percent(self) -> float:
        if self.invested_value == 0:
            return 0.0
        return (self.profit_loss / self.invested_value) * 100
