import asyncio
from concurrent.futures import ThreadPoolExecutor

from ai import gemini_client, rag

_executor = ThreadPoolExecutor(max_workers=3)

AGENT_CONFIGS = {
    "BULL": {
        "temperature": 0.4,
        "personality": "You are a BULLISH investment analyst. Focus on growth potential, upside opportunities, positive catalysts, and reasons to be optimistic. Look for strengths in the portfolio and reasons to hold or buy more.",
    },
    "BEAR": {
        "temperature": 0.2,
        "personality": "You are a BEARISH risk analyst. Focus on downside risks, potential threats, overvaluation concerns, and reasons to be cautious. Identify weaknesses and vulnerabilities in the portfolio.",
    },
    "ANALYST": {
        "temperature": 0.1,
        "personality": "You are a DATA-DRIVEN quantitative analyst. Focus purely on numbers, ratios, metrics, and historical data. Avoid emotional language. Present only factual analysis with specific figures.",
    },
}


def _build_agent_prompt(
    agent_role: str,
    query: str,
    portfolio_text: str,
    knowledge_text: str,
) -> str:
    config = AGENT_CONFIGS[agent_role]
    return f"""{config['personality']}

{portfolio_text}

{knowledge_text}

USER QUESTION: {query}

Respond as a JSON object with exactly these fields:
- "perspective": Your detailed analysis (2-3 paragraphs)
- "confidenceScore": Your confidence level from 0-100
- "evidence": An array of 2-4 specific evidence points supporting your analysis

Respond ONLY with valid JSON."""


def _build_synthesis_prompt(
    query: str,
    bull_result: dict,
    bear_result: dict,
    analyst_result: dict,
    portfolio_text: str,
) -> str:
    return f"""You are a balanced SYNTHESIS analyst. You've received three perspectives on the following question:

USER QUESTION: {query}

{portfolio_text}

BULL PERSPECTIVE (Confidence: {bull_result.get('confidenceScore', 0)}%):
{bull_result.get('perspective', 'N/A')}

BEAR PERSPECTIVE (Confidence: {bear_result.get('confidenceScore', 0)}%):
{bear_result.get('perspective', 'N/A')}

DATA ANALYST PERSPECTIVE (Confidence: {analyst_result.get('confidenceScore', 0)}%):
{analyst_result.get('perspective', 'N/A')}

Weigh all three perspectives and provide a balanced, actionable recommendation.
Respond as a JSON object with exactly these fields:
- "perspective": Your balanced synthesis (2-3 paragraphs with specific recommendations)
- "confidenceScore": Your overall confidence from 0-100
- "evidence": An array of the 3-5 strongest evidence points from all perspectives

Respond ONLY with valid JSON."""


def _error_response(role: str, error: str) -> dict:
    return {
        "perspective": f"{role} agent encountered an error: {error}",
        "confidenceScore": 0,
        "evidence": [],
    }


async def _run_agent(
    agent_role: str,
    query: str,
    portfolio_text: str,
    knowledge_text: str,
) -> dict:
    """Run a single debate agent."""
    config = AGENT_CONFIGS[agent_role]
    prompt = _build_agent_prompt(agent_role, query, portfolio_text, knowledge_text)

    try:
        result = await gemini_client.generate_json(
            prompt=prompt,
            temperature=config["temperature"],
            max_tokens=2048,
        )
        if isinstance(result, dict) and "perspective" in result:
            # Ensure evidence is a list and confidenceScore is an int
            result.setdefault("evidence", [])
            result.setdefault("confidenceScore", 50)
            if not isinstance(result["evidence"], list):
                result["evidence"] = []
            return result
        # Fallback: generate_json couldn't parse JSON — use raw text as perspective
        if isinstance(result, dict) and result.get("parse_error"):
            raw_text = result.get("response", "").strip()
            if raw_text:
                return {
                    "perspective": raw_text,
                    "confidenceScore": 50,
                    "evidence": [],
                }
        return _error_response(agent_role, "Invalid response format")
    except Exception as e:
        return _error_response(agent_role, str(e))


async def run_debate(
    query: str,
    portfolio_context: dict,
    session_history: list[dict] | None = None,
) -> dict:
    """Run multi-agent debate: Bull, Bear, Analyst in parallel → Synthesizer."""
    from ai.chat_engine import _format_portfolio_context, _format_knowledge

    # Get RAG context
    knowledge_docs = rag.search(query, top_k=5)
    portfolio_text = _format_portfolio_context(portfolio_context)
    knowledge_text = _format_knowledge(knowledge_docs)

    # Run 3 agents with slight stagger to avoid Gemini rate limits
    async def _delayed(role, delay):
        if delay:
            await asyncio.sleep(delay)
        return await _run_agent(role, query, portfolio_text, knowledge_text)

    bull, bear, analyst = await asyncio.gather(
        _delayed("BULL", 0),
        _delayed("BEAR", 1),
        _delayed("ANALYST", 2),
    )

    # Run synthesizer with all perspectives
    synthesis_prompt = _build_synthesis_prompt(query, bull, bear, analyst, portfolio_text)
    try:
        synthesizer = await gemini_client.generate_json(
            prompt=synthesis_prompt,
            temperature=0.3,
            max_tokens=2048,
        )
        if not isinstance(synthesizer, dict) or "perspective" not in synthesizer:
            if isinstance(synthesizer, dict) and synthesizer.get("parse_error"):
                raw = synthesizer.get("response", "").strip()
                synthesizer = {"perspective": raw, "confidenceScore": 50, "evidence": []} if raw else _error_response("SYNTHESIZER", "Invalid response format")
            else:
                synthesizer = _error_response("SYNTHESIZER", "Invalid response format")
    except Exception as e:
        synthesizer = _error_response("SYNTHESIZER", str(e))

    return {
        "bull": bull,
        "bear": bear,
        "analyst": analyst,
        "synthesizer": synthesizer,
        "synthesis": synthesizer.get("perspective", ""),
        "response": synthesizer.get("perspective", ""),
    }
