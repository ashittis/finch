import React, { useEffect, useState } from 'react';

interface TickerItem {
  symbol: string;
  price: string;
  change: string;
  changePercent: string;
  isPositive: boolean;
}

const mockTickers: TickerItem[] = [
  { symbol: 'BTC/USD', price: '$42,150.23', change: '+1,245.67', changePercent: '+3.04%', isPositive: true },
  { symbol: 'ETH/BTC', price: '0.05234', change: '-0.00012', changePercent: '-0.23%', isPositive: false },
  { symbol: 'TSLA', price: '$245.67', change: '+5.23', changePercent: '+2.18%', isPositive: true },
  { symbol: 'NVDA', price: '$892.45', change: '+18.92', changePercent: '+2.17%', isPositive: true },
  { symbol: 'AAPL', price: '$178.45', change: '-2.34', changePercent: '-1.29%', isPositive: false },
  { symbol: 'MSFT', price: '$420.12', change: '+12.45', changePercent: '+3.05%', isPositive: true },
  { symbol: 'GOOGL', price: '$142.67', change: '+3.21', changePercent: '+2.30%', isPositive: true },
  { symbol: 'AMZN', price: '$178.90', change: '-1.23', changePercent: '-0.68%', isPositive: false },
  { symbol: 'META', price: '$487.23', change: '+8.45', changePercent: '+1.77%', isPositive: true },
  { symbol: 'BTC/USD', price: '$42,150.23', change: '+1,245.67', changePercent: '+3.04%', isPositive: true },
];

export function TickerBar() {
  const [tickers, setTickers] = useState(mockTickers);

  // Simulate real-time updates
  useEffect(() => {
    const interval = setInterval(() => {
      setTickers(prev => prev.map(ticker => ({
        ...ticker,
        // Random small price fluctuation for demo
        price: ticker.price,
      })));
    }, 3000);

    return () => clearInterval(interval);
  }, []);

  return (
    <div className="h-12 bg-[rgb(var(--color-surface))] border-b border-[rgb(var(--color-border))] overflow-hidden">
      <div className="h-full flex items-center animate-ticker hover:pause">
        <div className="flex items-center gap-8 px-4">
          {[...tickers, ...tickers].map((ticker, idx) => (
            <div key={`${ticker.symbol}-${idx}`} className="flex items-center gap-4 whitespace-nowrap">
              <span className="label-uppercase text-[rgb(var(--color-text-tertiary))] font-semibold">
                {ticker.symbol}
              </span>
              <span className="financial text-sm font-semibold text-[rgb(var(--color-text-primary))]">
                {ticker.price}
              </span>
              <span 
                className={`financial text-xs font-bold px-2 py-1 rounded-full ${
                  ticker.isPositive 
                    ? 'bg-gain/10 text-gain' 
                    : 'bg-loss/10 text-loss'
                }`}
              >
                {ticker.changePercent}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}