import { Outlet } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { DesktopSidebar } from './Sidebar';
import { Topbar } from './Topbar';
import { ToastRegion, useToast } from '@/components/ui/Toast';
import { getCurrentUser } from '@/api';
import { createContext, useContext } from 'react';
import type { User } from '@/types';
import type { ToastVariant } from '@/components/ui/Toast';
import { useAuth } from '@/features/auth/AuthContext';

interface AppContextValue {
  user: User | undefined;
  addToast: (message: string, variant?: ToastVariant) => void;
}

const AppContext = createContext<AppContextValue>({
  user: undefined,
  addToast: () => {},
});

export const useAppContext = () => useContext(AppContext);

export function AppLayout() {
  const { toasts, addToast, dismissToast } = useToast();
  const { user: authUser } = useAuth();

  const { data: userResp } = useQuery({
    queryKey: ['currentUser'],
    queryFn: getCurrentUser,
    staleTime: 5 * 60 * 1000,
  });

  const user = authUser || userResp?.data;

  return (
    <AppContext.Provider value={{ user, addToast }}>
      {/* Skip to main content link (WCAG 2.4.1) */}
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:px-4 focus:py-2.5 focus:bg-[#005A37] focus:text-white focus:rounded-lg focus:shadow-lg focus:font-semibold focus:outline-none focus:ring-2 focus:ring-white"
      >
        Skip to main content
      </a>

      {/* Desktop sidebar (fixed 248px, hidden below 1024px) */}
      <DesktopSidebar />

      {/* Top bar (with hamburger on mobile, search, notifications, profile) */}
      <Topbar
        userName={user?.name ? user.name.split(' ')[0] : 'Jason'}
        userRole={user?.role}
        userInitials={user?.avatarInitials}
      />

      {/* Main content area */}
      <main
        id="main-content"
        tabIndex={-1}
        className="lg:ml-[248px] pt-16 min-h-screen bg-[#F4F5F7] overflow-x-clip outline-none"
      >
        <div className="px-3 sm:px-6 lg:px-8 py-4 sm:py-6 max-w-[1600px] mx-auto w-full">
          <Outlet />
        </div>
      </main>

      {/* Toast notifications */}
      <ToastRegion toasts={toasts} onDismiss={dismissToast} />
    </AppContext.Provider>
  );
}
