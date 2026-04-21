import React, { useEffect, useMemo, useState } from 'react';
import { getHoldings, addAsset } from '../lib/api';
import type { Holding } from '../lib/types';
import { Plus, ArrowUpRight, ArrowDownRight, X } from 'lucide-react';
import { Sparkline } from '../components/ui/Sparkline';

export default function Holdings() {
  const [holdings, setHoldings] = useState<Holding[]>([]);
  const [filter, setFilter] = useState<'all' | 'profit' | 'loss' | 'stock' | 'gold' | 'bond'>('all');
  const [loading, setLoading] = useState(true);
  const [showAddModal, setShowAddModal] = useState(false);
  const [addForm, setAddForm] = useState({ ticker: '', quantity: '', avgBuyPrice: '', assetType: 'STOCK' });
  const [adding, setAdding] = useState(false);

  useEffect(() => {
    async function loadHoldings() {
      try {
        const data = await getHoldings();
        setHoldings(data);
      } catch (error) {
        console.error('Failed to load holdings:', error);
      } finally {
        setLoading(false);
      }
    }
    loadHoldings();
  }, []);

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
      minimumFractionDigits: 2,
    }).format(value);
  };

  const formatPercent = (value: number | undefined | null) => {
    if (value == null) return 'N/A';
    const sign = value >= 0 ? '+' : '';
    return `${sign}${value.toFixed(2)}%`;
  };

  const filteredHoldings = holdings.filter((holding) => {
    if (filter === 'profit') return holding.profitLoss > 0;
    if (filter === 'loss') return holding.profitLoss < 0;
    if (filter === 'stock') return (holding.assetType || 'STOCK') === 'STOCK';
    if (filter === 'gold') return (holding.assetType || 'STOCK') === 'GOLD' || (holding.assetType || 'STOCK') === 'COMMODITY';
    if (filter === 'bond') return (holding.assetType || 'STOCK') === 'BOND';
    return true;
  });

  const totalValue = holdings.reduce((sum, h) => sum + h.value, 0);
  const totalPL = holdings.reduce((sum, h) => sum + h.profitLoss, 0);

  const handleAddPosition = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!addForm.ticker || !addForm.quantity || !addForm.avgBuyPrice) return;
    setAdding(true);
    try {
      const newHolding = await addAsset(
        addForm.ticker.toUpperCase(),
        parseFloat(addForm.quantity),
        parseFloat(addForm.avgBuyPrice),
        addForm.assetType,
      );
      setHoldings((prev) => [...prev, newHolding]);
      setAddForm({ ticker: '', quantity: '', avgBuyPrice: '', assetType: 'STOCK' });
      setShowAddModal(false);
    } catch (error) {
      console.error('Failed to add position:', error);
    } finally {
      setAdding(false);
    }
  };

  const sparklineData = useMemo(() => {
    const map: Record<string, number[]> = {};
    holdings.forEach((h) => {
      map[h.symbol] = Array.from({ length: 30 }, () => Math.random() * 100 + 50);
    });
    return map;
  }, [holdings]);

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[calc(100vh-3rem)]">
        <div className="text-center">
          <div className="w-12 h-12 border-4 border-[rgb(var(--color-border))] border-t-[rgb(var(--color-text-primary))] rounded-full animate-spin mx-auto mb-4"></div>
          <p className="text-sm text-[rgb(var(--color-text-secondary))]">Loading holdings...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="p-6 md:p-8 space-y-6 max-w-[1800px] mx-auto">
      {/* Page header */}
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-4xl md:text-5xl font-black tracking-tight mb-2">HOLDINGS</h1>
          <p className="text-base text-[rgb(var(--color-text-secondary))]">
            Real-time surveillance of your equity positions
          </p>
        </div>
        <button
          onClick={() => setShowAddModal(true)}
          className="glass-card px-4 py-2.5 font-medium text-sm flex items-center gap-2 hover:opacity-80 transition-opacity"
        >
          <Plus className="w-4 h-4" strokeWidth={2} />
          Add Position
        </button>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="glass-card p-6">
          <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-2">
            Total Value
          </div>
          <div className="financial text-3xl font-semibold tracking-tight">
            {formatCurrency(totalValue)}
          </div>
        </div>
        <div className="glass-card p-6">
          <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-2">
            Total P/L
          </div>
          <div className={`financial text-3xl font-semibold tracking-tight ${totalPL >= 0 ? 'text-gain' : 'text-loss'}`}>
            {formatCurrency(totalPL)}
          </div>
        </div>
        <div className="glass-card p-6">
          <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-2">
            Positions
          </div>
          <div className="financial text-3xl font-semibold tracking-tight">
            {holdings.length}
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className="flex items-center gap-2 flex-wrap">
        {[
          { id: 'all', label: 'All' },
          { id: 'stock', label: 'Stocks' },
          { id: 'gold', label: 'Gold' },
          { id: 'bond', label: 'Bonds' },
          { id: 'profit', label: 'Profit' },
          { id: 'loss', label: 'Loss' },
        ].map(f => (
          <button
            key={f.id}
            onClick={() => setFilter(f.id as typeof filter)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-all ${
              filter === f.id
                ? 'bg-[rgb(var(--color-text-primary))] text-[rgb(var(--color-bg-primary))]'
                : 'glass-card'
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>

      {/* Holdings list */}
      <div className="space-y-3">
        {filteredHoldings.map((holding) => (
          <div
            key={holding.id}
            className="relative glass-card p-5 overflow-hidden transition-all hover:scale-[1.002]"
          >
            {/* Left border accent */}
            <div 
              className={`absolute left-0 top-0 bottom-0 w-1 ${
                holding.profitLoss >= 0 ? 'bg-gain' : 'bg-loss'
              }`} 
            />

            <div className="grid grid-cols-12 gap-6 items-center">
              {/* Symbol and name */}
              <div className="col-span-3">
                <div className="flex items-center gap-3">
                  <div>
                    <div className="financial text-xl font-semibold mb-1">{holding.symbol}</div>
                    <div className="text-sm text-[rgb(var(--color-text-secondary))] mb-1">
                      {holding.name}
                    </div>
                    <div className="flex items-center gap-2">
                      <div className="label-uppercase text-[rgb(var(--color-text-tertiary))]">
                        {holding.sector}
                      </div>
                      {holding.assetType && holding.assetType !== 'STOCK' && (
                        <span
                          className="text-xs px-1.5 py-0.5 rounded font-medium"
                          style={{
                            background: holding.assetType === 'GOLD' ? 'rgba(245,158,11,0.15)' : 'rgba(59,130,246,0.15)',
                            color: holding.assetType === 'GOLD' ? '#f59e0b' : '#3b82f6',
                          }}
                        >
                          {holding.assetType}
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              </div>

              {/* Sparkline */}
              <div className="col-span-2 flex justify-center">
                <Sparkline 
                  data={sparklineData[holding.symbol] || []} 
                  width={160} 
                  height={50}
                  color={holding.profitLoss >= 0 ? 'rgb(var(--color-gain))' : 'rgb(var(--color-loss))'}
                />
              </div>

              {/* Metrics */}
              <div className="col-span-7 grid grid-cols-5 gap-6">
                <div>
                  <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-1.5">Shares</div>
                  <div className="financial font-semibold">{holding.shares}</div>
                </div>
                <div>
                  <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-1.5">Avg Cost</div>
                  <div className="financial font-semibold text-sm">{formatCurrency(holding.avgCost)}</div>
                </div>
                <div>
                  <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-1.5">Value</div>
                  <div className="financial font-semibold text-sm">{formatCurrency(holding.value)}</div>
                </div>
                <div>
                  <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-1.5">Today</div>
                  <div className={`flex items-center gap-1 ${holding.dailyChange >= 0 ? 'text-gain' : 'text-loss'}`}>
                    {holding.dailyChange >= 0 ? (
                      <ArrowUpRight className="w-3.5 h-3.5" strokeWidth={2} />
                    ) : (
                      <ArrowDownRight className="w-3.5 h-3.5" strokeWidth={2} />
                    )}
                    <span className="financial font-semibold text-sm">
                      {formatPercent(holding.dailyChangePercent)}
                    </span>
                  </div>
                </div>
                <div className="text-right">
                  <div className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-1.5">Total P/L</div>
                  <div className={`financial font-semibold ${holding.profitLoss >= 0 ? 'text-gain' : 'text-loss'}`}>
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

      {/* Add Position Modal */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
          <div
            className="absolute inset-0 bg-black/60 backdrop-blur-sm"
            onClick={() => setShowAddModal(false)}
          />
          <div className="relative glass-card p-6 w-full max-w-md mx-4 space-y-5">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-semibold">Add Position</h2>
              <button
                onClick={() => setShowAddModal(false)}
                className="p-1 hover:opacity-60 transition-opacity"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <form onSubmit={handleAddPosition} className="space-y-4">
              <div>
                <label className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-1.5 block">
                  Asset Type
                </label>
                <div className="flex gap-2">
                  {[
                    { id: 'STOCK', label: 'Stock' },
                    { id: 'GOLD', label: 'Gold' },
                    { id: 'BOND', label: 'Bond' },
                  ].map(t => (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => setAddForm(f => ({ ...f, assetType: t.id }))}
                      className={`flex-1 py-2 rounded-lg text-sm font-medium border transition-all ${
                        addForm.assetType === t.id
                          ? 'border-[rgb(var(--color-accent))] bg-[rgba(34,197,94,0.1)] text-[#22c55e]'
                          : 'border-[rgb(var(--color-border))] bg-[rgb(var(--color-bg-tertiary))] text-[rgb(var(--color-text-secondary))]'
                      }`}
                    >
                      {t.label}
                    </button>
                  ))}
                </div>
                {addForm.assetType === 'GOLD' && (
                  <p className="text-xs mt-1.5" style={{ color: 'rgb(var(--color-text-tertiary))' }}>
                    Suggested tickers: GLD, IAU, GC=F
                  </p>
                )}
                {addForm.assetType === 'BOND' && (
                  <p className="text-xs mt-1.5" style={{ color: 'rgb(var(--color-text-tertiary))' }}>
                    Suggested tickers: TLT, BND, AGG, IEF
                  </p>
                )}
              </div>
              <div>
                <label className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-1.5 block">
                  Ticker Symbol
                </label>
                <input
                  type="text"
                  value={addForm.ticker}
                  onChange={(e) => setAddForm((f) => ({ ...f, ticker: e.target.value }))}
                  placeholder={addForm.assetType === 'GOLD' ? 'e.g. GLD' : addForm.assetType === 'BOND' ? 'e.g. TLT' : 'e.g. AAPL'}
                  className="w-full bg-[rgb(var(--color-bg-tertiary))] border border-[rgb(var(--color-border))] rounded-lg px-4 py-2.5 text-sm font-medium focus:outline-none focus:ring-1 focus:ring-[rgb(var(--color-accent))]"
                  required
                />
              </div>
              <div>
                <label className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-1.5 block">
                  Quantity
                </label>
                <input
                  type="number"
                  step="any"
                  min="0.01"
                  value={addForm.quantity}
                  onChange={(e) => setAddForm((f) => ({ ...f, quantity: e.target.value }))}
                  placeholder="e.g. 50"
                  className="w-full bg-[rgb(var(--color-bg-tertiary))] border border-[rgb(var(--color-border))] rounded-lg px-4 py-2.5 text-sm font-medium focus:outline-none focus:ring-1 focus:ring-[rgb(var(--color-accent))]"
                  required
                />
              </div>
              <div>
                <label className="label-uppercase text-[rgb(var(--color-text-tertiary))] mb-1.5 block">
                  Average Buy Price (₹)
                </label>
                <input
                  type="number"
                  step="any"
                  min="0.01"
                  value={addForm.avgBuyPrice}
                  onChange={(e) => setAddForm((f) => ({ ...f, avgBuyPrice: e.target.value }))}
                  placeholder="e.g. 150.25"
                  className="w-full bg-[rgb(var(--color-bg-tertiary))] border border-[rgb(var(--color-border))] rounded-lg px-4 py-2.5 text-sm font-medium focus:outline-none focus:ring-1 focus:ring-[rgb(var(--color-accent))]"
                  required
                />
              </div>
              <button
                type="submit"
                disabled={adding}
                className="w-full bg-[rgb(var(--color-accent))] text-white rounded-lg px-4 py-2.5 text-sm font-semibold hover:opacity-90 transition-opacity disabled:opacity-50"
              >
                {adding ? 'Adding...' : 'Add Position'}
              </button>
            </form>
          </div>
        </div>
      )}

      {/* Activity log */}
      <div className="glass-card p-6">
        <h2 className="text-xl font-semibold mb-4">Recent Activity</h2>
        <div className="space-y-2 financial text-xs">
          <div className="flex items-center gap-4 p-3 hover:bg-[rgb(var(--color-bg-tertiary))] rounded-lg transition-colors">
            <span className="text-[rgb(var(--color-text-tertiary))] w-20">14:32:41</span>
            <span className="text-gain font-semibold w-16">[BUY]</span>
            <span className="flex-1">Executed 50.00 NVDA @ $921.40</span>
            <span className="text-[rgb(var(--color-text-tertiary))]">NASDAQ</span>
          </div>
          <div className="flex items-center gap-4 p-3 hover:bg-[rgb(var(--color-bg-tertiary))] rounded-lg transition-colors">
            <span className="text-[rgb(var(--color-text-tertiary))] w-20">14:21:46</span>
            <span className="text-loss font-semibold w-16">[LIMIT]</span>
            <span className="flex-1">Order Placed AAPL 100.00 @ $185.00</span>
            <span className="text-[rgb(var(--color-text-tertiary))]">NYSE</span>
          </div>
          <div className="flex items-center gap-4 p-3 hover:bg-[rgb(var(--color-bg-tertiary))] rounded-lg transition-colors">
            <span className="text-[rgb(var(--color-text-tertiary))] w-20">14:21:12</span>
            <span className="text-[rgb(var(--color-text-secondary))] font-semibold w-16">[INFO]</span>
            <span className="flex-1">Margin requirements updated for sector: TECH</span>
            <span className="text-[rgb(var(--color-text-tertiary))]">SYSTEM</span>
          </div>
          <div className="flex items-center gap-4 p-3 hover:bg-[rgb(var(--color-bg-tertiary))] rounded-lg transition-colors">
            <span className="text-[rgb(var(--color-text-tertiary))] w-20">14:20:59</span>
            <span className="text-loss font-semibold w-16">[SELL]</span>
            <span className="flex-1">Executed 12.50 BTC @ $44,210.00</span>
            <span className="text-[rgb(var(--color-text-tertiary))]">COINBASE</span>
          </div>
        </div>
      </div>
    </div>
  );
}