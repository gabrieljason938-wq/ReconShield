import { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, Menu, Search, Settings, LogOut, Shield, ChevronDown } from 'lucide-react';
import { MobileDrawer } from './Sidebar';
import { cn } from '@/lib/utils';
import { useAuth } from '@/features/auth/AuthContext';
import { showGlobalToast } from '@/context/ToastContext';

interface TopbarProps {
  userName?: string;
  userRole?: string;
  userInitials?: string;
}

export function Topbar({ userName, userRole, userInitials }: TopbarProps) {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  const displayName = userName || user?.name || 'Jason Rivera';
  const displayRole = userRole || (user?.role === 'security_assessor' ? 'Security Assessor' : user?.role || 'Security Assessor');
  const displayInitials = userInitials || user?.avatarInitials || 'JR';
  const displayEmail = user?.email || 'jason.rivera@acmesecurity.io';

  // Close menu on outside click or escape key
  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape' && userMenuOpen) {
        setUserMenuOpen(false);
      }
    }
    function handleClickOutside(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setUserMenuOpen(false);
      }
    }
    if (userMenuOpen) {
      document.addEventListener('keydown', handleKeyDown);
      document.addEventListener('mousedown', handleClickOutside);
    }
    return () => {
      document.removeEventListener('keydown', handleKeyDown);
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, [userMenuOpen]);

  const handleLogout = async () => {
    setUserMenuOpen(false);
    await logout();
    showGlobalToast('Signed out successfully.', 'info', 'Logged Out');
    navigate('/login', { replace: true });
  };

  return (
    <>
      <header
        className={cn(
          'fixed top-0 right-0 left-0 lg:left-[248px] h-16 bg-white/95 backdrop-blur-md border-b border-[#E5E7EB] z-40',
          'flex items-center justify-between px-3 sm:px-4 lg:px-6 gap-2 sm:gap-4',
        )}
        aria-label="Application top bar"
      >
        {/* Left: hamburger (mobile) + search */}
        <div className="flex items-center gap-2 sm:gap-3 flex-1 max-w-xl">
          {/* Hamburger — visible below 1024px */}
          <button
            className="lg:hidden p-2 rounded-lg text-[#69756D] hover:bg-[#e4f1e7] transition-colors focus-visible:ring-2 focus-visible:ring-[#26734D] min-h-[44px] min-w-[44px] flex items-center justify-center shrink-0"
            onClick={() => setDrawerOpen(true)}
            aria-label="Open navigation menu"
            aria-expanded={drawerOpen}
            aria-controls="mobile-drawer"
          >
            <Menu size={22} aria-hidden="true" />
          </button>

          {/* Search Bar */}
          <div className="relative flex-1 max-w-md">
            <label htmlFor="global-search" className="sr-only">
              Search CVEs, endpoints, hosts, alerts
            </label>
            <Search
              size={16}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-[#69756D]"
              aria-hidden="true"
            />
            <input
              id="global-search"
              type="search"
              placeholder="Search CVEs, endpoints..."
              className="w-full h-9 sm:h-10 pl-9 pr-8 sm:pr-12 bg-[#F4F5F7] rounded-lg border border-[#E5E7EB] text-xs sm:text-sm text-[#17211B] placeholder:text-[#69756D] focus:bg-white focus:outline-none focus:border-[#26734D] focus:ring-1 focus:ring-[#26734D] transition-all"
            />
            <div className="absolute right-2.5 top-1/2 -translate-y-1/2 px-1.5 py-0.5 rounded bg-[#E5E7EB] text-[#69756D] text-[10px] font-mono select-none hidden sm:block">
              ⌘K
            </div>
          </div>

          {/* Active target pill — hidden below xl */}
          <div className="hidden xl:flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#EDF8F0] border border-[#DDF4E5]">
            <span className="w-2 h-2 rounded-full bg-[#26734D] animate-pulse" aria-hidden="true" />
            <span className="text-[11px] text-[#69756D] font-medium">Target:</span>
            <span className="text-[11px] font-semibold text-[#17211B] font-mono">
              https://demo.example.com
            </span>
          </div>
        </div>

        {/* Right: notifications + user profile button */}
        <div className="flex items-center gap-2 sm:gap-3 shrink-0">
          <button
            className="relative p-2 rounded-lg text-[#69756D] hover:bg-[#e4f1e7] hover:text-[#17211B] transition-colors min-h-[44px] min-w-[44px] flex items-center justify-center"
            aria-label="Notifications — 1 unread"
            onClick={() => navigate('/notifications')}
          >
            <Bell size={20} aria-hidden="true" />
            <span
              className="absolute top-2.5 right-2.5 w-2 h-2 rounded-full bg-[#CF1919]"
              aria-hidden="true"
            />
          </button>

          <div className="h-6 w-px bg-[#E5E7EB] hidden sm:block" aria-hidden="true" />

          {/* User menu / dropdown */}
          <div className="relative" ref={menuRef}>
            <button
              type="button"
              id="user-menu-button"
              className={cn(
                'flex items-center gap-2 rounded-xl p-1.5 transition-all focus-visible:ring-2 focus-visible:ring-[#26734D] min-h-[44px]',
                userMenuOpen ? 'bg-[#EDF8F0] text-[#1B5238]' : 'hover:bg-[#F4F5F7] text-[#17211B]',
              )}
              aria-label={`User menu for ${displayName}`}
              aria-haspopup="true"
              aria-expanded={userMenuOpen}
              onClick={() => setUserMenuOpen((prev) => !prev)}
            >
              <div className="hidden sm:flex flex-col text-right">
                <span className="text-xs text-[#17211B] font-semibold leading-tight">{displayName}</span>
                <span className="text-[10px] text-[#69756D] capitalize">{displayRole}</span>
              </div>
              <div className="w-8 h-8 rounded-full bg-[#1B5238] flex items-center justify-center text-white ring-2 ring-[#DDF4E5] shadow-xs">
                <span className="text-xs font-bold" aria-hidden="true">
                  {displayInitials}
                </span>
              </div>
              <ChevronDown
                size={14}
                className={cn('text-[#69756D] transition-transform duration-200 hidden sm:block', userMenuOpen && 'rotate-180')}
                aria-hidden="true"
              />
            </button>

            {/* Dropdown Menu */}
            {userMenuOpen && (
              <div
                role="menu"
                aria-orientation="vertical"
                aria-labelledby="user-menu-button"
                className="absolute right-0 mt-2 w-64 rounded-2xl bg-white border border-[#E5E7EB] shadow-lg py-2 z-50 animate-slide-in text-left"
              >
                {/* User Info Header */}
                <div className="px-4 py-3 border-b border-[#E5E7EB]">
                  <p className="text-xs font-bold text-[#17211B] truncate">{displayName}</p>
                  <p className="text-[11px] text-[#69756D] truncate mt-0.5">{displayEmail}</p>
                  <div className="mt-2 inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-[#EDF8F0] border border-[#DDF4E5] text-[10px] font-semibold text-[#1B5238]">
                    <span className="w-1.5 h-1.5 rounded-full bg-[#26734D]" />
                    {displayRole}
                  </div>
                </div>

                {/* Nav Links */}
                <div className="py-1">
                  <button
                    type="button"
                    role="menuitem"
                    className="w-full flex items-center gap-2.5 px-4 py-2 text-xs font-medium text-[#17211B] hover:bg-[#F4F5F7] transition-colors"
                    onClick={() => {
                      setUserMenuOpen(false);
                      navigate('/settings');
                    }}
                  >
                    <Settings size={15} className="text-[#69756D]" aria-hidden="true" />
                    Account Settings
                  </button>

                  <button
                    type="button"
                    role="menuitem"
                    className="w-full flex items-center gap-2.5 px-4 py-2 text-xs font-medium text-[#17211B] hover:bg-[#F4F5F7] transition-colors"
                    onClick={() => {
                      setUserMenuOpen(false);
                      navigate('/');
                    }}
                  >
                    <Shield size={15} className="text-[#69756D]" aria-hidden="true" />
                    Security Overview
                  </button>
                </div>

                <div className="border-t border-[#E5E7EB] my-1" />

                {/* Logout Action */}
                <div className="py-1">
                  <button
                    type="button"
                    role="menuitem"
                    id="logout-button"
                    className="w-full flex items-center gap-2.5 px-4 py-2 text-xs font-semibold text-[#DC2626] hover:bg-[#FEE2E2] transition-colors"
                    onClick={handleLogout}
                  >
                    <LogOut size={15} className="text-[#DC2626]" aria-hidden="true" />
                    Sign Out
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Mobile Drawer (visible when hamburger clicked below 1024px) */}
      <MobileDrawer isOpen={drawerOpen} onClose={() => setDrawerOpen(false)} />
    </>
  );
}
