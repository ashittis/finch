"""
Hybrid RAG: BM25 keyword search + Gemini semantic embeddings.

Retrieval pipeline:
  1. BM25 (keyword match) → top candidates
  2. Gemini embedding cosine similarity (semantic match) → top candidates
  3. Reciprocal Rank Fusion (RRF) to merge both rankings
  4. Return top_k fused results

Embeddings are cached to disk so they only compute once per knowledge base change.
Portfolio holdings can be injected as dynamic documents for portfolio-aware search.
"""
import json
import hashlib
import numpy as np
from pathlib import Path
from typing import Optional

from rank_bm25 import BM25Okapi

# ─── State ────────────────────────────────────────────────────────────────────

_bm25_index: BM25Okapi | None = None
_documents: list[dict] = []
_embeddings: np.ndarray | None = None  # shape: (num_docs, embed_dim)
_embed_client = None
_EMBED_MODEL = "gemini-embedding-001"
_CACHE_PATH = Path(__file__).resolve().parent.parent / "knowledge" / ".embeddings_cache.json"


# ─── Knowledge Base Loading ───────────────────────────────────────────────────

def _load_knowledge_base() -> list[dict]:
    """Load all knowledge documents from JSON files."""
    knowledge_dir = Path(__file__).resolve().parent.parent / "knowledge"
    docs = []
    for filepath in sorted(knowledge_dir.glob("*.json")):
        if filepath.name.startswith("."):
            continue
        with open(filepath, "r", encoding="utf-8") as f:
            items = json.load(f)
            docs.extend(items)
    return docs


def _tokenize(text: str) -> list[str]:
    """Simple whitespace tokenizer with lowercasing."""
    return text.lower().split()


def _doc_text(doc: dict) -> str:
    """Build searchable text from a document."""
    tags = doc.get("tags", "")
    if isinstance(tags, list):
        tags = " ".join(tags)
    return f"{doc.get('title', '')} {doc.get('content', '')} {tags}"


# ─── BM25 Index ──────────────────────────────────────────────────────────────

def _build_bm25_index():
    global _bm25_index, _documents
    _documents = _load_knowledge_base()
    corpus = [_tokenize(_doc_text(doc)) for doc in _documents]
    if corpus:
        _bm25_index = BM25Okapi(corpus)


def _bm25_search(query: str, top_k: int = 10) -> list[tuple[int, float]]:
    """Return (doc_index, score) pairs from BM25 search."""
    global _bm25_index, _documents
    if _bm25_index is None:
        _build_bm25_index()
    if not _bm25_index or not _documents:
        return []

    scores = _bm25_index.get_scores(_tokenize(query))
    scored = [(i, float(s)) for i, s in enumerate(scores) if s > 0]
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:top_k]


# ─── Semantic Embeddings ──────────────────────────────────────────────────────

def _get_embed_client():
    global _embed_client
    if _embed_client is None:
        from google import genai
        from config import settings
        _embed_client = genai.Client(api_key=settings.GEMINI_API_KEY)
    return _embed_client


def _compute_cache_hash(docs: list[dict]) -> str:
    """Hash of all doc texts to detect knowledge base changes."""
    text = "".join(_doc_text(d) for d in docs)
    return hashlib.md5(text.encode()).hexdigest()


def _load_cached_embeddings(expected_hash: str) -> np.ndarray | None:
    """Load embeddings from disk cache if hash matches."""
    if not _CACHE_PATH.exists():
        return None
    try:
        with open(_CACHE_PATH, "r", encoding="utf-8") as f:
            cache = json.load(f)
        if cache.get("hash") != expected_hash:
            return None
        return np.array(cache["embeddings"], dtype=np.float32)
    except Exception:
        return None


def _save_cached_embeddings(embeddings: np.ndarray, cache_hash: str):
    """Save embeddings to disk cache."""
    try:
        cache = {
            "hash": cache_hash,
            "model": _EMBED_MODEL,
            "embeddings": embeddings.tolist(),
        }
        with open(_CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump(cache, f)
    except Exception:
        pass  # Non-critical — will recompute next time


def _embed_texts(texts: list[str]) -> np.ndarray:
    """Embed a list of texts using Gemini embedding API. Batches of 100."""
    client = _get_embed_client()
    all_embeddings = []

    # API supports batching
    batch_size = 100
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]
        result = client.models.embed_content(
            model=_EMBED_MODEL,
            contents=batch,
        )
        for emb in result.embeddings:
            all_embeddings.append(emb.values)

    return np.array(all_embeddings, dtype=np.float32)


def _build_embeddings():
    """Build or load cached embeddings for all knowledge documents."""
    global _embeddings, _documents

    if not _documents:
        _documents = _load_knowledge_base()
    if not _documents:
        return

    cache_hash = _compute_cache_hash(_documents)

    # Try loading from cache
    cached = _load_cached_embeddings(cache_hash)
    if cached is not None and len(cached) == len(_documents):
        _embeddings = cached
        return

    # Compute fresh embeddings
    try:
        texts = [_doc_text(doc) for doc in _documents]
        _embeddings = _embed_texts(texts)
        _save_cached_embeddings(_embeddings, cache_hash)
    except Exception as e:
        print(f"[RAG] Embedding computation failed, falling back to BM25 only: {e}")
        _embeddings = None


