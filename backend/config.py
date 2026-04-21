from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    # Server
    PORT: int = 8080

    # MySQL
    DB_URL: str = "mysql+aiomysql://root:fowzan2744@localhost:3306/portfolio"
    DB_USER: str = "root"
    DB_PASSWORD: str = "fowzan2744"

    # Finnhub
    FINNHUB_API_KEY: str = ""
    NEWS_DAYS_BACK: int = 7

    # Gemini
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.0-flash"

    # Cache
    CACHE_TTL_MINUTES: int = 15

    # Chat limits
    CHAT_MAX_SESSION_MESSAGES: int = 100
    CHAT_MAX_SESSIONS_PER_PORTFOLIO: int = 20

    # Financial
    RISK_FREE_RATE: float = 0.045
    DCA_DEFAULT_MONTHS: int = 6

    # Price API
    PRICE_API_URL: str = "https://c4rm9elh30.execute-api.us-east-1.amazonaws.com/default/cachedPriceData"

    model_config = {
        "env_file": str(Path(__file__).resolve().parent.parent / ".env"),
        "env_file_encoding": "utf-8",
    }


settings = Settings()
