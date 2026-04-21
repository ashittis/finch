import { useEffect, useState } from 'react';
import { getMarketNews, getPortfolioNews } from '../lib/api';
import type { NewsItem } from '../lib/types';
import { Search, Clock, TrendingUp } from 'lucide-react';

export default function News() {
  const [news, setNews] = useState<NewsItem[]>([]);
  const [filter, setFilter] = useState<'all' | 'portfolio' | 'watchlist'>('portfolio');
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');

  useEffect(() => {
    async function loadNews() {
      setLoading(true);
      try {
        let data: NewsItem[];
        if (filter === 'all') {
          const [market, portfolio] = await Promise.all([getMarketNews(), getPortfolioNews()]);
          // Merge and deduplicate by id
          const seen = new Set<string>();
          data = [...portfolio, ...market].filter(n => {
            if (seen.has(n.id)) return false;
            seen.add(n.id);
            return true;
          });
        } else if (filter === 'portfolio') {
          data = await getPortfolioNews();
        } else {
          data = await getMarketNews();
        }
        setNews(data);
      } catch (error) {
        console.error('Failed to load news:', error);
      } finally {
        setLoading(false);
      }
    }
    loadNews();
  }, [filter]);

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[calc(100vh-2.5rem)]">
        <div className="text-center">
          <div className="w-12 h-12 border-4 border-[rgb(var(--color-border))] border-t-[rgb(var(--color-text-primary))] rounded-full animate-spin mx-auto mb-4"></div>
          <p className="text-sm text-[rgb(var(--color-text-secondary))]">Loading news...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="p-6 md:p-8 space-y-6 max-w-[1400px] mx-auto">
      {/* Page header */}
      <div className="space-y-2">
        <h1 className="text-4xl md:text-5xl font-black tracking-tight">NEWS</h1>
        <p className="text-lg text-[rgb(var(--color-text-secondary))]">
          LATEST MARKET UPDATES • GLOBAL TERMINAL 2.0
        </p>
      </div>

      {/* Filters and search */}
      <div className="flex items-center gap-3 flex-wrap">
        <button
          onClick={() => setFilter('all')}
          className={`px-5 py-2.5 rounded-lg font-bold text-sm transition-colors ${
            filter === 'all'
              ? 'bg-[rgb(var(--color-text-primary))] text-[rgb(var(--color-bg-primary))]'
              : 'glass-card hover:bg-[rgb(var(--color-bg-tertiary))]'
          }`}
        >
          ALL NEWS
        </button>
        <button
          onClick={() => setFilter('portfolio')}
          className={`px-5 py-2.5 rounded-lg font-bold text-sm transition-colors ${
            filter === 'portfolio'
              ? 'bg-[rgb(var(--color-text-primary))] text-[rgb(var(--color-bg-primary))]'
              : 'glass-card hover:bg-[rgb(var(--color-bg-tertiary))]'
          }`}
        >
          PORTFOLIO
        </button>
        <button
          onClick={() => setFilter('watchlist')}
          className={`px-5 py-2.5 rounded-lg font-bold text-sm transition-colors ${
            filter === 'watchlist'
              ? 'bg-[rgb(var(--color-text-primary))] text-[rgb(var(--color-bg-primary))]'
              : 'glass-card hover:bg-[rgb(var(--color-bg-tertiary))]'
          }`}
        >
          WATCHLIST
        </button>

        <div className="ml-auto flex-1 max-w-md">
          <div className="glass-card px-4 py-2.5 flex items-center gap-3">
            <Search className="w-4 h-4 text-[rgb(var(--color-text-tertiary))]" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search keywords or symbols..."
              className="flex-1 bg-transparent border-none outline-none text-sm placeholder:text-[rgb(var(--color-text-tertiary))]"
            />
          </div>
        </div>
      </div>

      {/* News grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {news
          .filter((item) => {
            if (!searchQuery) return true;
            const q = searchQuery.toLowerCase();
            return (
              item.headline.toLowerCase().includes(q) ||
              item.summary.toLowerCase().includes(q) ||
              item.relatedSymbols.some((s) => s.toLowerCase().includes(q))
            );
          })
          .map((item, index) => {
          const isUrgent = index % 4 === 0;
          const isMarketOpen = index % 3 === 0;
          
          return (
            <article
              key={`${item.id}-${index}`}
              className="glass-card p-6 hover:bg-[rgba(255,255,255,0.08)] transition-all cursor-pointer group"
            >
              {/* Tags */}
              <div className="flex items-center gap-2 mb-4">
                {isUrgent && (
                  <span className="px-2 py-1 bg-loss text-[rgb(var(--color-bg-primary))] text-xs font-bold rounded">
                    URGENT
                  </span>
                )}
                {isMarketOpen && (
                  <span className="px-2 py-1 bg-gain text-[rgb(var(--color-bg-primary))] text-xs font-bold rounded">
                    MARKET OPEN
                  </span>
                )}
                <span className="label-uppercase text-[rgb(var(--color-text-tertiary))]">
                  {item.source}
                </span>
              </div>

              {/* Headline */}
              <h2 className="text-2xl font-black mb-3 leading-tight group-hover:text-gain transition-colors">
                {item.headline}
              </h2>

              {/* Summary */}
              <p className="text-[rgb(var(--color-text-secondary))] mb-4 leading-relaxed">
                {item.summary}
              </p>

              {/* Footer */}
              <div className="flex items-center justify-between pt-4 border-t border-[rgb(var(--color-border))]">
                <div className="flex items-center gap-4">
                  {item.relatedSymbols.map((symbol) => (
                    <span
                      key={symbol}
                      className="px-2 py-1 bg-[rgb(var(--color-bg-tertiary))] rounded text-xs font-bold"
                    >
                      ${symbol}
                    </span>
                  ))}
                </div>
                <div className="flex items-center gap-2 text-xs text-[rgb(var(--color-text-tertiary))]">
                  <Clock className="w-3 h-3" />
                  <span>{item.publishedAt}</span>
                </div>
              </div>
            </article>
          );
        })}
      </div>

      {/* Featured story */}
      {news.length > 0 && (
        <div className="glass-card p-8 mt-8">
          <div className="flex items-center gap-2 mb-4">
            <TrendingUp className="w-5 h-5 text-gain" />
            <span className="label-uppercase text-[rgb(var(--color-text-tertiary))]">
              FEATURED STORY
            </span>
          </div>
          <h2 className="text-4xl font-black mb-4">
            {news[0].headline}
          </h2>
          <p className="text-lg text-[rgb(var(--color-text-secondary))] mb-6 leading-relaxed max-w-4xl">
            {news[0].summary}
          </p>
          {news[0].url && (
            <a href={news[0].url} target="_blank" rel="noopener noreferrer">
              <button className="px-6 py-3 bg-[rgb(var(--color-text-primary))] text-[rgb(var(--color-bg-primary))] rounded-lg font-bold hover:opacity-90 transition-opacity">
                READ FULL REPORT
              </button>
            </a>
          )}

          <div className="mt-6 pt-6 border-t border-[rgb(var(--color-border))] flex items-center gap-4 text-sm">
            <span className="label-uppercase text-[rgb(var(--color-text-tertiary))]">
              {news[0].source}
            </span>
            <span className="text-[rgb(var(--color-text-tertiary))]">•</span>
            <span className="text-[rgb(var(--color-text-tertiary))]">
              {news[0].publishedAt}
            </span>
          </div>
        </div>
      )}
    </div>
  );
}
