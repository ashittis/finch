"""
Agent mode orchestrator. Routes incoming chat requests to the correct agent mode.

Modes:
  standard   - Single RAG-enhanced analyst (existing chat_engine)
  debate     - Bull + Bear + Analyst (parallel) + Synthesizer (existing debate)
  research   - 3 sub-agents: Fundamental, Technical, Sentiment + Synthesis
  risk       - Portfolio risk scanner using finance modules + AI explanation
  scenario   - What-if analysis agent
  educator   - Patient investment educator
"""
import asyncio

from ai import gemini_client, rag
from ai.chat_engine import _format_portfolio_context, _format_knowledge, _format_history


# ─── Research Mode ────────────────────────────────────────────────────────────

RESEARCH_AGENTS = {
    "FUNDAMENTAL": {
        "temperature": 0.2,
        "personality": (
            "You are a FUNDAMENTAL analyst. Analyze financial health, business model, "
            "revenue growth, profit margins, debt levels, cash flow, and valuation metrics "
            "(P/E, P/B, EV/EBITDA). Focus on the long-term intrinsic value of the holdings."
        ),
    },
    "TECHNICAL": {
        "temperature": 0.3,
        "personality": (
            "You are a TECHNICAL analyst. Analyze price trends, momentum, support/resistance levels, "
            "moving averages, volume patterns, and chart formations. Focus on near-term price action "
            "and identify entry/exit signals based on the portfolio's holdings."
        ),
    },
    "SENTIMENT": {
        "temperature": 0.4,
        "personality": (
            "You are a MARKET SENTIMENT analyst. Analyze news headlines, market mood, sector rotation, "
            "institutional positioning, insider activity, and macro narratives affecting the portfolio. "
            "Identify how sentiment shifts could impact holdings in the short to medium term."
        ),
    },
}


async def _run_research_agent(role: str, query: str, portfolio_text: str, knowledge_text: str) -> dict:
    config = RESEARCH_AGENTS[role]
    prompt = f"""{config['personality']}

{portfolio_text}

{knowledge_text}

USER QUERY: {query}

Respond as a JSON object with exactly these fields:
- "perspective": Your detailed analysis (2-3 paragraphs)
- "confidenceScore": Your confidence level 0-100
- "keyFindings": An array of 2-4 specific key findings

Respond ONLY with valid JSON."""
    try:
        result = await gemini_client.generate_json(prompt=prompt, temperature=config["temperature"])
        if isinstance(result, dict) and "perspective" in result:
            result.setdefault("keyFindings", [])
            result.setdefault("confidenceScore", 50)
            if not isinstance(result["keyFindings"], list):
                result["keyFindings"] = []
            return result
        if isinstance(result, dict) and result.get("parse_error"):
            raw = result.get("response", "").strip()
            return {"perspective": raw, "confidenceScore": 50, "keyFindings": []} if raw else _research_error(role)
        return _research_error(role)
    except Exception as e:
        return _research_error(role, str(e))


def _research_error(role: str, msg: str = "Agent error") -> dict:
    return {"perspective": f"{role} agent error: {msg}", "confidenceScore": 0, "keyFindings": []}


async def run_research(query: str, portfolio_context: dict, session_history: list[dict] | None = None) -> dict:
    """Deep research: Fundamental + Technical + Sentiment in parallel → Synthesis."""
    knowledge_docs = rag.search(query, top_k=6)
    portfolio_text = _format_portfolio_context(portfolio_context)
    knowledge_text = _format_knowledge(knowledge_docs)

    # Stagger agents slightly to avoid Gemini rate limits on free tier
    async def _delayed_agent(role, delay):
        if delay:
            await asyncio.sleep(delay)
        return await _run_research_agent(role, query, portfolio_text, knowledge_text)

    fundamental, technical, sentiment = await asyncio.gather(
        _delayed_agent("FUNDAMENTAL", 0),
        _delayed_agent("TECHNICAL", 1),
        _delayed_agent("SENTIMENT", 2),
    )

    synthesis_prompt = f"""You are a senior research synthesizer. Combine three analyst perspectives into an actionable research report.

{portfolio_text}

FUNDAMENTAL ANALYST (Confidence: {fundamental.get('confidenceScore', 0)}%):
{fundamental.get('perspective', 'N/A')}

TECHNICAL ANALYST (Confidence: {technical.get('confidenceScore', 0)}%):
{technical.get('perspective', 'N/A')}

SENTIMENT ANALYST (Confidence: {sentiment.get('confidenceScore', 0)}%):
{sentiment.get('perspective', 'N/A')}

USER QUERY: {query}

Synthesize all three analyses into a comprehensive research report with clear conclusions and specific recommendations.
Respond as JSON with:
- "perspective": Full synthesis report (3-4 paragraphs)
- "confidenceScore": Overall confidence 0-100
- "keyFindings": Top 4-5 combined findings

Respond ONLY with valid JSON."""

    try:
        synthesizer = await gemini_client.generate_json(prompt=synthesis_prompt, temperature=0.3)
        if not isinstance(synthesizer, dict) or "perspective" not in synthesizer:
            synthesizer = _research_error("SYNTHESIZER")
    except Exception as e:
        synthesizer = _research_error("SYNTHESIZER", str(e))

    return {
        "mode": "research",
        "fundamental": fundamental,
        "technical": technical,
        "sentiment": sentiment,
        "synthesizer": synthesizer,
        "response": synthesizer.get("perspective", ""),
    }


