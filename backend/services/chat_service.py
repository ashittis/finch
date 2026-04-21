import json
from datetime import datetime
from typing import AsyncIterator

from sqlalchemy import case, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.chat import ChatSession, ChatMessage
from models.debate import DebateRound
from services.hash_service import compute_chat_hash, compute_content_hash
from services import portfolio_service, news_service
from ai import agent_modes


async def create_session(db: AsyncSession) -> dict:
    portfolio = await portfolio_service.get_or_create_portfolio(db)
    session = ChatSession(
        portfolio_id=portfolio.id,
        created_at=datetime.utcnow(),
    )
    db.add(session)
    await db.flush()
    return {
        "id": session.id,
        "portfolioId": session.portfolio_id,
        "title": session.title,
        "createdAt": session.created_at.isoformat(),
        "lastActiveAt": None,
    }


async def get_sessions(db: AsyncSession) -> list[dict]:
    portfolio = await portfolio_service.get_or_create_portfolio(db)
    result = await db.execute(
        select(ChatSession)
        .where(ChatSession.portfolio_id == portfolio.id)
        .order_by(case((ChatSession.last_active_at.is_(None), 1), else_=0), ChatSession.last_active_at.desc(), ChatSession.created_at.desc())
    )
    sessions = result.scalars().all()
    return [
        {
            "id": s.id,
            "portfolioId": s.portfolio_id,
            "title": s.title,
            "createdAt": s.created_at.isoformat(),
            "lastActiveAt": s.last_active_at.isoformat() if s.last_active_at else None,
        }
        for s in sessions
    ]


async def get_messages(db: AsyncSession, session_id: int) -> list[dict]:
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.timestamp)
    )
    messages = result.scalars().all()
    return [_format_message(m) for m in messages]


async def _gather_context(db: AsyncSession, session_id: int, content: str):
    """Collect portfolio context and session history."""
    holdings = await portfolio_service.get_holdings(db)
    summary = await portfolio_service.get_summary(db)
    assets = await portfolio_service.get_assets(db)
    tickers = [a.ticker for a in assets]
    news = await news_service.get_portfolio_news(tickers)

    portfolio_context = {
        "summary": summary,
        "holdings": holdings,
        "news": news,
    }

    history_msgs = await get_messages(db, session_id)
    session_history = [
        {"role": m["role"], "content": m["content"]}
        for m in history_msgs  # user message not yet saved at this point
    ]

    return portfolio_context, session_history


async def send_message(
    db: AsyncSession, session_id: int, content: str, mode: str = "standard"
) -> dict:
    # 1. Get session
    result = await db.execute(select(ChatSession).where(ChatSession.id == session_id))
    session = result.scalar_one_or_none()
    if not session:
        raise ValueError(f"Session {session_id} not found")

    # 2. Save user message with hash chain
    user_msg = await _save_message(db, session_id, "USER", content)

    # 3. Gather context (after saving user message)
    holdings = await portfolio_service.get_holdings(db)
    summary = await portfolio_service.get_summary(db)
    assets = await portfolio_service.get_assets(db)
    tickers = [a.ticker for a in assets]
    news = await news_service.get_portfolio_news(tickers)

    portfolio_context = {"summary": summary, "holdings": holdings, "news": news}

    history_msgs = await get_messages(db, session_id)
    session_history = [
        {"role": m["role"], "content": m["content"]}
        for m in history_msgs[:-1]  # exclude the just-saved user message
    ]

    # 4. Run selected agent mode
    ai_result = await agent_modes.run_mode(mode, content, portfolio_context, session_history)
    response_text = ai_result.get("response", "")

    # 5. Build metadata based on mode
    metadata: dict = {}
    if ai_result.get("sources"):
        metadata["sources"] = ai_result["sources"]
    metadata["mode"] = mode

    # Debate mode
    debate_data = None
    if mode == "debate":
        debate_data = {
            "bull": ai_result.get("bull"),
            "bear": ai_result.get("bear"),
            "analyst": ai_result.get("analyst"),
            "synthesis": ai_result.get("synthesis", ""),
        }
        metadata["debate"] = debate_data

    # Research mode
    if mode == "research":
        research_data = {
            "fundamental": ai_result.get("fundamental"),
            "technical": ai_result.get("technical"),
            "sentiment": ai_result.get("sentiment"),
            "synthesis": ai_result.get("synthesizer", {}).get("perspective", ""),
        }
        metadata["research"] = research_data

    # Risk mode
    if mode == "risk":
        metadata["risk"] = ai_result.get("risk")

    # Scenario mode
    if mode == "scenario":
        metadata["scenario"] = ai_result.get("scenario")

    # 6. Save assistant message
    assistant_msg = await _save_message(db, session_id, "ASSISTANT", response_text, metadata=metadata)

    # 7. Store debate rounds if applicable
    if mode == "debate" and debate_data:
        await _store_debate_rounds(db, session_id, user_msg["id"], ai_result)

    # 8. Update session
    if not session.title and content:
        session.title = content[:50]
    session.last_active_at = datetime.utcnow()
    await db.flush()

    response = {
        "userMessage": user_msg,
        "assistantMessage": {**assistant_msg},
    }
    if debate_data:
        response["assistantMessage"]["debate"] = debate_data
    if mode == "research" and "research" in metadata:
        response["assistantMessage"]["research"] = metadata["research"]
    if mode == "risk" and "risk" in metadata:
        response["assistantMessage"]["risk"] = metadata["risk"]
    if mode == "scenario" and "scenario" in metadata:
        response["assistantMessage"]["scenario"] = metadata["scenario"]

    return response


