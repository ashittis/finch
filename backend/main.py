import sys
from pathlib import Path
from contextlib import asynccontextmanager

# Ensure backend dir is on path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent))

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from database import create_tables

# Import models so they register with Base.metadata
import models  # noqa: F401


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: create tables
    await create_tables()
    print("Database tables created/verified.")
    # Preload RAG embeddings (cached to disk after first run)
    try:
        from ai.rag import preload
        preload()
        from ai.rag import get_document_count
        print(f"RAG loaded: {get_document_count()} documents with semantic embeddings.")
    except Exception as e:
        print(f"RAG preload warning: {e} (will use BM25 fallback)")
    yield
    # Shutdown
    print("Shutting down Finch backend.")


# Try to import MCP server (optional — gracefully skip if mcp not installed)
_mcp_app = None
try:
    from finch_mcp.server import mcp_server
    _mcp_app = mcp_server
except Exception:
    pass


app = FastAPI(
    title="Finch",
    description="Portfolio Management System API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
from routes.portfolio import router as portfolio_router  # noqa: E402
from routes.news import router as news_router  # noqa: E402
from routes.chat import router as chat_router  # noqa: E402
from routes.recommendations import router as recommendations_router  # noqa: E402
from routes.integrity import router as integrity_router  # noqa: E402

app.include_router(portfolio_router, prefix="/api/portfolio", tags=["Portfolio"])
app.include_router(news_router, prefix="/api/news", tags=["News"])
app.include_router(chat_router, prefix="/api/chat", tags=["Chat"])
app.include_router(recommendations_router, prefix="/api/recommendations", tags=["Recommendations"])
app.include_router(integrity_router, prefix="/api/integrity", tags=["Integrity"])

# Mount MCP server if available
if _mcp_app is not None:
    try:
        app.mount("/mcp", _mcp_app.sse_app())
        print("MCP server mounted at /mcp (SSE)")
    except Exception as e:
        print(f"MCP server mount skipped: {e}")


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "finch-backend"}


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=settings.PORT, reload=True)
