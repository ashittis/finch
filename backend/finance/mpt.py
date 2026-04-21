import numpy as np
from scipy.optimize import minimize

from config import settings

RISK_FREE_RATE = settings.RISK_FREE_RATE


def calculate_optimal_portfolio(holdings: list[dict], price_history: dict[str, list[dict]]) -> dict:
    """Modern Portfolio Theory optimization. Maximizes Sharpe Ratio."""
    tickers = [h["symbol"] for h in holdings if h["symbol"] in price_history]
    if len(tickers) < 2:
        return {"error": "Need at least 2 assets with price history for MPT optimization"}

    # Build returns matrix
    returns_data = {}
    for ticker in tickers:
        prices = price_history.get(ticker, [])
        closes = [p["close"] for p in prices if p.get("close")]
        if len(closes) < 5:
            continue
        daily_returns = [(closes[i] / closes[i - 1]) - 1 for i in range(1, len(closes))]
        returns_data[ticker] = daily_returns

    valid_tickers = [t for t in tickers if t in returns_data]
    if len(valid_tickers) < 2:
        return {"error": "Insufficient price data for optimization"}

    # Align returns to same length
    min_len = min(len(returns_data[t]) for t in valid_tickers)
    returns_matrix = np.array([returns_data[t][:min_len] for t in valid_tickers])

    # Annualized metrics
    mean_returns = np.mean(returns_matrix, axis=1) * 252
    cov_matrix = np.cov(returns_matrix) * 252
    n = len(valid_tickers)

    # Current weights
    total_value = sum(h["value"] for h in holdings if h["symbol"] in valid_tickers)
    current_weights = np.array([
        next((h["value"] for h in holdings if h["symbol"] == t), 0) / total_value
        for t in valid_tickers
    ])

    # Optimize: maximize Sharpe ratio (minimize negative Sharpe)
    def neg_sharpe(weights):
        port_return = np.dot(weights, mean_returns)
        port_vol = np.sqrt(np.dot(weights, np.dot(cov_matrix, weights)))
        if port_vol == 0:
            return 0
        return -(port_return - RISK_FREE_RATE) / port_vol

    constraints = [{"type": "eq", "fun": lambda w: np.sum(w) - 1}]
    bounds = [(0.02, 0.50)] * n  # 2% to 50% per asset

    result = minimize(
        neg_sharpe,
        x0=np.ones(n) / n,
        method="SLSQP",
        bounds=bounds,
        constraints=constraints,
    )

    optimal_weights = result.x

    # Compute metrics for both portfolios
    def portfolio_metrics(weights):
        ret = np.dot(weights, mean_returns)
        vol = np.sqrt(np.dot(weights, np.dot(cov_matrix, weights)))
        sharpe = (ret - RISK_FREE_RATE) / vol if vol > 0 else 0
        return ret, vol, sharpe

    opt_ret, opt_vol, opt_sharpe = portfolio_metrics(optimal_weights)
    cur_ret, cur_vol, cur_sharpe = portfolio_metrics(current_weights)

    return {
        "optimal_weights": {t: round(w * 100, 1) for t, w in zip(valid_tickers, optimal_weights)},
        "current_weights": {t: round(w * 100, 1) for t, w in zip(valid_tickers, current_weights)},
        "optimal_expected_return": round(opt_ret * 100, 1),
        "optimal_expected_volatility": round(opt_vol * 100, 1),
        "optimal_sharpe_ratio": round(opt_sharpe, 2),
        "current_expected_return": round(cur_ret * 100, 1),
        "current_expected_volatility": round(cur_vol * 100, 1),
        "current_sharpe_ratio": round(cur_sharpe, 2),
        "improvement": {
            "return_change": round((opt_ret - cur_ret) * 100, 1),
            "volatility_change": round((opt_vol - cur_vol) * 100, 1),
            "sharpe_change": round(opt_sharpe - cur_sharpe, 2),
        },
    }
