import React from 'react';
import { NavLink } from 'react-router';
import { LayoutDashboard, Briefcase, MessageSquare, Newspaper, FileText, Moon, Sun } from 'lucide-react';
import { useTheme } from '../ThemeProvider';

const navigation = [
  { name: 'Dashboard', href: '/', icon: LayoutDashboard },
  { name: 'Holdings', href: '/holdings', icon: Briefcase },
  { name: 'Chat', href: '/chat', icon: MessageSquare },
  { name: 'News', href: '/news', icon: Newspaper },
  { name: 'Reports', href: '/reports', icon: FileText },
];

export function Sidebar() {
  const { theme, toggleTheme } = useTheme();
  
  return (
    <aside className="fixed left-0 top-0 h-screen w-48 bg-[rgb(var(--color-surface))] border-r border-[rgb(var(--color-border))] flex flex-col">
      {/* Logo */}
      <div className="h-16 flex items-center px-6 border-b border-[rgb(var(--color-border))]">
        <h1 className="text-xl font-black tracking-tight">FINCH</h1>
      </div>
      
      {/* Navigation */}
      <nav className="flex-1 px-3 py-6 space-y-2">
        {navigation.map((item) => (
          <NavLink
            key={item.name}
            to={item.href}
            end={item.href === '/'}
            className={({ isActive }) =>
              `flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-semibold transition-all ${
                isActive
                  ? 'glass-card-active text-[rgb(var(--color-text-primary))]'
                  : 'text-[rgb(var(--color-text-secondary))] hover:text-[rgb(var(--color-text-primary))] hover:bg-[rgb(var(--color-bg-tertiary))]'
              }`
            }
          >
            {({ isActive }) => (
              <>
                <item.icon className="w-5 h-5" strokeWidth={2.5} />
                <span>{item.name}</span>
              </>
            )}
          </NavLink>
        ))}
      </nav>
      
      {/* Theme toggle */}
      <div className="p-3 border-t border-[rgb(var(--color-border))]">
        <button
          onClick={toggleTheme}
          className="flex items-center justify-center w-full h-10 rounded-xl text-[rgb(var(--color-text-secondary))] hover:text-[rgb(var(--color-text-primary))] hover:bg-[rgb(var(--color-bg-tertiary))] transition-colors"
          aria-label="Toggle theme"
        >
          {theme === 'dark' ? (
            <Sun className="w-5 h-5" strokeWidth={2.5} />
          ) : (
            <Moon className="w-5 h-5" strokeWidth={2.5} />
          )}
        </button>
      </div>
    </aside>
  );
}