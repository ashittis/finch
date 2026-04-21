from config import settings


def generate_dca_plan(
    holdings: list[dict],
    monthly_investment: float,
    target_weights: dict[str, float] | None = None,
    months: int | None = None,
) -> dict:
    """Generate a dollar-cost averaging plan."""
    if not holdings:
        return {"error": "No holdings for DCA plan"}

    months = months or settings.DCA_DEFAULT_MONTHS
    total_value = sum(h["value"] for h in holdings)

    symbols = [h["symbol"] for h in holdings]
    current_weights = {
        h["symbol"]: (h["value"] / total_value * 100) if total_value > 0 else 0
        for h in holdings
    }

    # Default target: equal weight
    if not target_weights:
        equal = 100 / len(symbols)
        target_weights = {s: equal for s in symbols}

    schedule = []
    running_value = total_value

    for month in range(1, months + 1):
        running_value += monthly_investment

        # Calculate gaps (underweight positions)
        gaps = {}
        for s in symbols:
            current_w = current_weights.get(s, 0)
            target_w = target_weights.get(s, 0)
            gap = target_w - current_w
            if gap > 0:
                gaps[s] = gap

        if not gaps:
            # All at target, distribute equally among all
            per_stock = monthly_investment / len(symbols)
            investments = [
                {"symbol": s, "amount": round(per_stock, 2), "reason": "Maintaining target allocation"}
                for s in symbols
            ]
        else:
            total_gap = sum(gaps.values())
            investments = []
            for s, gap in gaps.items():
                amount = (gap / total_gap) * monthly_investment
                investments.append({
                    "symbol": s,
                    "amount": round(amount, 2),
                    "reason": f"Underweight by {gap:.1f}%",
                })

        schedule.append({
            "month": month,
            "total": monthly_investment,
            "investments": investments,
        })

        # Update weights for next iteration
        for inv in investments:
            s = inv["symbol"]
            added_value = inv["amount"]
            old_value = current_weights.get(s, 0) / 100 * (running_value - monthly_investment)
            new_value = old_value + added_value
            current_weights[s] = (new_value / running_value) * 100

    return {
        "schedule": schedule,
        "summary": {
            "total_new_investment": monthly_investment * months,
            "monthly_amount": monthly_investment,
            "duration_months": months,
            "target_allocation": {k: round(v, 1) for k, v in target_weights.items()},
            "projected_portfolio_value": round(running_value, 2),
        },
    }
