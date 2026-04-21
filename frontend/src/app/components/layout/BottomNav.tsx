import React from 'react';
import { NavLink } from 'react-router';
import { LayoutDashboard, Briefcase, MessageSquare, Newspaper, FileText } from 'lucide-react';

const navigation = [
  { name: 'Dashboard', href: '/', icon: LayoutDashboard },
  { name: 'Holdings', href: '/holdings', icon: Briefcase },
  { name: 'Chat', href: '/chat', icon: MessageSquare },
  { name: 'News', href: '/news', icon: Newspaper },
  { name: 'Reports', href: '/reports', icon: FileText },
];

export function BottomNav() {
  return (
    <nav className="fixed bottom-0 left-0 right-0 h-20 bg-[rgb(var(--color-surface))] border-t border-[rgb(var(--color-border))] md:hidden backdrop-blur-xl">
      <div className="flex items-center justify-around h-full px-2">
        {navigation.map((item) => (
          <NavLink
            key={item.name}
            to={item.href}
            end={item.href === '/'}
            className={({ isActive }) =>
              `flex flex-col items-center justify-center gap-1 px-4 py-2 rounded-xl transition-all ${
                isActive
                  ? 'text-gain'
                  : 'text-[rgb(var(--color-text-tertiary))]'
              }`
            }
          >
            {({ isActive }) => (
              <>
                <item.icon className="w-6 h-6" strokeWidth={isActive ? 2.5 : 2} />
                <span className="text-[10px] font-semibold label-uppercase">{item.name}</span>
              </>
            )}
          </NavLink>
        ))}
      </div>
    </nav>
  );
}