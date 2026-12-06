import { useEffect, useRef } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  ShieldPlus,
  History,
  Globe,
  Bug,
  FileText,
  Bell,
  Settings,
  BookOpen,
  LogOut,
  X,
  ShieldCheck,
  Palette,
  Shield,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import { useAuth } from '@/features/auth/AuthContext';

// ─────────────────────────────────────────────
// Nav items config (Matches approved route map)
// ─────────────────────────────────────────────
const MONITORING_LINKS = [
  { to: '/', label: 'Overview', Icon: LayoutDashboard, end: true },
  { to: '/assessments/new', label: 'New Assessment', Icon: ShieldPlus },
  { to: '/assessments', label: 'Assessments History', Icon: History, end: true },
  { to: '/assets', label: 'Assets', Icon: Globe },
  { to: '/vulnerabilities', label: 'Vulnerabilities', Icon: Bug },
  { to: '/reports', label: 'Reports', Icon: FileText },
];

const SYSTEM_LINKS = [
  { to: '/notifications', label: 'Notifications', Icon: Bell, badge: true },
  { to: '/settings', label: 'Settings', Icon: Settings },
  { to: '/help', label: 'Help & Docs', Icon: BookOpen },
  { to: '/dev/tokens', label: 'Design Tokens', Icon: Palette },
];

// ─────────────────────────────────────────────
// NavItem
// ─────────────────────────────────────────────
interface NavItemProps {
  to: string;
  label: string;
  Icon: React.ElementType;
  badge?: boolean;
  end?: boolean;
  onClick?: () => void;
}

function NavItem({ to, label, Icon, badge, end, onClick }: NavItemProps) {
  return (
    <NavLink
      to={to}
      end={end}
      onClick={onClick}
      className={({ isActive }) =>
        cn(
          'flex items-center gap-3 px-3 py-2 rounded-lg text-label-lg font-medium transition-colors min-h-[44px]',
          isActive
            ? 'bg-[#1B5238] text-white font-semibold shadow-sm'
            : 'text-[#3f4942] hover:bg-[#e4f1e7] hover:text-[#17211B]',
        )
      }
    >
      {({ isActive }) => (
        <>
          <Icon
            size={18}
            aria-hidden="true"
            className={isActive ? 'text-white' : 'text-[#69756D]'}
          />
          <span className="truncate">{label}</span>
          {badge && (
            <span
              className="ml-auto w-2 h-2 rounded-full bg-[#CF1919]"
              aria-label="Has unread notifications"
            />
          )}
        </>
      )}
    </NavLink>
  );
}

// ─────────────────────────────────────────────
// SidebarContent — shared between desktop/mobile
// ─────────────────────────────────────────────
interface SidebarContentProps {
  onNavClick?: () => void;
}

