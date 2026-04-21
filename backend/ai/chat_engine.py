import re

from ai import gemini_client, rag
from services.ticker_map import TICKER_NAMES


def _extract_tickers(text: str) -> list[str]:
    """Extract ticker symbols mentioned in text."""
    found = []
    words = re.findall(r"\b[A-Z]{1,5}\b", text.upper())
    for w in words:
        if w in TICKER_NAMES:
            found.append(w)
    return list(set(found))


def _format_portfolio_context(portfolio_context: dict) -> str:
    """Format portfolio data into readable text for the prompt."""
    summary = portfolio_context.get("summary", {})
    holdings = portfolio_context.get("holdings", [])
    news = portfolio_context.get("news", [])

    lines = ["=== PORTFOLIO DATA ==="]
    lines.append(
        f"Total Value: ${summary.get('totalValue', 0):,.2f} | "
        f"Invested: ${summary.get('totalInvested', 0):,.2f} | "
        f"Gain: ${summary.get('totalGain', 0):,.2f} "
        f"({summary.get('totalGainPercent', 0):.1f}%)"
    )
    lines.append(f"Holdings: {summary.get('holdingsCount', 0)} positions")
    lines.append("")

    if holdings:
        lines.append("Holdings:")
        for h in holdings:
            lines.append(
                f"- {h['symbol']}: {h['shares']} shares @ ${h['avgCost']:.2f} → "
                f"${h['currentPrice']:.2f} (Value: ${h['value']:,.2f}, {h['allocation']:.1f}%)"
            )
        lines.append("")

    if news:
        lines.append("=== RELEVANT NEWS ===")
        for i, n in enumerate(news[:5], 1):
            symbols = ", ".join(n.get("relatedSymbols", []))
            lines.append(f"{i}. \"{n['headline']}\" ({n['publishedAt']}) [{symbols}]")
        lines.append("")

    return "\n".join(lines)


def _format_knowledge(docs: list[dict]) -> str:
    """Format RAG results into prompt text."""
    if not docs:
        return ""
    lines = ["=== RELEVANT FINANCIAL KNOWLEDGE ==="]
    for i, doc in enumerate(docs, 1):
        lines.append(f"{i}. [{doc['title']}] {doc['content'][:300]}...")
    return "\n".join(lines)


def _format_history(session_history: list[dict], max_messages: int = 5) -> str:
    """Format recent conversation history."""
    if not session_history:
        return ""
    recent = session_history[-max_messages:]
    lines = ["=== CONVERSATION HISTORY ==="]
    for msg in recent:
        role = msg.get("role", "USER")
        content = msg.get("content", "")[:200]
        prefix = "USER" if role == "USER" else "ASSISTANT"
        lines.append(f"{prefix}: {content}")
    return "\n".join(lines)


async def chat(
    query: str,
    portfolio_context: dict,
    session_history: list[dict] | None = None,
) -> dict:
    """RAG-enhanced chat: portfolio context + knowledge search + news → Gemini."""
    # 1. Search knowledge base (portfolio-aware hybrid RAG)
    holdings = portfolio_context.get("holdings", [])
    knowledge_docs = rag.search_with_portfolio(query, holdings=holdings, top_k=5)

    # 2. Extract mentioned tickers
    mentioned_tickers = _extract_tickers(query)

    # 3. Filter relevant news
    news = portfolio_context.get("news", [])
    if mentioned_tickers:
        relevant_news = [
            n for n in news
            if any(t in n.get("relatedSymbols", []) for t in mentioned_tickers)
        ]
        if not relevant_news:
            relevant_news = news[:3]
    else:
        relevant_news = news[:3]
    portfolio_context["news"] = relevant_news

    # 4. Build prompt
    system = (
        "You are Finch, an intelligent portfolio advisor chatbot. "
        "You provide helpful, specific advice based on the user's actual portfolio data. "
        "Be concise but thorough. Reference specific holdings when relevant. "
        "If you don't know something, say so honestly. "
        "Never recommend specific buy/sell actions without noting this is not financial advice."
    )

    portfolio_text = _format_portfolio_context(portfolio_context)
    knowledge_text = _format_knowledge(knowledge_docs)
    history_text = _format_history(session_history or [])

    prompt = f"""{system}

{portfolio_text}

{knowledge_text}

{history_text}

=== USER QUESTION ===
{query}

Respond in plain text. Be specific to this user's portfolio. Keep your response focused and actionable."""

    # 5. Call Gemini
    try:
        response = await gemini_client.generate_text(
            prompt=prompt,
            temperature=0.3,
            max_tokens=2048,
        )
    except Exception as e:
        response = (
            "I'm currently unable to connect to the AI service. "
            "Please try again in a moment. "
            f"Error: {str(e)}"
        )

    return {
        "response": response,
        "sources": {
            "knowledge_docs": len(knowledge_docs),
            "news_items": len(relevant_news),
            "mentioned_tickers": mentioned_tickers,
        },
    }
