import React from 'react';
import { Outlet } from 'react-router';
import { TopNav } from './TopNav';
import { BottomNav } from './BottomNav';
import { TickerBar } from './TickerBar';

export function AppLayout() {
  return (
    <div className="min-h-screen bg-[rgb(var(--color-bg-primary))]">
      {/* Top navigation */}
      <TopNav />
      
      {/* Main content area */}
      <div className="pt-16">
        <TickerBar />
        
        <main className="min-h-[calc(100vh-7rem)] pb-20 md:pb-0">
          <Outlet />
        </main>
      </div>
      
      {/* Mobile bottom nav */}
      <BottomNav />
    </div>
  );
}