async def send_message_stream(
    db: AsyncSession, session_id: int, content: str, mode: str = "standard"
) -> AsyncIterator[dict]:
    """
    SSE streaming version. For standard/educator modes: streams word by word.
    For multi-agent modes (debate/research/risk/scenario): yields progress events then final result.
    """
    from ai import gemini_client, chat_engine, debate

    # Validate session
    result = await db.execute(select(ChatSession).where(ChatSession.id == session_id))
    session = result.scalar_one_or_none()
    if not session:
        raise ValueError(f"Session {session_id} not found")

    # Save user message
    user_msg = await _save_message(db, session_id, "USER", content)
    yield {"type": "user_message", "message": user_msg}

    # Gather context
    holdings = await portfolio_service.get_holdings(db)
    summary = await portfolio_service.get_summary(db)
    assets = await portfolio_service.get_assets(db)
    tickers = [a.ticker for a in assets]
    news = await news_service.get_portfolio_news(tickers)
    portfolio_context = {"summary": summary, "holdings": holdings, "news": news}

    history_msgs = await get_messages(db, session_id)
    session_history = [
        {"role": m["role"], "content": m["content"]}
        for m in history_msgs[:-1]
    ]

    if mode in ("standard", "educator"):
        # Stream the response word by word
        from ai.chat_engine import _format_portfolio_context, _format_knowledge, _format_history
        from ai import rag

        knowledge_docs = rag.search(content, top_k=5)
        portfolio_text = _format_portfolio_context(portfolio_context)
        knowledge_text = _format_knowledge(knowledge_docs)
        history_text = _format_history(session_history)

        if mode == "educator":
            system = (
                "You are a patient, knowledgeable INVESTMENT EDUCATOR. Explain concepts clearly, "
                "use simple language, relate examples to the user's portfolio holdings. "
                "Be encouraging, use markdown for structure."
            )
        else:
            system = (
                "You are Finch, an intelligent portfolio advisor chatbot. "
                "Provide helpful, specific advice based on the user's actual portfolio data. "
                "Be concise but thorough. Reference specific holdings when relevant. "
                "Never recommend specific buy/sell actions without noting this is not financial advice."
            )

        prompt = f"""{system}

{portfolio_text}

{knowledge_text}

{history_text}

=== USER QUESTION ===
{content}

Respond in plain text. Be specific to this user's portfolio. Keep your response focused and actionable."""

        full_text = ""
        try:
            async for chunk in gemini_client.generate_text_stream(prompt=prompt, temperature=0.3 if mode == "standard" else 0.5):
                full_text += chunk
                yield {"type": "chunk", "text": chunk}
        except Exception as e:
            full_text = f"I'm unable to connect to the AI service. Error: {e}"
            yield {"type": "chunk", "text": full_text}

        # Save full response
        metadata = {"mode": mode}
        assistant_msg = await _save_message(db, session_id, "ASSISTANT", full_text, metadata=metadata)
        yield {"type": "done", "message": assistant_msg}

    else:
        # Multi-agent modes: yield progress updates, then full result
        yield {"type": "status", "text": _get_mode_status(mode)}

        ai_result = await agent_modes.run_mode(mode, content, portfolio_context, session_history)
        response_text = ai_result.get("response", "")

        metadata: dict = {"mode": mode}
        debate_data = None

        if mode == "debate":
            debate_data = {
                "bull": ai_result.get("bull"),
                "bear": ai_result.get("bear"),
                "analyst": ai_result.get("analyst"),
                "synthesis": ai_result.get("synthesis", ""),
            }
            metadata["debate"] = debate_data

        if mode == "research":
            metadata["research"] = {
                "fundamental": ai_result.get("fundamental"),
                "technical": ai_result.get("technical"),
                "sentiment": ai_result.get("sentiment"),
                "synthesis": ai_result.get("synthesizer", {}).get("perspective", ""),
            }

        if mode == "risk":
            metadata["risk"] = ai_result.get("risk")

        if mode == "scenario":
            metadata["scenario"] = ai_result.get("scenario")

        assistant_msg = await _save_message(db, session_id, "ASSISTANT", response_text, metadata=metadata)

        if mode == "debate" and debate_data:
            await _store_debate_rounds(db, session_id, user_msg["id"], ai_result)

        final = {**assistant_msg}
        if debate_data:
            final["debate"] = debate_data
        if mode == "research" and "research" in metadata:
            final["research"] = metadata["research"]
        if mode == "risk" and "risk" in metadata:
            final["risk"] = metadata["risk"]
        if mode == "scenario" and "scenario" in metadata:
            final["scenario"] = metadata["scenario"]

        yield {"type": "done", "message": final}

    # Update session
    if not session.title and content:
        session.title = content[:50]
    session.last_active_at = datetime.utcnow()
    await db.flush()


