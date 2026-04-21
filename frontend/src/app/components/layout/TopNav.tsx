import React from 'react';
import { NavLink } from 'react-router';
import { Moon, Sun } from 'lucide-react';
import { useTheme } from '../ThemeProvider';

const navigation = [
  { name: 'Dashboard', href: '/' },
  { name: 'Holdings', href: '/holdings' },
  { name: 'Chat', href: '/chat' },
  { name: 'News', href: '/news' },
  { name: 'Reports', href: '/reports' },
];

export function TopNav() {
  const { theme, toggleTheme } = useTheme();
  
  return (
    <nav className="fixed top-0 left-0 right-0 h-16 bg-[rgb(var(--color-surface))]/80 backdrop-blur-xl border-b border-[rgb(var(--color-border))] z-50">
      <div className="h-full max-w-[1800px] mx-auto px-6 flex items-center relative">
        {/* Logo - left */}
        <h1 className="text-xl font-semibold tracking-tight">finch</h1>

        {/* Navigation links - absolutely centered */}
        <div className="hidden md:flex items-center gap-2 absolute left-1/2 -translate-x-1/2">
          {navigation.map((item) => (
            <NavLink
              key={item.name}
              to={item.href}
              end={item.href === '/'}
              className={({ isActive }) =>
                `px-4 py-2 rounded-xl text-sm font-medium transition-all ${
                  isActive
                    ? 'text-[rgb(var(--color-text-primary))] bg-[rgb(var(--color-bg-tertiary))]'
                    : 'text-[rgb(var(--color-text-secondary))] hover:text-[rgb(var(--color-text-primary))] hover:bg-[rgb(var(--color-bg-tertiary))]'
                }`
              }
            >
              {item.name}
            </NavLink>
          ))}
        </div>

        {/* Right side actions - pushed to the right */}
        <div className="flex items-center gap-3 ml-auto">
          <button
            onClick={toggleTheme}
            className="p-2 rounded-xl text-[rgb(var(--color-text-secondary))] hover:text-[rgb(var(--color-text-primary))] hover:bg-[rgb(var(--color-bg-tertiary))] transition-all"
            aria-label="Toggle theme"
          >
            {theme === 'dark' ? (
              <Sun className="w-5 h-5" strokeWidth={2} />
            ) : (
              <Moon className="w-5 h-5" strokeWidth={2} />
            )}
          </button>
        </div>
      </div>
    </nav>
  );
}
