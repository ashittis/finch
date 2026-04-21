import json

from ai import gemini_client
from finance import mpt, risk_metrics, diversification, dca, correlation


MODEL_MAP = {
    "MPT": ("MPT_ALLOCATION", mpt.calculate_optimal_portfolio),
    "RISK": ("SHARPE_ANALYSIS", risk_metrics.calculate_risk_metrics),
    "DIVERSIFICATION": ("SECTOR_DIVERSIFICATION", None),  # no price history needed
    "DCA": ("DCA_PLAN", None),
    "CORRELATION": ("CORRELATION_ANALYSIS", correlation.calculate_correlation),
}


async def generate_recommendation(
    rec_type: str,
    holdings: list[dict],
    price_history: dict[str, list[dict]] | None = None,
    monthly_investment: float = 500,
) -> dict:
    """Run financial model and get AI explanation."""
    rec_type = rec_type.upper()
    if rec_type not in MODEL_MAP:
        return {"error": f"Unknown recommendation type: {rec_type}"}

    type_name, model_fn = MODEL_MAP[rec_type]

    # Run the appropriate model
    if rec_type == "DIVERSIFICATION":
        model_result = diversification.analyze_diversification(holdings)
    elif rec_type == "DCA":
        model_result = dca.generate_dca_plan(holdings, monthly_investment)
    elif model_fn and price_history:
        model_result = model_fn(holdings, price_history)
    else:
        return {"error": f"Price history required for {rec_type} analysis"}

    if "error" in model_result:
        return model_result

    # Get AI explanation
    explanation = await _get_ai_explanation(rec_type, model_result, holdings)

    return {
        "type": type_name,
        "data": model_result,
        "explanation": explanation,
    }


async def _get_ai_explanation(rec_type: str, model_result: dict, holdings: list[dict]) -> str:
    """Ask Gemini to explain the model results in plain language."""
    holdings_summary = ", ".join(
        f"{h['symbol']} ({h['allocation']:.1f}%)" for h in holdings
    )

    prompt = f"""You are a financial advisor explaining analysis results to a retail investor.

Portfolio: {holdings_summary}

Analysis Type: {rec_type}
Results:
{json.dumps(model_result, indent=2, default=str)}

Explain these results in 2-3 clear paragraphs. Be specific about what the numbers mean for this portfolio.
Suggest 2-3 actionable steps the investor could take based on these results.
Keep it accessible — avoid jargon or explain it when used.
Note: This is not financial advice."""

    try:
        return await gemini_client.generate_text(
            prompt=prompt,
            temperature=0.3,
            max_tokens=1024,
        )
    except Exception as e:
        return f"AI explanation unavailable: {str(e)}"