def _get_mode_status(mode: str) -> str:
    return {
        "debate": "Running Bull, Bear, and Analyst agents in parallel...",
        "research": "Running Fundamental, Technical, and Sentiment research agents...",
        "risk": "Scanning portfolio risk metrics...",
        "scenario": "Simulating scenario impact on your portfolio...",
    }.get(mode, "Thinking...")


async def _save_message(
    db: AsyncSession,
    session_id: int,
    role: str,
    content: str,
    metadata: dict | None = None,
) -> dict:
    # Get previous hash
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.id.desc())
        .limit(1)
    )
    last_msg = result.scalar_one_or_none()
    previous_hash = last_msg.current_hash if last_msg else "GENESIS"

    current_hash = compute_chat_hash(session_id, role, content, previous_hash)

    msg = ChatMessage(
        session_id=session_id,
        role=role,
        content=content,
        timestamp=datetime.utcnow(),
        previous_hash=previous_hash,
        current_hash=current_hash,
        metadata_json=metadata,
    )
    db.add(msg)
    await db.flush()

    return _format_message(msg)


def _format_message(msg: ChatMessage) -> dict:
    result = {
        "id": msg.id,
        "role": msg.role,
        "content": msg.content,
        "timestamp": msg.timestamp.isoformat(),
        "currentHash": msg.current_hash,
        "previousHash": msg.previous_hash,
    }
    if msg.metadata_json:
        if "debate" in msg.metadata_json:
            result["debate"] = msg.metadata_json["debate"]
        if "research" in msg.metadata_json:
            result["research"] = msg.metadata_json["research"]
        if "risk" in msg.metadata_json:
            result["risk"] = msg.metadata_json["risk"]
        if "scenario" in msg.metadata_json:
            result["scenario"] = msg.metadata_json["scenario"]
        if "mode" in msg.metadata_json:
            result["mode"] = msg.metadata_json["mode"]
    return result


async def _store_debate_rounds(
    db: AsyncSession, session_id: int, message_id: int, ai_result: dict
):
    for role in ["bull", "bear", "analyst", "synthesizer"]:
        data = ai_result.get(role, {})
        if not data:
            continue
        perspective = data.get("perspective", "")
        round_entry = DebateRound(
            session_id=session_id,
            message_id=message_id,
            agent_role=role.upper(),
            perspective=perspective,
            confidence_score=data.get("confidenceScore", 0),
            evidence_used=json.dumps(data.get("evidence", [])),
            content_hash=compute_content_hash(perspective),
            created_at=datetime.utcnow(),
        )
        db.add(round_entry)


async def verify_integrity(db: AsyncSession, session_id: int) -> dict:
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.id)
    )
    messages = result.scalars().all()

    if not messages:
        return {"status": "OK", "sessionId": session_id, "verifiedAt": datetime.utcnow().isoformat()}

    for i, msg in enumerate(messages):
        expected_prev = messages[i - 1].current_hash if i > 0 else "GENESIS"
        if msg.previous_hash != expected_prev:
            return {"status": "FAILED", "sessionId": session_id, "verifiedAt": datetime.utcnow().isoformat()}

        expected_hash = compute_chat_hash(msg.session_id, msg.role, msg.content, msg.previous_hash)
        if msg.current_hash != expected_hash:
            return {"status": "FAILED", "sessionId": session_id, "verifiedAt": datetime.utcnow().isoformat()}

    return {"status": "OK", "sessionId": session_id, "verifiedAt": datetime.utcnow().isoformat()}