function SidebarContent({ onNavClick }: SidebarContentProps) {
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  const handleLogout = () => {
    logout();
    navigate('/login');
    if (onNavClick) onNavClick();
  };

  return (
    <div className="flex flex-col h-full bg-white">
      {/* Logo */}
      <div className="h-16 px-4 flex items-center gap-3 border-b border-[#E5E7EB] shrink-0">
        <div className="w-9 h-9 rounded-lg bg-[#1B5238] flex items-center justify-center shrink-0 shadow-sm">
          <ShieldCheck size={20} className="text-white" aria-hidden="true" />
        </div>
        <div className="flex flex-col min-w-0">
          <span className="text-title-md text-[#17211B] font-bold tracking-tight truncate">
            ReconShield
          </span>
          <span className="text-label-sm text-[#69756D] uppercase tracking-wider font-semibold">
            Cybersecurity SaaS
          </span>
        </div>
      </div>

      {/* Nav sections */}
      <div className="flex-1 overflow-y-auto py-4 px-3 flex flex-col gap-6">
        {/* Assessor Scope Badge Card (Mobile Drawer only) */}
        <div className="p-3 rounded-xl bg-[#EAF7ED] border border-[#B3EDC9] flex flex-col gap-2 lg:hidden">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-full bg-[#1B5238] text-white flex items-center justify-center text-xs font-bold shrink-0">
              {user?.avatarInitials || 'JS'}
            </div>
            <div className="flex flex-col min-w-0">
              <span className="text-xs font-bold text-[#17211B] truncate">{user?.name || 'Jason Rivera'}</span>
              <span className="text-[10px] text-[#69756D] truncate">Lead Assessor • SEC-7729-JS</span>
            </div>
            <span className="ml-auto text-[9px] font-bold px-1.5 py-0.5 rounded bg-[#26734D] text-white shrink-0">DEMO</span>
          </div>
          <div className="flex items-center gap-1.5 text-[11px] font-mono text-[#26734D] bg-white px-2.5 py-1 rounded-lg border border-[#C2E8CE]">
            <span className="w-1.5 h-1.5 rounded-full bg-[#26734D] shrink-0" />
            <span className="text-[#69756D] text-[10px]">SCOPE:</span>
            <span className="font-semibold truncate">demo.example.com</span>
          </div>
        </div>

        {/* Monitoring */}
        <nav aria-label="Monitoring navigation">
          <span className="px-3 text-label-sm text-[#69756D] uppercase tracking-wider font-semibold mb-1 block">
            Monitoring
          </span>
          <ul className="flex flex-col gap-0.5 list-none p-0 m-0">
            {MONITORING_LINKS.map((link) => (
              <li key={link.to}>
                <NavItem {...link} onClick={onNavClick} />
              </li>
            ))}
          </ul>
        </nav>

        {/* System */}
        <nav aria-label="System navigation">
          <span className="px-3 text-label-sm text-[#69756D] uppercase tracking-wider font-semibold mb-1 block">
            System
          </span>
          <ul className="flex flex-col gap-0.5 list-none p-0 m-0">
            {SYSTEM_LINKS.map((link) => (
              <li key={link.to}>
                <NavItem {...link} onClick={onNavClick} />
              </li>
            ))}
          </ul>
        </nav>
      </div>

      {/* Security Notice Card */}
      <div className="p-3 shrink-0">
        <div className="rounded-xl bg-[#17211B] text-white p-4 flex flex-col gap-2">
          <div className="flex items-center gap-1.5 text-[#A6F3C4]">
            <Shield size={16} aria-hidden="true" />
            <span className="text-label-md font-semibold tracking-wide uppercase">
              Security Notice
            </span>
          </div>
          <p className="text-title-md font-semibold text-white leading-snug">
            Secure your digital presence
          </p>
          <p className="text-body-sm text-[#BFC9C0] leading-relaxed">
            Understand your website's security posture and resolve weaknesses before they
            become incidents.
          </p>
          <button
            onClick={() => {
              navigate('/help');
              if (onNavClick) onNavClick();
            }}
            className="mt-1 inline-flex items-center justify-center py-2 px-4 bg-[#26734D] hover:bg-[#1B5238] text-white rounded-lg text-label-md font-semibold transition-colors focus-visible:ring-2 focus-visible:ring-white"
          >
            View Security Guide
          </button>
        </div>
      </div>

      {/* Logout */}
      <div className="px-3 pb-3 shrink-0">
        <button
          onClick={handleLogout}
          className="w-full flex items-center gap-3 px-3 py-2 rounded-lg text-label-lg text-[#3f4942] hover:bg-[#e4f1e7] hover:text-[#17211B] transition-colors min-h-[44px]"
          aria-label="Sign out"
        >
          <LogOut size={18} className="text-[#69756D]" aria-hidden="true" />
          <span>Profile / Logout</span>
        </button>
      </div>
    </div>
  );
}

// ─────────────────────────────────────────────
// DesktopSidebar — fixed 248px, hidden below 1024px
// ─────────────────────────────────────────────
export function DesktopSidebar() {
  return (
    <aside
      className="fixed left-0 top-0 h-screen w-[248px] bg-white z-50 flex flex-col border-r border-[#E5E7EB] overflow-hidden hidden lg:flex"
      aria-label="Main navigation sidebar"
    >
      <SidebarContent />
    </aside>
  );
}

// ─────────────────────────────────────────────
// MobileDrawer — overlay drawer below 1024px
// Keyboard operable (Escape to close, scroll lock, focus trap)
// ─────────────────────────────────────────────
interface MobileDrawerProps {
  isOpen: boolean;
  onClose: () => void;
}

export function MobileDrawer({ isOpen, onClose }: MobileDrawerProps) {
  const firstFocusRef = useRef<HTMLButtonElement>(null);
  const drawerRef = useRef<HTMLDivElement>(null);

  // Focus trap: focus first element when open
  useEffect(() => {
    if (isOpen) {
      firstFocusRef.current?.focus();
    }
  }, [isOpen]);

  // Escape key closes drawer
  useEffect(() => {
    if (!isOpen) return;
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    document.addEventListener('keydown', handler);
    return () => document.removeEventListener('keydown', handler);
  }, [isOpen, onClose]);

  // Prevent body scroll when open (scroll lock)
  useEffect(() => {
    if (isOpen) {
      document.body.style.overflow = 'hidden';
    } else {
      document.body.style.overflow = '';
    }
    return () => {
      document.body.style.overflow = '';
    };
  }, [isOpen]);

  if (!isOpen) return null;

  return (
    <>
      {/* Overlay backdrop */}
      <div
        className="drawer-overlay lg:hidden"
        onClick={onClose}
        aria-hidden="true"
      />
      {/* Drawer panel */}
      <div
        ref={drawerRef}
        role="dialog"
        aria-modal="true"
        aria-label="Navigation menu"
        className="fixed left-0 top-0 h-screen w-[280px] bg-white z-50 shadow-xl flex flex-col lg:hidden"
      >
        {/* Close button */}
        <div className="absolute top-4 right-4 z-10">
          <button
            ref={firstFocusRef}
            onClick={onClose}
            aria-label="Close navigation menu"
            className="p-2 rounded-lg text-[#69756D] hover:bg-[#e4f1e7] transition-colors focus-visible:ring-2 focus-visible:ring-[#26734D] min-w-[44px] min-h-[44px] flex items-center justify-center"
          >
            <X size={20} aria-hidden="true" />
          </button>
        </div>
        <SidebarContent onNavClick={onClose} />
      </div>
    </>
  );
}
