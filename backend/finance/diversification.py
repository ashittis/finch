from services.ticker_map import get_ticker_sector


def analyze_diversification(holdings: list[dict]) -> dict:
    """Analyze portfolio diversification by sector, HHI, and score."""
    if not holdings:
        return {"error": "No holdings to analyze"}

    total_value = sum(h["value"] for h in holdings)
    if total_value == 0:
        return {"error": "Portfolio value is zero"}

    # Sector breakdown
    sector_allocation: dict[str, float] = {}
    for h in holdings:
        sector = get_ticker_sector(h["symbol"])
        alloc = (h["value"] / total_value) * 100
        sector_allocation[sector] = sector_allocation.get(sector, 0) + alloc

    # HHI (Herfindahl-Hirschman Index)
    individual_allocs = [(h["value"] / total_value) * 100 for h in holdings]
    hhi = sum(a ** 2 for a in individual_allocs)

    if hhi < 1500:
        hhi_level = "Well-diversified"
    elif hhi < 2500:
        hhi_level = "Moderate concentration"
    else:
        hhi_level = "Highly concentrated"

    # Diversification Score (0-100)
    num_sectors = len(sector_allocation)
    num_holdings = len(holdings)

    # 40 pts: sector diversity
    sector_score = min((num_sectors / 11) * 40, 40)

    # 40 pts: evenness of distribution
    if num_sectors > 1:
        ideal_per_sector = 100 / num_sectors
        deviation = sum(abs(v - ideal_per_sector) for v in sector_allocation.values())
        max_deviation = 100 * (num_sectors - 1) / num_sectors * 2
        evenness = max(0, 1 - deviation / max_deviation) if max_deviation > 0 else 0
        evenness_score = evenness * 40
    else:
        evenness_score = 0

    # 20 pts: number of holdings
    holdings_score = min((num_holdings / 15) * 20, 20)

    diversification_score = round(sector_score + evenness_score + holdings_score)

    # Warnings
    warnings = []
    for sector, alloc in sector_allocation.items():
        if alloc > 30:
            warnings.append(f"{sector} sector is {alloc:.1f}% of portfolio (recommended <30%)")
    for h in holdings:
        alloc = (h["value"] / total_value) * 100
        if alloc > 25:
            warnings.append(f"{h['symbol']} is {alloc:.1f}% of portfolio (recommended <25%)")

    return {
        "sectorAllocation": {k: round(v, 1) for k, v in sector_allocation.items()},
        "hhi": round(hhi),
        "hhiLevel": hhi_level,
        "diversificationScore": diversification_score,
        "numSectors": num_sectors,
        "numHoldings": num_holdings,
        "warnings": warnings,
        "breakdown": {
            "sectorScore": round(sector_score, 1),
            "evennessScore": round(evenness_score, 1),
            "holdingsScore": round(holdings_score, 1),
        },
    }
