import React, { useEffect, useState } from 'react';
import { getPortfolioSummary, getHoldings, getAllocation } from '../lib/api';
import type { PortfolioSummary, Holding, Allocation } from '../lib/types';
import { Download, FileText } from 'lucide-react';

export default function Reports() {
  const [summary, setSummary] = useState<PortfolioSummary | null>(null);
  const [holdings, setHoldings] = useState<Holding[]>([]);
  const [allocation, setAllocation] = useState<Allocation[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadData() {
      try {
        const [summaryData, holdingsData, allocationData] = await Promise.all([
          getPortfolioSummary(),
          getHoldings(),
          getAllocation(),
        ]);
        setSummary(summaryData);
        setHoldings(holdingsData);
        setAllocation(allocationData);
      } catch (error) {
        console.error('Failed to load report data:', error);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
      minimumFractionDigits: 2,
    }).format(value);
  };

  const formatPercent = (value: number) => {
    const sign = value >= 0 ? '+' : '';
    return `${sign}${value.toFixed(2)}%`;
  };

  const downloadReport = () => {
    const date = new Date().toLocaleDateString('en-US');
    const rows: string[] = [];

    // Header
    rows.push(`FINCH Portfolio Report`);
    rows.push(`Generated: ${date}`);
    rows.push(``);

    // Summary
    rows.push(`PORTFOLIO SUMMARY`);
    rows.push(`Total Value,${formatCurrency(summary!.totalValue)}`);
    rows.push(`Total Invested,${formatCurrency(summary!.totalInvested)}`);
    rows.push(`Total Gain,${formatCurrency(summary!.totalGain)}`);
    rows.push(`Total Gain %,${formatPercent(summary!.totalGainPercent)}`);
    rows.push(`Holdings Count,${summary!.holdingsCount}`);
    rows.push(``);

    // Allocation
    rows.push(`ALLOCATION BREAKDOWN`);
    rows.push(`Symbol,Allocation %`);
    allocation.forEach(item => {
      rows.push(`${item.name},${item.value.toFixed(2)}%`);
    });
    rows.push(``);

    // Holdings
    rows.push(`HOLDINGS DETAIL`);
    rows.push(`Symbol,Name,Shares,Avg Cost,Value,P/L,P/L %`);
    holdings.forEach(h => {
      rows.push(`${h.symbol},${h.name},${h.shares},${formatCurrency(h.avgCost)},${formatCurrency(h.value)},${formatCurrency(h.profitLoss)},${formatPercent(h.profitLossPercent)}`);
    });

    const csvContent = rows.join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `finch-report-${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  if (loading || !summary) {
    return (
      <div className="flex items-center justify-center min-h-[calc(100vh-2.5rem)]">
        <div className="text-center">
          <div className="w-12 h-12 border-4 border-[rgb(var(--color-border))] border-t-[rgb(var(--color-text-primary))] rounded-full animate-spin mx-auto mb-4"></div>
          <p className="text-sm text-[rgb(var(--color-text-secondary))]">Generating report...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="p-6 md:p-8 space-y-6 max-w-[1400px] mx-auto">
      {/* Page header */}
      <div className="flex items-start justify-between">
        <div className="space-y-2">
          <h1 className="text-4xl md:text-5xl font-black tracking-tight">REPORTS</h1>
          <p className="text-[rgb(var(--color-text-secondary))]">
            Comprehensive portfolio analysis and performance metrics
          </p>
        </div>
        <button onClick={downloadReport} className="glass-card px-6 py-3 font-bold flex items-center gap-2 hover:bg-[rgb(var(--color-text-primary))] hover:text-[rgb(var(--color-bg-primary))] transition-colors">
          <Download className="w-5 h-5" strokeWidth={2.5} />
          DOWNLOAD
        </button>
      </div>

      {/* Summary cards */}
      <div className="glass-card p-8">
        <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-6">
          PORTFOLIO SUMMARY
        </div>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-8">
          <div>
            <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-2">
              Total Value
            </div>
            <div className="financial text-3xl font-black">
              {formatCurrency(summary.totalValue)}
            </div>
          </div>
          <div>
            <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-2">
              Invested
            </div>
            <div className="financial text-3xl font-black">
              {formatCurrency(summary.totalInvested)}
            </div>
          </div>
          <div>
            <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-2">
              Total Gain
            </div>
            <div className={`financial text-3xl font-black ${summary.totalGain >= 0 ? 'text-gain' : 'text-loss'}`}>
              {formatCurrency(summary.totalGain)}
            </div>
          </div>
          <div>
            <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-2">
              Holdings
            </div>
            <div className="financial text-3xl font-black">
              {summary.holdingsCount}
            </div>
          </div>
        </div>
      </div>

      {/* Allocation breakdown */}
      <div className="glass-card p-8">
        <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-6">
          ALLOCATION BREAKDOWN
        </div>
        <div className="space-y-4">
          {allocation.map((item) => (
            <div key={item.name} className="flex items-center gap-8">
              <div className="w-16">
                <span className="font-black text-lg">{item.name}</span>
              </div>
              <div className="flex-1 h-12 bg-[rgb(var(--color-bg-tertiary))] rounded-lg overflow-hidden relative">
                <div 
                  className="h-full bg-[rgb(var(--color-text-primary))] flex items-center justify-end pr-4"
                  style={{ width: `${item.value}%` }}
                >
                  <span className="financial text-sm font-bold text-[rgb(var(--color-bg-primary))]">
                    {item.value.toFixed(1)}%
                  </span>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Holdings detail table */}
      <div className="glass-card overflow-hidden">
        <div className="p-8 border-b border-[rgb(var(--color-border))]">
          <div className="label-uppercase text-[rgb(var(--color-text-tertiary))]">
            HOLDINGS DETAIL
          </div>
        </div>

        {/* Table header */}
        <div className="bg-[rgb(var(--color-bg-secondary))] px-8 py-4">
          <div className="grid grid-cols-6 gap-4">
            <div className="label-uppercase text-[rgb(var(--color-text-tertiary))]">
              SYMBOL
            </div>
            <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] text-right">
              SHARES
            </div>
            <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] text-right">
              AVG COST
            </div>
            <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] text-right">
              VALUE
            </div>
            <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] text-right">
              P/L
            </div>
            <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] text-right">
              P/L %
            </div>
          </div>
        </div>

        {/* Table rows */}
        <div className="divide-y divide-[rgb(var(--color-border))]">
          {holdings.map((holding) => (
            <div
              key={holding.id}
              className="px-8 py-5 hover:bg-[rgb(var(--color-bg-secondary))] transition-colors"
              style={{
                borderLeft: `4px solid ${holding.profitLoss >= 0 ? 'rgb(var(--color-gain))' : 'rgb(var(--color-loss))'}`,
              }}
            >
              <div className="grid grid-cols-6 gap-4 items-center">
                <div>
                  <div className="font-black text-lg">{holding.symbol}</div>
                  <div className="text-xs text-[rgb(var(--color-text-tertiary))]">
                    {holding.name}
                  </div>
                </div>
                <div className="financial font-bold text-right">
                  {holding.shares}
                </div>
                <div className="financial font-bold text-right">
                  {formatCurrency(holding.avgCost)}
                </div>
                <div className="financial font-bold text-right">
                  {formatCurrency(holding.value)}
                </div>
                <div className={`financial font-bold text-right ${holding.profitLoss >= 0 ? 'text-gain' : 'text-loss'}`}>
                  {formatCurrency(holding.profitLoss)}
                </div>
                <div className={`financial font-bold text-right ${holding.profitLoss >= 0 ? 'text-gain' : 'text-loss'}`}>
                  {formatPercent(holding.profitLossPercent)}
                </div>
              </div>
            </div>
          ))}
        </div>

        {/* Table footer - totals */}
        <div className="bg-[rgb(var(--color-bg-secondary))] px-8 py-5 border-t-2 border-[rgb(var(--color-border-strong))]">
          <div className="grid grid-cols-6 gap-4 items-center">
            <div className="font-black">TOTAL</div>
            <div></div>
            <div></div>
            <div className="financial text-xl font-black text-right">
              {formatCurrency(summary.totalValue)}
            </div>
            <div className={`financial text-xl font-black text-right ${summary.totalGain >= 0 ? 'text-gain' : 'text-loss'}`}>
              {formatCurrency(summary.totalGain)}
            </div>
            <div className={`financial text-xl font-black text-right ${summary.totalGain >= 0 ? 'text-gain' : 'text-loss'}`}>
              {formatPercent(summary.totalGainPercent)}
            </div>
          </div>
        </div>
      </div>

      {/* Report metadata footer */}
      <div className="glass-card p-6">
        <div className="flex items-center justify-between text-xs text-[rgb(var(--color-text-tertiary))]">
          <div className="flex items-center gap-2">
            <FileText className="w-4 h-4" />
            <span>© 2026 FINCH KINETIC MONOLITH. DATA AS OF LIVE EXECUTION STREAM</span>
          </div>
          <div className="flex items-center gap-4">
            <span>PRIVACY</span>
            <span>TERMS</span>
            <span>API</span>
            <span>SUPPORT</span>
          </div>
        </div>
      </div>
    </div>
  );
}
