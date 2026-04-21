import numpy as np


def calculate_correlation(holdings: list[dict], price_history: dict[str, list[dict]]) -> dict:
    """Calculate Pearson correlation matrix between assets."""
    tickers = [h["symbol"] for h in holdings if h["symbol"] in price_history]
    if len(tickers) < 2:
        return {"error": "Need at least 2 assets with price history for correlation analysis"}

    # Build returns
    returns_data = {}
    for ticker in tickers:
        prices = price_history.get(ticker, [])
        closes = [p["close"] for p in prices if p.get("close")]
        if len(closes) >= 2:
            daily_ret = [(closes[i] / closes[i - 1]) - 1 for i in range(1, len(closes))]
            returns_data[ticker] = daily_ret

    valid_tickers = [t for t in tickers if t in returns_data]
    if len(valid_tickers) < 2:
        return {"error": "Insufficient data for correlation"}

    min_len = min(len(returns_data[t]) for t in valid_tickers)
    returns_matrix = np.array([returns_data[t][:min_len] for t in valid_tickers])

    # Pearson correlation
    corr_matrix = np.corrcoef(returns_matrix)

    # Build result
    matrix = {}
    for i, t1 in enumerate(valid_tickers):
        matrix[t1] = {}
        for j, t2 in enumerate(valid_tickers):
            matrix[t1][t2] = round(float(corr_matrix[i][j]), 2)

    # Find notable pairs
    high_pairs = []
    low_pairs = []
    all_corrs = []

    for i in range(len(valid_tickers)):
        for j in range(i + 1, len(valid_tickers)):
            corr = float(corr_matrix[i][j])
            all_corrs.append(corr)
            pair = f"{valid_tickers[i]}-{valid_tickers[j]}"
            if corr > 0.8:
                high_pairs.append({"pair": pair, "correlation": round(corr, 2)})
            elif corr < -0.3:
                low_pairs.append({"pair": pair, "correlation": round(corr, 2)})

    avg_corr = float(np.mean(all_corrs)) if all_corrs else 0

    warnings = []
    for hp in high_pairs:
        warnings.append(f"{hp['pair']} are highly correlated ({hp['correlation']})")

    summary = "Your portfolio has "
    if avg_corr > 0.7:
        summary += "high average correlation, suggesting limited diversification benefit."
    elif avg_corr > 0.4:
        summary += "moderate correlation between holdings."
    else:
        summary += "low average correlation, indicating good diversification."

    return {
        "matrix": matrix,
        "high_correlation_pairs": high_pairs,
        "low_correlation_pairs": low_pairs,
        "average_correlation": round(avg_corr, 2),
        "warnings": warnings,
        "trading_days_analyzed": min_len,
        "summary": summary,
    }