# ─── Risk Scanner Mode ────────────────────────────────────────────────────────

async def run_risk_scanner(query: str, portfolio_context: dict, session_history: list[dict] | None = None) -> dict:
    """Portfolio risk scanner using finance modules + AI explanation."""
    from services import portfolio_service
    holdings = portfolio_context.get("holdings", [])
    summary = portfolio_context.get("summary", {})

    # Build risk context text
    portfolio_text = _format_portfolio_context(portfolio_context)
    knowledge_docs = rag.search(f"portfolio risk assessment {query}", top_k=5)
    knowledge_text = _format_knowledge(knowledge_docs)

    # Calculate concentration risk
    top_holdings = sorted(holdings, key=lambda h: h.get("allocation", 0), reverse=True)[:5]
    sectors = {}
    asset_types = {}
    for h in holdings:
        s = h.get("sector", "Unknown")
        at = h.get("assetType", "STOCK")
        sectors[s] = sectors.get(s, 0) + h.get("allocation", 0)
        asset_types[at] = asset_types.get(at, 0) + h.get("allocation", 0)

    top_concentration = top_holdings[0].get("allocation", 0) if top_holdings else 0
    top_sector = max(sectors.items(), key=lambda x: x[1]) if sectors else ("N/A", 0)

    risk_data = f"""=== RISK METRICS ===
Total Holdings: {len(holdings)}
Top Position Concentration: {top_concentration:.1f}% ({top_holdings[0]['symbol'] if top_holdings else 'N/A'})
Top Sector Exposure: {top_sector[0]} ({top_sector[1]:.1f}%)
Asset Type Breakdown: {', '.join(f"{k}: {v:.1f}%" for k, v in asset_types.items())}

Top 5 Holdings by Weight:
{chr(10).join(f"  - {h['symbol']}: {h['allocation']:.1f}% (P/L: {h.get('profitLossPercent', 0):.1f}%)" for h in top_holdings)}"""

    prompt = f"""You are a PORTFOLIO RISK ANALYST. Conduct a thorough risk assessment.

{portfolio_text}

{risk_data}

{knowledge_text}

USER QUERY: {query}

Analyze:
1. Concentration risk (single stock, sector, asset type)
2. Diversification quality
3. Downside exposure and potential drawdown scenarios
4. Liquidity risk
5. Specific risks for the top holdings
6. Actionable risk mitigation suggestions

Respond as JSON with:
- "overallRiskLevel": "LOW" | "MEDIUM" | "HIGH" | "VERY HIGH"
- "riskScore": 0-100 (100 = max risk)
- "perspective": Full risk analysis (3-4 paragraphs)
- "risks": Array of 4-6 specific risk factors with severity
- "mitigations": Array of 3-5 actionable steps to reduce risk

Respond ONLY with valid JSON."""

    try:
        result = await gemini_client.generate_json(prompt=prompt, temperature=0.1, max_tokens=3000)
        if not isinstance(result, dict) or "perspective" not in result:
            if isinstance(result, dict) and result.get("parse_error"):
                raw = result.get("response", "")
                result = {"perspective": raw, "overallRiskLevel": "MEDIUM", "riskScore": 50, "risks": [], "mitigations": []}
            else:
                result = {"perspective": "Risk analysis unavailable.", "overallRiskLevel": "MEDIUM", "riskScore": 50, "risks": [], "mitigations": []}
    except Exception as e:
        result = {"perspective": f"Risk scanner error: {e}", "overallRiskLevel": "MEDIUM", "riskScore": 50, "risks": [], "mitigations": []}

    return {
        "mode": "risk",
        "risk": result,
        "response": result.get("perspective", ""),
    }


# ─── Scenario Mode ────────────────────────────────────────────────────────────

