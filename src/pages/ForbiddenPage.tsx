import * as React from 'react';
import { useNavigate } from 'react-router-dom';
import { ShieldAlert, ArrowLeft, Home, LogOut } from 'lucide-react';
import { useAuth } from '@/features/auth/AuthContext';

export default function ForbiddenPage() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  const handleLogout = async () => {
    await logout();
    navigate('/login', { replace: true });
  };

  return (
    <div className="min-h-screen relative flex flex-col justify-center items-center bg-[#F4F5F7] text-[#17211B] p-4 sm:p-6 lg:p-8 font-sans antialiased">
      {/* Ambient background decoration */}
      <div className="fixed inset-0 pointer-events-none z-0 overflow-hidden" aria-hidden="true">
        <div className="absolute -top-32 -right-32 w-96 h-96 bg-[#FEE2E2] rounded-full blur-3xl opacity-50" />
        <div className="absolute -bottom-28 -left-28 w-96 h-96 bg-[#EDF8F0] rounded-full blur-3xl opacity-60" />
      </div>

      <div className="relative z-10 w-full max-w-lg bg-white rounded-2xl border border-[#E5E7EB] shadow-[0_4px_20px_-2px_rgba(23,33,27,0.05),0_2px_6px_-1px_rgba(23,33,27,0.02)] p-6 sm:p-8 text-center">
        {/* Shield Icon Badge */}
        <div className="w-16 h-16 mx-auto rounded-2xl bg-[#FEE2E2] border border-[#FECACA] flex items-center justify-center text-[#DC2626] shadow-xs mb-5">
          <ShieldAlert className="w-8 h-8" aria-hidden="true" />
        </div>

        {/* Status Code & Heading */}
        <span className="inline-block px-3 py-1 rounded-full bg-[#FEE2E2] text-xs font-bold uppercase tracking-wider text-[#991B1B] border border-[#FECACA] mb-3">
          HTTP 403 &bull; Access Forbidden
        </span>

        <h1 className="text-2xl sm:text-3xl font-bold text-[#17211B] tracking-tight mb-2">
          Insufficient Permissions
        </h1>

        <p className="text-sm text-[#69756D] leading-relaxed mb-6">
          You do not have the required role privileges or verified scope permissions to perform this security operation.
          {user && (
            <span className="block mt-2 font-medium text-[#17211B]">
              Current session: <code className="bg-[#F4F5F7] px-2 py-0.5 rounded text-xs">{user.email}</code> ({user.role})
            </span>
          )}
        </p>

        {/* Action Buttons */}
        <div className="flex flex-col sm:flex-row items-center justify-center gap-3 pt-2 border-t border-[#E5E7EB]">
          <button
            type="button"
            onClick={() => navigate(-1)}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border border-[#E5E7EB] text-xs font-semibold text-[#17211B] bg-white hover:bg-[#F4F5F7] transition shadow-xs"
          >
            <ArrowLeft className="w-4 h-4" aria-hidden="true" />
            <span>Go Back</span>
          </button>

          <button
            type="button"
            onClick={() => navigate('/')}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-[#26734D] hover:bg-[#1B5238] text-white text-xs font-semibold shadow-xs transition"
          >
            <Home className="w-4 h-4" aria-hidden="true" />
            <span>Dashboard</span>
          </button>

          <button
            type="button"
            onClick={handleLogout}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border border-[#FECACA] text-xs font-semibold text-[#991B1B] bg-[#FFF5F5] hover:bg-[#FEE2E2] transition shadow-xs"
          >
            <LogOut className="w-4 h-4" aria-hidden="true" />
            <span>Switch Account</span>
          </button>
        </div>
      </div>
    </div>
  );
}

