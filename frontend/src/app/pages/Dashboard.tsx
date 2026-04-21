import React, { useEffect, useMemo, useState } from 'react';
import { getPortfolioSummary, getPortfolioGrowth, getHoldings, getAllocation } from '../lib/api';
import type { PortfolioSummary, PortfolioGrowth, Holding, Allocation } from '../lib/types';
import { TrendingUp, TrendingDown, ArrowUpRight, ArrowDownRight } from 'lucide-react';
import { LineChart, Line, BarChart, Bar, PieChart, Pie, Cell, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';
import { Sparkline } from '../components/ui/Sparkline';

export default function Dashboard() {
  const [summary, setSummary] = useState<PortfolioSummary | null>(null);
  const [growth, setGrowth] = useState<PortfolioGrowth[]>([]);
  const [holdings, setHoldings] = useState<Holding[]>([]);
  const [allocation, setAllocation] = useState<Allocation[]>([]);
  const [timeRange, setTimeRange] = useState('1W');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadData() {
      setLoading(true);
      try {
        const [summaryData, growthData, holdingsData, allocationData] = await Promise.all([
          getPortfolioSummary(),
          getPortfolioGrowth(timeRange),
          getHoldings(),
          getAllocation(),
        ]);
        setSummary(summaryData);
        setGrowth(growthData);
        setHoldings(holdingsData);
        setAllocation(allocationData);
      } catch (error) {
        console.error('Failed to load dashboard data:', error);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, [timeRange]);

  const sparklineData = useMemo(() => {
    const map: Record<string, number[]> = {};
    holdings.forEach((h) => {
      map[h.symbol] = Array.from({ length: 20 }, () => Math.random() * 100 + 50);
    });
    return map;
  }, [holdings]);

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

  if (loading || !summary) {
    return (
      <div className="flex items-center justify-center min-h-[calc(100vh-3rem)]">
        <div className="text-center">
          <div className="w-12 h-12 border-4 border-[rgb(var(--color-border))] border-t-[rgb(var(--color-text-primary))] rounded-full animate-spin mx-auto mb-4"></div>
          <p className="text-sm text-[rgb(var(--color-text-secondary))]">Loading portfolio...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="p-6 md:p-8 space-y-6 max-w-[1800px] mx-auto">
      {/* Portfolio summary - Clean hero card */}
      <div className="glass-card p-8">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-8">
          <div className="md:col-span-2">
            <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-3">
              Total Portfolio Value
            </div>
            <div className="financial text-5xl md:text-6xl font-semibold mb-4 tracking-tight">
              {formatCurrency(summary.totalValue)}
            </div>
            <div className="flex items-center gap-3">
              {summary.dailyChange >= 0 ? (
                <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-gain/10">
                  <ArrowUpRight className="w-4 h-4 text-gain" strokeWidth={2} />
                  <span className="financial text-sm font-medium text-gain">
                    {formatCurrency(summary.dailyChange)}
                  </span>
                </div>
              ) : (
                <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-loss/10">
                  <ArrowDownRight className="w-4 h-4 text-loss" strokeWidth={2} />
                  <span className="financial text-sm font-medium text-loss">
                    {formatCurrency(Math.abs(summary.dailyChange))}
                  </span>
                </div>
              )}
              <span className={`financial text-sm font-medium ${summary.dailyChange >= 0 ? 'text-gain' : 'text-loss'}`}>
                {formatPercent(summary.dailyChangePercent)}
              </span>
              <span className="text-sm text-[rgb(var(--color-text-tertiary))]">Today</span>
            </div>
          </div>

          <div>
            <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-3">
              Total Invested
            </div>
            <div className="financial text-3xl font-semibold text-[rgb(var(--color-text-primary))] tracking-tight">
              {formatCurrency(summary.totalInvested)}
            </div>
          </div>

          <div>
            <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-3">
              Total Return
            </div>
            <div className={`financial text-3xl font-semibold tracking-tight ${summary.totalGain >= 0 ? 'text-gain' : 'text-loss'}`}>
              {formatCurrency(summary.totalGain)}
            </div>
            <div className={`financial text-sm font-medium mt-2 ${summary.totalGain >= 0 ? 'text-gain' : 'text-loss'}`}>
              {formatPercent(summary.totalGainPercent)}
            </div>
          </div>
        </div>
      </div>

      {/* Bento grid layout */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Portfolio growth chart */}
        <div className="lg:col-span-2 glass-card p-6">
          <div className="flex items-center justify-between mb-6">
            <div>
              <h2 className="text-2xl font-semibold mb-1">Performance</h2>
              <p className="label-uppercase text-[rgb(var(--color-text-tertiary))]">
                Portfolio Growth
              </p>
            </div>
            <div className="flex gap-2">
              {['1D', '1W', '1M', '3M', '1Y', 'ALL'].map((range) => (
                <button
                  key={range}
                  onClick={() => setTimeRange(range)}
                  className={`px-3 py-1.5 text-xs font-medium rounded-lg transition-all ${
                    timeRange === range
                      ? 'bg-[rgb(var(--color-text-primary))] text-[rgb(var(--color-bg-primary))]'
                      : 'text-[rgb(var(--color-text-secondary))] hover:text-[rgb(var(--color-text-primary))] hover:bg-[rgb(var(--color-bg-tertiary))]'
                  }`}
                >
                  {range}
                </button>
              ))}
            </div>
          </div>
          
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={growth}>
                <defs>
                  <linearGradient id="gainGradient" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="rgb(var(--color-gain))" stopOpacity={0.2} />
                    <stop offset="100%" stopColor="rgb(var(--color-gain))" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <XAxis 
                  dataKey="time" 
                  stroke="rgb(var(--color-text-tertiary))"
                  style={{ fontSize: '11px', fontFamily: 'ui-monospace, SF Mono, monospace' }}
                  tickLine={false}
                  axisLine={false}
                />
                <YAxis 
                  stroke="rgb(var(--color-text-tertiary))"
                  style={{ fontSize: '11px', fontFamily: 'ui-monospace, SF Mono, monospace' }}
                  tickFormatter={(value) => `$${(value / 1000).toFixed(0)}k`}
                  tickLine={false}
                  axisLine={false}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: 'rgb(var(--color-surface-elevated))',
                    border: '1px solid rgb(var(--color-border))',
                    borderRadius: '12px',
                    padding: '8px 12px',
                    fontSize: '12px',
                  }}
                  formatter={(value: number) => [formatCurrency(value), 'Value']}
                />
                <Line 
                  type="monotone" 
                  dataKey="value" 
                  stroke="rgb(var(--color-gain))"
                  strokeWidth={2.5}
                  dot={false}
                  fill="url(#gainGradient)"
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Allocation breakdown */}
        <div className="glass-card p-6">
          <h2 className="text-2xl font-semibold mb-1">Allocation</h2>
          <p className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-6">
            By Position
          </p>
          
          <div className="space-y-4">
            {allocation.map((item) => (
              <div key={item.name} className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-medium text-sm">{item.name}</span>
                  <span className="financial text-sm font-semibold">{item.value.toFixed(1)}%</span>
                </div>
                <div className="h-2 bg-[rgb(var(--color-bg-tertiary))] rounded-full overflow-hidden">
                  <div 
                    className="h-full bg-gain transition-all duration-500"
                    style={{ width: `${item.value}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Portfolio Holdings */}
      <div className="glass-card p-6">
        <div className="mb-6">
          <h2 className="text-2xl font-semibold mb-1">Holdings</h2>
          <p className="label-uppercase text-[rgb(var(--color-text-tertiary))]">
            Current Positions
          </p>
        </div>
        
        <div className="space-y-3">
          {holdings.slice(0, 6).map((holding) => (
            <div 
              key={holding.id}
              className="relative glass-card p-5 overflow-hidden transition-all hover:scale-[1.005]"
            >
              {/* Left border accent */}
              <div 
                className={`absolute left-0 top-0 bottom-0 w-1 ${
                  holding.profitLoss >= 0 ? 'bg-gain' : 'bg-loss'
                }`} 
              />
              
              <div className="flex items-center justify-between gap-6">
                {/* Ticker and name */}
                <div className="flex-shrink-0 w-36">
                  <div className="financial text-xl font-semibold mb-1">{holding.symbol}</div>
                  <div className="text-xs text-[rgb(var(--color-text-secondary))] truncate">
                    {holding.name}
                  </div>
                </div>
                
                {/* Embedded sparkline */}
                <div className="flex-shrink-0">
                  <Sparkline 
                    data={sparklineData[holding.symbol] || []} 
                    width={120} 
                    height={40}
                    color={holding.profitLoss >= 0 ? 'rgb(var(--color-gain))' : 'rgb(var(--color-loss))'}
                  />
                </div>
                
                {/* Metrics grid */}
                <div className="flex-1 grid grid-cols-4 gap-6">
                  <div>
                    <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-1">Shares</div>
                    <div className="financial font-semibold text-sm">{holding.shares}</div>
                  </div>
                  <div>
                    <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-1">Avg Cost</div>
                    <div className="financial font-semibold text-sm">{formatCurrency(holding.avgCost)}</div>
                  </div>
                  <div>
                    <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-1">Value</div>
                    <div className="financial font-semibold text-sm">{formatCurrency(holding.value)}</div>
                  </div>
                  <div className="text-right">
                    <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-1">P/L</div>
                    <div className={`financial font-semibold text-sm ${holding.profitLoss >= 0 ? 'text-gain' : 'text-loss'}`}>
                      {formatCurrency(holding.profitLoss)}
                    </div>
                    <div className={`financial text-xs mt-1 ${holding.profitLoss >= 0 ? 'text-gain' : 'text-loss'}`}>
                      {formatPercent(holding.profitLossPercent)}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}