async def run_scenario(query: str, portfolio_context: dict, session_history: list[dict] | None = None) -> dict:
    """What-if scenario analysis. Simulates portfolio impact under various conditions."""
    holdings = portfolio_context.get("holdings", [])
    summary = portfolio_context.get("summary", {})
    portfolio_text = _format_portfolio_context(portfolio_context)
    knowledge_docs = rag.search(query, top_k=5)
    knowledge_text = _format_knowledge(knowledge_docs)

    total_value = summary.get("totalValue", 0)
    total_invested = summary.get("totalInvested", 0)

    prompt = f"""You are a SCENARIO ANALYSIS agent. Analyze what-if scenarios for this portfolio.

{portfolio_text}

{knowledge_text}

USER SCENARIO: {query}

Run the following analysis:
1. Interpret the scenario described (market crash, rate hike, sector rotation, etc.)
2. Estimate the impact on each major holding (% change)
3. Calculate approximate portfolio value change
4. Identify which holdings would be most/least affected
5. Suggest defensive actions to take before/during this scenario

Current portfolio value: {total_value:,.2f}
Total invested: {total_invested:,.2f}

Respond as JSON with:
- "scenarioTitle": Short title for the scenario
- "perspective": Full scenario analysis (3-4 paragraphs)
- "estimatedImpact": Percentage change in portfolio value (e.g., -15.5)
- "impactLevel": "MILD" | "MODERATE" | "SEVERE" | "CATASTROPHIC"
- "holdingImpacts": Array of objects with symbol, estimatedChange (%), reasoning
- "defensiveActions": Array of 3-5 actionable defensive steps

Respond ONLY with valid JSON."""

    try:
        result = await gemini_client.generate_json(prompt=prompt, temperature=0.35, max_tokens=3000)
        if not isinstance(result, dict) or "perspective" not in result:
            if isinstance(result, dict) and result.get("parse_error"):
                raw = result.get("response", "")
                result = {"perspective": raw, "scenarioTitle": "Scenario Analysis", "estimatedImpact": 0, "impactLevel": "MODERATE", "holdingImpacts": [], "defensiveActions": []}
            else:
                result = {"perspective": "Scenario analysis unavailable.", "scenarioTitle": "Scenario", "estimatedImpact": 0, "impactLevel": "MODERATE", "holdingImpacts": [], "defensiveActions": []}
    except Exception as e:
        result = {"perspective": f"Scenario error: {e}", "scenarioTitle": "Error", "estimatedImpact": 0, "impactLevel": "MODERATE", "holdingImpacts": [], "defensiveActions": []}

    return {
        "mode": "scenario",
        "scenario": result,
        "response": result.get("perspective", ""),
    }


# ─── Educator Mode ────────────────────────────────────────────────────────────

async def run_educator(query: str, portfolio_context: dict, session_history: list[dict] | None = None) -> dict:
    """Patient investment educator that explains concepts using the user's own portfolio."""
    knowledge_docs = rag.search(query, top_k=6)
    portfolio_text = _format_portfolio_context(portfolio_context)
    knowledge_text = _format_knowledge(knowledge_docs)
    history_text = _format_history(session_history or [])

    prompt = f"""You are a patient, knowledgeable INVESTMENT EDUCATOR. Your goal is to explain investment concepts clearly and concisely.

{portfolio_text}

{knowledge_text}

{history_text}

STUDENT QUESTION: {query}

Teaching guidelines:
- Use simple language — avoid jargon or explain it when used
- Use analogies and real-world examples
- Reference the user's actual portfolio holdings to make concepts concrete
- Be encouraging, not condescending
- End with 2-3 key takeaways
- If appropriate, suggest what to learn next

Respond in clear, engaging plain text. Use markdown for structure (headers, bullet points). Keep it educational but concise."""

    try:
        response = await gemini_client.generate_text(prompt=prompt, temperature=0.5, max_tokens=2048)
    except Exception as e:
        response = f"Educator unavailable: {e}"

    return {
        "mode": "educator",
        "response": response,
    }


# ─── Main Router ──────────────────────────────────────────────────────────────

async def run_mode(
    mode: str,
    query: str,
    portfolio_context: dict,
    session_history: list[dict] | None = None,
) -> dict:
    """Route to the appropriate agent mode and return standardized result."""
    from ai import chat_engine, debate

    if mode == "debate":
        return await debate.run_debate(query, portfolio_context, session_history)
    elif mode == "research":
        return await run_research(query, portfolio_context, session_history)
    elif mode == "risk":
        return await run_risk_scanner(query, portfolio_context, session_history)
    elif mode == "scenario":
        return await run_scenario(query, portfolio_context, session_history)
    elif mode == "educator":
        return await run_educator(query, portfolio_context, session_history)
    else:
        # Standard mode
        return await chat_engine.chat(query, portfolio_context, session_history)
