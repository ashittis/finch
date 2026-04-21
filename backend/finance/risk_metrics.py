import numpy as np

from config import settings

RISK_FREE_RATE = settings.RISK_FREE_RATE


def calculate_risk_metrics(holdings: list[dict], price_history: dict[str, list[dict]]) -> dict:
    """Calculate portfolio-level and per-asset risk metrics."""
    tickers = [h["symbol"] for h in holdings if h["symbol"] in price_history]
    if not tickers:
        return {"error": "No price data available for risk analysis"}

    # Build portfolio daily returns
    all_returns = {}
    for ticker in tickers:
        prices = price_history.get(ticker, [])
        closes = [p["close"] for p in prices if p.get("close")]
        if len(closes) >= 2:
            daily_ret = [(closes[i] / closes[i - 1]) - 1 for i in range(1, len(closes))]
            all_returns[ticker] = daily_ret

    if not all_returns:
        return {"error": "Insufficient price data"}

    # Portfolio-weighted returns
    total_value = sum(h["value"] for h in holdings if h["symbol"] in all_returns)
    if total_value == 0:
        return {"error": "Portfolio value is zero"}

    weights = {
        h["symbol"]: h["value"] / total_value
        for h in holdings if h["symbol"] in all_returns
    }

    min_len = min(len(r) for r in all_returns.values())
    portfolio_returns = np.zeros(min_len)
    for ticker, rets in all_returns.items():
        w = weights.get(ticker, 0)
        portfolio_returns += w * np.array(rets[:min_len])

    # Annualized metrics
    annualized_return = np.mean(portfolio_returns) * 252
    annualized_vol = np.std(portfolio_returns) * np.sqrt(252)

    # Sharpe
    sharpe = (annualized_return - RISK_FREE_RATE) / annualized_vol if annualized_vol > 0 else 0

    # Sortino (downside deviation)
    negative_returns = portfolio_returns[portfolio_returns < 0]
    downside_dev = np.std(negative_returns) * np.sqrt(252) if len(negative_returns) > 0 else 0
    sortino = (annualized_return - RISK_FREE_RATE) / downside_dev if downside_dev > 0 else 0

    # Max Drawdown
    cumulative = np.cumprod(1 + portfolio_returns)
    peak = np.maximum.accumulate(cumulative)
    drawdown = (cumulative - peak) / peak
    max_drawdown = float(np.min(drawdown)) * 100

    # VaR 95%
    var_95 = float(np.percentile(portfolio_returns, 5)) * 100

    # Win Rate
    win_rate = float(np.sum(portfolio_returns > 0) / len(portfolio_returns)) * 100

    # Per-asset metrics
    asset_metrics = []
    for ticker in all_returns:
        rets = np.array(all_returns[ticker][:min_len])
        ann_ret = np.mean(rets) * 252
        ann_vol = np.std(rets) * np.sqrt(252)
        asset_sharpe = (ann_ret - RISK_FREE_RATE) / ann_vol if ann_vol > 0 else 0
        asset_metrics.append({
            "symbol": ticker,
            "annualizedReturn": round(ann_ret * 100, 2),
            "annualizedVolatility": round(ann_vol * 100, 2),
            "sharpeRatio": round(asset_sharpe, 2),
        })

    return {
        "sharpeRatio": round(sharpe, 2),
        "sortinoRatio": round(sortino, 2),
        "maxDrawdown": round(max_drawdown, 2),
        "var95": round(var_95, 2),
        "winRate": round(win_rate, 1),
        "annualizedReturn": round(annualized_return * 100, 2),
        "annualizedVolatility": round(annualized_vol * 100, 2),
        "tradingDaysAnalyzed": min_len,
        "assetMetrics": asset_metrics,
    }
