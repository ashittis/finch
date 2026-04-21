import { createBrowserRouter } from 'react-router';
import { AppLayout } from './components/layout/AppLayout';
import Dashboard from './pages/Dashboard';
import Holdings from './pages/Holdings';
import Chat from './pages/Chat';
import News from './pages/News';
import Reports from './pages/Reports';

export const router = createBrowserRouter([
  {
    path: '/',
    element: <AppLayout />,
    children: [
      { index: true, element: <Dashboard /> },
      { path: 'holdings', element: <Holdings /> },
      { path: 'chat', element: <Chat /> },
      { path: 'news', element: <News /> },
      { path: 'reports', element: <Reports /> },
    ],
  },
]);