def _cosine_similarity(query_vec: np.ndarray, doc_vecs: np.ndarray) -> np.ndarray:
    """Compute cosine similarity between query and all documents."""
    # Normalize
    query_norm = query_vec / (np.linalg.norm(query_vec) + 1e-10)
    doc_norms = doc_vecs / (np.linalg.norm(doc_vecs, axis=1, keepdims=True) + 1e-10)
    return doc_norms @ query_norm


def _semantic_search(query: str, top_k: int = 10) -> list[tuple[int, float]]:
    """Return (doc_index, score) pairs from semantic search."""
    global _embeddings

    if _embeddings is None:
        _build_embeddings()
    if _embeddings is None:
        return []  # Embedding unavailable, fall back to BM25 only

    try:
        query_emb = _embed_texts([query])[0]
        scores = _cosine_similarity(query_emb, _embeddings)
        scored = [(int(i), float(scores[i])) for i in range(len(scores)) if scores[i] > 0.1]
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]
    except Exception:
        return []


# ─── Reciprocal Rank Fusion ──────────────────────────────────────────────────

def _reciprocal_rank_fusion(
    *rankings: list[tuple[int, float]],
    k: int = 60,
) -> list[tuple[int, float]]:
    """
    Merge multiple rankings using RRF.
    Each ranking is a list of (doc_index, score).
    Returns merged (doc_index, fused_score) sorted by fused score desc.
    """
    fused_scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, (doc_idx, _) in enumerate(ranking):
            fused_scores[doc_idx] = fused_scores.get(doc_idx, 0) + 1.0 / (k + rank + 1)

    result = sorted(fused_scores.items(), key=lambda x: x[1], reverse=True)
    return result


# ─── Public API ───────────────────────────────────────────────────────────────

def search(query: str, top_k: int = 5) -> list[dict]:
    """
    Hybrid search: BM25 + semantic embeddings merged via RRF.
    Falls back to BM25-only if embeddings are unavailable.
    Returns top_k relevant knowledge documents.
    """
    global _documents
    if not _documents:
        _build_bm25_index()

    # Get candidates from both methods
    bm25_results = _bm25_search(query, top_k=top_k * 2)
    semantic_results = _semantic_search(query, top_k=top_k * 2)

    if semantic_results:
        # Hybrid: fuse both rankings
        fused = _reciprocal_rank_fusion(bm25_results, semantic_results)
    else:
        # Fallback: BM25 only
        fused = [(idx, score) for idx, score in bm25_results]

    # Return top_k documents
    results = []
    for doc_idx, _ in fused[:top_k]:
        if 0 <= doc_idx < len(_documents):
            results.append(_documents[doc_idx])
    return results


def search_with_portfolio(
    query: str,
    holdings: list[dict] | None = None,
    top_k: int = 5,
) -> list[dict]:
    """
    Enhanced search that includes portfolio holdings as dynamic documents.
    This makes queries like 'should I sell NVDA' return relevant results
    even if NVDA isn't mentioned in the static knowledge base.
    """
    # First, get standard knowledge results
    knowledge_results = search(query, top_k=top_k)

    if not holdings:
        return knowledge_results

    # Build dynamic portfolio docs and search them via BM25
    portfolio_docs = []
    for h in holdings:
        doc = {
            "title": f"Portfolio Holding: {h.get('symbol', '')}",
            "content": (
                f"{h.get('name', '')} ({h.get('symbol', '')}) - "
                f"Sector: {h.get('sector', 'Unknown')}, "
                f"Asset Type: {h.get('assetType', 'STOCK')}, "
                f"Shares: {h.get('shares', 0)}, "
                f"Avg Cost: {h.get('avgCost', 0):.2f}, "
                f"Current Price: {h.get('currentPrice', 0):.2f}, "
                f"Value: {h.get('value', 0):.2f}, "
                f"P/L: {h.get('profitLoss', 0):.2f} ({h.get('profitLossPercent', 0):.1f}%), "
                f"Allocation: {h.get('allocation', 0):.1f}%"
            ),
            "category": "portfolio",
            "tags": f"{h.get('symbol', '')} {h.get('name', '')} {h.get('sector', '')} {h.get('assetType', '')}",
        }
        portfolio_docs.append(doc)

    # Simple BM25 match on portfolio docs
    if portfolio_docs:
        corpus = [_tokenize(_doc_text(d)) for d in portfolio_docs]
        portfolio_bm25 = BM25Okapi(corpus)
        scores = portfolio_bm25.get_scores(_tokenize(query))
        scored = [(i, float(s)) for i, s in enumerate(scores) if s > 0]
        scored.sort(key=lambda x: x[1], reverse=True)

        # Prepend top matching portfolio docs (max 2)
        portfolio_hits = [portfolio_docs[i] for i, _ in scored[:2]]
        # Merge: portfolio hits first, then knowledge results (deduplicated)
        seen_titles = {d["title"] for d in portfolio_hits}
        for kr in knowledge_results:
            if kr["title"] not in seen_titles and len(portfolio_hits) < top_k:
                portfolio_hits.append(kr)
                seen_titles.add(kr["title"])
        return portfolio_hits

    return knowledge_results


def get_all_documents() -> list[dict]:
    """Return all knowledge documents."""
    global _documents
    if not _documents:
        _documents = _load_knowledge_base()
    return _documents


def get_document_count() -> int:
    """Return total number of knowledge documents."""
    return len(get_all_documents())


def preload():
    """Preload BM25 index and embeddings. Call on startup for faster first query."""
    _build_bm25_index()
    _build_embeddings()
