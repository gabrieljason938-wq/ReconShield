import * as React from 'react';
import {
  User,
  ShieldLock,
  Bell,
  Sliders,
  Lock,
  Laptop,
  Monitor,
  Smartphone,
  Check,
  CheckCircle2,
  AlertCircle,
  Plus,
  Info,
  LogOut,
  X,
} from 'lucide-react';
import { useAuth } from '@/features/auth/AuthContext';
import { useToastContext } from '@/context/ToastContext';
import { cn } from '@/lib/utils';

export default function SettingsPage() {
  const { user } = useAuth();
  const { toast } = useToastContext();

  // Active section scroll / tab state
  const [activeSection, setActiveSection] = React.useState('profile');
  const [hasUnsavedChanges, setHasUnsavedChanges] = React.useState(false);

  // Form states
  const [firstName, setFirstName] = React.useState('Jason');
  const [lastName, setLastName] = React.useState('Rivera');
  const [roleTitle, setRoleTitle] = React.useState('Lead Security Assessor (Accredited ASVS v4)');
  const [certId, setCertId] = React.useState('SEC-7729-JS');
  const [org, setOrg] = React.useState('ReconShield Enterprise Security Practice');
  const [timezone, setTimezone] = React.useState('UTC');
  const [language, setLanguage] = React.useState('en-US');

  // Password state
  const [currentPassword, setCurrentPassword] = React.useState('••••••••••••••••');
  const [newPassword, setNewPassword] = React.useState('ReconShield#2026!Sec');
  const [confirmPassword, setConfirmPassword] = React.useState('ReconShield#2026!Sec');

  // Notifications state
  const [notifications, setNotifications] = React.useState({
    assessmentCompleted: { email: true, app: true },
    assessmentFailed: { email: true, app: true },
    highRiskFinding: { email: true, app: true },
    remediationUpdated: { email: false, app: true },
    weeklyDigest: { email: true, app: false },
  });

  // Assessment defaults state
  const [defaultProfile, setDefaultProfile] = React.useState('basic');
  const [timeoutSeconds, setTimeoutSeconds] = React.useState('15 seconds');
  const [exportFormat, setExportFormat] = React.useState<'pdf' | 'json' | 'csv'>('pdf');

  const handleSave = () => {
    setHasUnsavedChanges(false);
    toast.success('Settings saved successfully. Changes to User Profile have been applied.', 'Settings Updated');
  };

  const handleDiscard = () => {
    setFirstName('Jason');
    setLastName('Rivera');
    setRoleTitle('Lead Security Assessor (Accredited ASVS v4)');
    setHasUnsavedChanges(false);
    toast.info('Unsaved changes discarded');
  };

  const scrollToSection = (id: string) => {
    setActiveSection(id);
    const element = document.getElementById(id);
    if (element) {
      element.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  return (
    <div className="flex flex-col w-full max-w-7xl mx-auto space-y-6">
      {/* ── Top Context Ribbon ────────────────────────────────────── */}
      <div className="flex flex-wrap items-center justify-between gap-3 bg-white border border-[#E5E7EB] rounded-2xl px-4 py-2.5 shadow-xs">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-[#E4F1E7] text-[#3F4942] text-xs font-semibold tracking-wider uppercase">
            <span className="w-1.5 h-1.5 rounded-full bg-[#6F7A71]" />
            Demo Data
          </span>
          <span className="text-[#6F7A71] text-xs">•</span>
          <span className="text-xs text-[#6F7A71] font-medium tracking-wide">
            Assessment: <strong className="font-mono text-[#131E18]">RS-2026-0024</strong>
          </span>
          <span className="text-[#6F7A71] text-xs">•</span>
          <span className="text-xs text-[#6F7A71] font-medium tracking-wide">
            Target: <strong className="font-mono text-[#005A37]">https://demo.example.com</strong>
          </span>
          <span className="text-[#6F7A71] text-xs">•</span>
          <span className="text-xs text-[#6F7A71] font-medium tracking-wide">
            Lead Auditor: <strong className="text-[#131E18]">{user?.name || 'Jason Rivera'}</strong>
          </span>
        </div>

        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-lg bg-[#EDF8F0] border border-[#B3EDC9] text-[#1B5238] text-xs font-semibold">
          <CheckCircle2 size={15} className="text-[#26734D]" aria-hidden="true" />
          <span>Profile synced with organization ledger</span>
        </div>
      </div>

      {/* ── Page Header ───────────────────────────────────────────── */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4 pt-1">
        <div className="flex flex-col gap-1">
          <div className="flex items-center gap-3">
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[#131E18]">Settings</h1>
            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full bg-[#EDF8F0] text-[#1B5238] text-xs font-semibold border border-[#B3EDC9]">
              Account &amp; Security
            </span>
          </div>
          <p className="text-sm text-[#6F7A71] max-w-3xl">
            Manage your personal account profile, security credentials, notification channels, scanning defaults, and authorized perimeter boundaries.
          </p>
        </div>

        {/* Unsaved Changes Banner / Controls */}
        <div className="flex flex-wrap items-center gap-3 bg-white p-2 rounded-2xl border border-[#E5E7EB] shadow-xs">
          {hasUnsavedChanges ? (
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-[#FFFBEB] text-[#D97706] text-xs font-medium">
              <span className="w-2 h-2 rounded-full bg-[#D97706] animate-pulse" />
              <span>You have unsaved changes</span>
            </div>
          ) : (
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-[#EDF8F0] text-[#1B5238] text-xs font-medium">
              <span className="w-2 h-2 rounded-full bg-[#26734D]" />
              <span>All changes saved</span>
            </div>
          )}

          <div className="flex items-center gap-2">
            {hasUnsavedChanges && (
              <button
                type="button"
                onClick={handleDiscard}
                className="px-3.5 py-2 rounded-xl border border-[#E5E7EB] text-[#6F7A71] hover:text-[#131E18] hover:bg-[#F4F5F7] text-xs font-semibold transition-colors min-h-[44px]"
              >
                Discard
              </button>
            )}
            <button
              type="button"
              onClick={handleSave}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#26734D] hover:bg-[#1B5238] text-white text-xs font-semibold shadow-xs transition-all min-h-[44px]"
            >
              <Check size={16} aria-hidden="true" />
              <span>Save Changes</span>
            </button>
          </div>
        </div>
      </div>

      {/* ── Main Layout: Sidebar Sub-Nav + Content Sections ───────── */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Sub-Navigation */}
        <div className="lg:col-span-3 flex flex-col gap-4 sticky top-20">
          <nav aria-label="Settings sub-sections" className="bg-white rounded-2xl border border-[#E5E7EB] p-2 shadow-xs flex flex-col gap-1">
            {[
              { id: 'profile', label: 'User Profile', icon: User },
              { id: 'password', label: 'Password Management', icon: ShieldLock },
              { id: 'notifications', label: 'Notification Preferences', icon: Bell },
              { id: 'defaults', label: 'Assessment Defaults', icon: Sliders },
              { id: 'scope', label: 'Authorized Scope', icon: Lock },
              { id: 'sessions', label: 'Session Management', icon: Laptop },
            ].map((item) => {
              const Icon = item.icon;
              const isSelected = activeSection === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => scrollToSection(item.id)}
                  className={cn(
                    'w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl font-semibold text-xs transition-colors min-h-[44px] text-left',
                    isSelected
                      ? 'bg-[#EDF8F0] text-[#1B5238] border-l-4 border-[#1B5238]'
                      : 'text-[#3F4942] hover:bg-[#F4F5F7] hover:text-[#131E18]',
                  )}
                >
                  <Icon size={18} className={isSelected ? 'text-[#1B5238]' : 'text-[#6F7A71]'} aria-hidden="true" />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>

          {/* Assessor Status Summary Card */}
          <div className="bg-white rounded-2xl border border-[#E5E7EB] p-4 shadow-xs flex flex-col gap-2.5">
            <div className="flex items-center justify-between">
              <span className="text-[11px] uppercase font-bold tracking-wider text-[#6F7A71]">
                Assessor Status
              </span>
              <span className="px-2 py-0.5 rounded-full bg-[#EDF8F0] text-[#1B5238] text-[11px] font-semibold">
                Level 3 Lead
              </span>
            </div>
            <div className="flex items-center gap-2.5 mt-1">
              <div className="w-8 h-8 rounded-full bg-[#1B5238] text-white flex items-center justify-center font-bold text-xs shrink-0">
                {user?.avatarInitials || 'JS'}
              </div>
              <div className="flex flex-col min-w-0">
                <span className="text-xs font-semibold text-[#131E18] truncate">{user?.name || 'Jason Rivera'}</span>
                <span className="text-[11px] font-mono text-[#6F7A71] truncate">SEC-7729-JS</span>
              </div>
            </div>
            <div className="pt-2 border-t border-[#E5E7EB] flex items-center justify-between text-xs text-[#6F7A71]">
              <span>MFA Enforcement</span>
              <span className="font-semibold text-[#005A37] flex items-center gap-1">
                <span className="w-1.5 h-1.5 rounded-full bg-[#005A37]" />
                Active Token
              </span>
            </div>
          </div>
        </div>

        {/* Right Content Column */}
        <div className="lg:col-span-9 flex flex-col gap-6">
          {/* 1. User Profile */}
          <section id="profile" aria-labelledby="heading-profile" className="bg-white rounded-2xl border border-[#E5E7EB] p-6 shadow-xs flex flex-col gap-6">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between pb-4 border-b border-[#E5E7EB] gap-2">
              <div>
                <h2 id="heading-profile" className="text-lg font-bold text-[#131E18]">User Profile</h2>
                <p className="text-xs text-[#6F7A71] mt-0.5">Manage your identity, professional assessor credentials, and public display preferences.</p>
              </div>
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-[#EDF8F0] text-[#1B5238] text-xs font-semibold">
                <Check size={14} className="text-[#26734D]" aria-hidden="true" />
                Accredited Assessor
              </span>
            </div>

            <div className="flex flex-col sm:flex-row items-center gap-5 p-4 rounded-xl bg-[#F8FAF8]">
              <div className="w-20 h-20 rounded-full bg-[#1B5238] text-white flex items-center justify-center text-2xl font-bold ring-4 ring-[#DDF4E5] shadow-inner shrink-0">
                {user?.avatarInitials || 'JS'}
              </div>
              <div className="flex flex-col gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => toast.info('Avatar upload dialog opened')}
                    className="px-3.5 py-1.5 rounded-xl bg-white border border-[#E5E7EB] text-xs font-semibold text-[#131E18] hover:bg-[#F4F5F7] transition-colors shadow-xs min-h-[44px]"
                  >
                    Change Avatar
                  </button>
                  <button
                    type="button"
                    onClick={() => toast.info('Avatar reset to default initials')}
                    className="px-3 py-1.5 rounded-xl text-xs font-medium text-[#BA1A1A] hover:bg-[#FFDAD6] transition-colors min-h-[44px]"
                  >
                    Remove
                  </button>
                </div>
                <p className="text-xs text-[#6F7A71]">JPG, GIF or PNG. Max 2MB. Recommended 400x400px.</p>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="flex flex-col gap-1.5">
                <label htmlFor="field-first-name" className="text-xs font-semibold text-[#131E18]">First Name</label>
                <input
                  id="field-first-name"
                  type="text"
                  value={firstName}
                  onChange={(e) => { setFirstName(e.target.value); setHasUnsavedChanges(true); }}
                  className="h-11 px-3 bg-[#F0FDF2] rounded-xl border border-[#E5E7EB] text-xs text-[#131E18] focus:outline-none focus:ring-2 focus:ring-[#26734D]"
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="field-last-name" className="text-xs font-semibold text-[#131E18]">Last Name</label>
                <input
                  id="field-last-name"
                  type="text"
                  value={lastName}
                  onChange={(e) => { setLastName(e.target.value); setHasUnsavedChanges(true); }}
                  className="h-11 px-3 bg-[#F0FDF2] rounded-xl border border-[#E5E7EB] text-xs text-[#131E18] focus:outline-none focus:ring-2 focus:ring-[#26734D]"
                />
              </div>

              <div className="flex flex-col gap-1.5 md:col-span-2">
                <label htmlFor="field-email" className="text-xs font-semibold text-[#131E18] flex items-center justify-between">
                  <span>Email Address</span>
                  <span className="inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded-md bg-[#EDF8F0] text-[#1B5238] font-semibold">
                    <Check size={12} aria-hidden="true" /> Verified
                  </span>
                </label>
                <input
                  id="field-email"
                  type="email"
                  readOnly
                  value={user?.email || 'jaso.assessor@security-audit.internal'}
                  className="h-11 px-3 bg-[#F4F5F7] rounded-xl border border-[#E5E7EB] text-xs text-[#6F7A71] cursor-not-allowed font-mono"
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="field-role" className="text-xs font-semibold text-[#131E18]">Role / Title</label>
                <input
                  id="field-role"
                  type="text"
                  value={roleTitle}
                  onChange={(e) => { setRoleTitle(e.target.value); setHasUnsavedChanges(true); }}
                  className="h-11 px-3 bg-[#F0FDF2] rounded-xl border border-[#E5E7EB] text-xs text-[#131E18] focus:outline-none focus:ring-2 focus:ring-[#26734D]"
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="field-cert" className="text-xs font-semibold text-[#131E18]">Professional Certification ID</label>
                <input
                  id="field-cert"
                  type="text"
                  value={certId}
                  onChange={(e) => { setCertId(e.target.value); setHasUnsavedChanges(true); }}
                  className="h-11 px-3 bg-[#F0FDF2] rounded-xl border border-[#E5E7EB] font-mono text-xs text-[#131E18] focus:outline-none focus:ring-2 focus:ring-[#26734D]"
                />
              </div>

              <div className="flex flex-col gap-1.5 md:col-span-2">
                <label htmlFor="field-org" className="text-xs font-semibold text-[#131E18]">Organization</label>
                <input
                  id="field-org"
                  type="text"
                  value={org}
                  onChange={(e) => { setOrg(e.target.value); setHasUnsavedChanges(true); }}
                  className="h-11 px-3 bg-[#F0FDF2] rounded-xl border border-[#E5E7EB] text-xs text-[#131E18] focus:outline-none focus:ring-2 focus:ring-[#26734D]"
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="field-timezone" className="text-xs font-semibold text-[#131E18]">Timezone</label>
                <select
                  id="field-timezone"
                  value={timezone}
                  onChange={(e) => { setTimezone(e.target.value); setHasUnsavedChanges(true); }}
                  className="h-11 px-3 bg-[#F0FDF2] rounded-xl border border-[#E5E7EB] text-xs text-[#131E18] focus:outline-none focus:ring-2 focus:ring-[#26734D]"
                >
                  <option value="UTC">UTC (Coordinated Universal Time) — Recommended for immutable audit trails</option>
                  <option value="America/New_York">America/New_York (UTC-5)</option>
                  <option value="America/Los_Angeles">America/Los_Angeles (UTC-8)</option>
                  <option value="Europe/London">Europe/London (UTC+0)</option>
                </select>
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="field-language" className="text-xs font-semibold text-[#131E18]">Language</label>
                <select
                  id="field-language"
                  value={language}
                  onChange={(e) => { setLanguage(e.target.value); setHasUnsavedChanges(true); }}
                  className="h-11 px-3 bg-[#F0FDF2] rounded-xl border border-[#E5E7EB] text-xs text-[#131E18] focus:outline-none focus:ring-2 focus:ring-[#26734D]"
                >
                  <option value="en-US">English (United States)</option>
                  <option value="en-GB">English (United Kingdom)</option>
                  <option value="de-DE">Deutsch (Standard)</option>
                  <option value="fr-FR">Français</option>
                </select>
              </div>
            </div>
          </section>

          {/* 2. Password Management */}
          <section id="password" aria-labelledby="heading-password" className="bg-white rounded-2xl border border-[#E5E7EB] p-6 shadow-xs flex flex-col gap-5">
            <div className="flex items-center justify-between pb-3 border-b border-[#E5E7EB]">
              <div className="flex items-center gap-2">
                <ShieldLock size={20} className="text-[#26734D]" aria-hidden="true" />
                <h2 id="heading-password" className="text-lg font-bold text-[#131E18]">Password Management</h2>
              </div>
              <span className="font-mono text-xs text-[#6F7A71]">LAST CHANGED: 42 DAYS AGO</span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="flex flex-col gap-1.5">
                <label htmlFor="field-cur-pass" className="text-xs font-semibold text-[#131E18]">Current Password</label>
                <input
                  id="field-cur-pass"
                  type="password"
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  className="h-11 px-3 bg-[#F0FDF2] rounded-xl border border-[#E5E7EB] text-xs text-[#131E18] focus:outline-none focus:ring-2 focus:ring-[#26734D]"
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="field-new-pass" className="text-xs font-semibold text-[#131E18]">New Password</label>
                <input
                  id="field-new-pass"
                  type="password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="h-11 px-3 bg-[#F0FDF2] rounded-xl border border-[#E5E7EB] text-xs text-[#131E18] focus:outline-none focus:ring-2 focus:ring-[#26734D]"
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="field-conf-pass" className="text-xs font-semibold text-[#131E18]">Confirm New Password</label>
                <input
                  id="field-conf-pass"
                  type="password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className="h-11 px-3 bg-[#F0FDF2] rounded-xl border border-[#E5E7EB] text-xs text-[#131E18] focus:outline-none focus:ring-2 focus:ring-[#26734D]"
                />
              </div>
            </div>

            <div className="p-3.5 rounded-xl bg-[#EDF8F0] flex flex-col gap-2">
              <div className="flex items-center justify-between text-xs font-semibold">
                <span className="text-[#131E18]">Password Strength Meter</span>
                <span className="text-[#1B5238] font-bold">Strong (4/4)</span>
              </div>
              <div className="grid grid-cols-4 gap-2">
                <div className="h-2 rounded-full bg-[#26734D]" />
                <div className="h-2 rounded-full bg-[#26734D]" />
                <div className="h-2 rounded-full bg-[#26734D]" />
                <div className="h-2 rounded-full bg-[#26734D]" />
              </div>
              <p className="text-xs text-[#1B5238]">Strong: Contains 14+ chars, symbols, numbers, mixed case.</p>
            </div>

            <div className="flex justify-end">
              <button
                type="button"
                onClick={() => toast.success('Password updated successfully')}
                className="px-4 py-2 rounded-xl bg-[#26734D] hover:bg-[#1B5238] text-white text-xs font-semibold transition-colors min-h-[44px]"
              >
                Update Password
              </button>
            </div>
          </section>

          {/* 3. Notification Preferences */}
          <section id="notifications" aria-labelledby="heading-notifications" className="bg-white rounded-2xl border border-[#E5E7EB] p-6 shadow-xs flex flex-col gap-5">
            <div className="flex items-center justify-between pb-3 border-b border-[#E5E7EB]">
              <div className="flex items-center gap-2">
                <Bell size={20} className="text-[#26734D]" aria-hidden="true" />
                <h2 id="heading-notifications" className="text-lg font-bold text-[#131E18]">Notification Preferences</h2>
              </div>
              <span className="text-xs text-[#6F7A71]">Dispatch Channels</span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse min-w-[500px]" aria-label="Notification channels configuration">
                <thead className="bg-[#F8FAF8] text-[#6F7A71] text-xs uppercase font-semibold">
                  <tr>
                    <th scope="col" className="py-3 px-4">Alert Scenario</th>
                    <th scope="col" className="py-3 px-4 w-32 text-center">Email Alert</th>
                    <th scope="col" className="py-3 px-4 w-32 text-center">In-App Banner</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E5E7EB] text-xs">
                  {[
                    {
                      key: 'assessmentCompleted' as const,
                      title: 'Assessment Completed',
                      desc: 'Dispatch summary immediately after scan termination.',
                    },
                    {
                      key: 'assessmentFailed' as const,
                      title: 'Assessment Failed / Probe Error',
                      desc: 'Critical errors or perimeter network drops during scans.',
                    },
                    {
                      key: 'highRiskFinding' as const,
                      title: 'High-Risk Finding Detected (Critical / High)',
                      desc: 'Real-time notification on high severity CVE discovery.',
                    },
                    {
                      key: 'remediationUpdated' as const,
                      title: 'Remediation Status Updated',
                      desc: 'When team members resolve or accept finding risk.',
                    },
                    {
                      key: 'weeklyDigest' as const,
                      title: 'Weekly Security Posture Digest',
                      desc: 'Rollup report every Monday at 08:00 UTC.',
                    },
                  ].map((row) => (
                    <tr key={row.key}>
                      <td className="py-3.5 px-4">
                        <div className="font-semibold text-[#131E18]">{row.title}</div>
                        <div className="text-[#6F7A71] text-[11px]">{row.desc}</div>
                      </td>
                      <td className="py-3.5 px-4 text-center">
                        <div className="min-w-[44px] min-h-[44px] flex items-center justify-center mx-auto">
                          <input
                            type="checkbox"
                            checked={notifications[row.key].email}
                            onChange={(e) => {
                              setNotifications((prev) => ({
                                ...prev,
                                [row.key]: { ...prev[row.key], email: e.target.checked },
                              }));
                              setHasUnsavedChanges(true);
                            }}
                            aria-label={`Email alert for ${row.title}`}
                            className="w-4 h-4 rounded text-[#26734D] focus:ring-[#26734D] cursor-pointer"
                          />
                        </div>
                      </td>
                      <td className="py-3.5 px-4 text-center">
                        <div className="min-w-[44px] min-h-[44px] flex items-center justify-center mx-auto">
                          <input
                            type="checkbox"
                            checked={notifications[row.key].app}
                            onChange={(e) => {
                              setNotifications((prev) => ({
                                ...prev,
                                [row.key]: { ...prev[row.key], app: e.target.checked },
                              }));
                              setHasUnsavedChanges(true);
                            }}
                            aria-label={`In-app banner for ${row.title}`}
                            className="w-4 h-4 rounded text-[#26734D] focus:ring-[#26734D] cursor-pointer"
                          />
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {/* 4. Assessment Defaults */}
          <section id="defaults" aria-labelledby="heading-defaults" className="bg-white rounded-2xl border border-[#E5E7EB] p-6 shadow-xs flex flex-col gap-5">
            <div className="flex items-center justify-between pb-3 border-b border-[#E5E7EB]">
              <div className="flex items-center gap-2">
                <Sliders size={20} className="text-[#26734D]" aria-hidden="true" />
                <h2 id="heading-defaults" className="text-lg font-bold text-[#131E18]">Assessment Defaults</h2>
              </div>
              <span className="text-xs text-[#6F7A71]">Scanning Profiles</span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="flex flex-col gap-1.5">
                <label htmlFor="field-default-profile" className="text-xs font-semibold text-[#131E18]">Default Scan Profile</label>
                <select
                  id="field-default-profile"
                  value={defaultProfile}
                  onChange={(e) => { setDefaultProfile(e.target.value); setHasUnsavedChanges(true); }}
                  className="h-11 px-3 bg-[#F0FDF2] rounded-xl border border-[#E5E7EB] text-xs text-[#131E18] focus:outline-none focus:ring-2 focus:ring-[#26734D]"
                >
                  <option value="basic">Basic Website Check</option>
                  <option value="extended">Extended Authorized Lab</option>
                </select>
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="field-timeout" className="text-xs font-semibold text-[#131E18]">Default Socket Handshake Timeout</label>
                <input
                  id="field-timeout"
                  type="text"
                  value={timeoutSeconds}
                  onChange={(e) => { setTimeoutSeconds(e.target.value); setHasUnsavedChanges(true); }}
                  className="h-11 px-3 bg-[#F0FDF2] rounded-xl border border-[#E5E7EB] text-xs text-[#131E18] focus:outline-none focus:ring-2 focus:ring-[#26734D]"
                />
              </div>
            </div>

            <div className="flex flex-col gap-2">
              <span className="text-xs font-semibold text-[#131E18]">Report Export Format</span>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                {[
                  { id: 'pdf', title: 'Executive PDF (A4)', desc: 'Formatted brief' },
                  { id: 'json', title: 'Raw JSON Telemetry', desc: 'API matrix format' },
                  { id: 'csv', title: 'Audit CSV', desc: 'Spreadsheet export' },
                ].map((format) => (
                  <label
                    key={format.id}
                    className={cn(
                      'flex items-center gap-2.5 p-3 rounded-xl border cursor-pointer transition-colors',
                      exportFormat === format.id
                        ? 'border-[#1B5238] bg-[#EDF8F0]'
                        : 'border-[#E5E7EB] hover:bg-[#F4F5F7]',
                    )}
                  >
                    <input
                      type="radio"
                      name="exportFormat"
                      value={format.id}
                      checked={exportFormat === format.id}
                      onChange={() => { setExportFormat(format.id as any); setHasUnsavedChanges(true); }}
                      className="text-[#26734D] focus:ring-[#26734D]"
                    />
                    <div className="flex flex-col">
                      <span className="text-xs font-semibold text-[#131E18]">{format.title}</span>
                      <span className="text-[11px] text-[#6F7A71]">{format.desc}</span>
                    </div>
                  </label>
                ))}
              </div>
            </div>

            <div className="flex items-center justify-between p-4 rounded-xl bg-[#F8FAF8]">
              <div className="flex flex-col gap-0.5">
                <span className="text-xs font-semibold text-[#131E18]">Non-Destructive Probe Safety Gate</span>
                <span className="text-[11px] text-[#6F7A71]">Strictly suppresses disruptive exploit scripts and payload execution against production hosts.</span>
              </div>
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#EDF8F0] text-[#1B5238] text-xs font-semibold shrink-0">
                <Lock size={14} className="text-[#26734D]" aria-hidden="true" /> Always Enabled
              </span>
            </div>
          </section>

          {/* 5. Authorized Scope Management */}
          <section id="scope" aria-labelledby="heading-scope" className="bg-white rounded-2xl border border-[#E5E7EB] p-6 shadow-xs flex flex-col gap-5">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between pb-3 border-b border-[#E5E7EB] gap-2">
              <div className="flex items-center gap-2">
                <Lock size={20} className="text-[#26734D]" aria-hidden="true" />
                <h2 id="heading-scope" className="text-lg font-bold text-[#131E18]">Authorized Scope Management</h2>
              </div>
              <button
                type="button"
                onClick={() => toast.info('Add scope domain modal opened')}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#26734D] text-white hover:bg-[#1B5238] text-xs font-semibold transition-colors shadow-xs min-h-[44px]"
              >
                <Plus size={16} aria-hidden="true" />
                <span>Add Domain</span>
              </button>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse min-w-[550px]" aria-label="Authorized scopes table">
                <thead className="bg-[#F8FAF8] text-[#6F7A71] text-xs uppercase font-semibold">
                  <tr>
                    <th scope="col" className="py-3 px-4">Domain</th>
                    <th scope="col" className="py-3 px-4">Owner</th>
                    <th scope="col" className="py-3 px-4">Verification Status</th>
                    <th scope="col" className="py-3 px-4">Added Date</th>
                    <th scope="col" className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E5E7EB] text-xs">
                  {[
                    { domain: 'demo.example.com', owner: 'Jason Rivera', tag: 'DNS TXT Token', date: 'May 01, 2026' },
                    { domain: 'staging.demo.example.com', owner: 'Jason Rivera', tag: 'HTTP Meta Tag', date: 'May 04, 2026' },
                    { domain: 'api.demo.example.com', owner: 'DevSecOps Team', tag: 'Verified Ledger', date: 'May 10, 2026' },
                  ].map((row) => (
                    <tr key={row.domain}>
                      <td className="py-3.5 px-4 font-mono font-medium text-[#131E18]">{row.domain}</td>
                      <td className="py-3.5 px-4 text-[#131E18]">{row.owner}</td>
                      <td className="py-3.5 px-4">
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#DDF4E5] text-[#1B5238] text-xs font-semibold">
                          <Check size={12} aria-hidden="true" /> {row.tag}
                        </span>
                      </td>
                      <td className="py-3.5 px-4 text-[#6F7A71]">{row.date}</td>
                      <td className="py-3.5 px-4 text-right">
                        <button
                          type="button"
                          onClick={() => toast.info(`Managing scope for ${row.domain}`)}
                          className="text-[#005A37] hover:text-[#1B5238] font-semibold text-xs min-h-[36px] px-2"
                        >
                          Manage
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="flex flex-col sm:flex-row items-center justify-between p-3.5 rounded-xl bg-[#F8FAF8] border border-[#E5E7EB] gap-2">
              <div className="flex items-center gap-2 text-[#6F7A71] text-xs">
                <Info size={16} aria-hidden="true" />
                <span>Restricted Perimeter Decommissioning Policy</span>
              </div>
              <button
                type="button"
                disabled
                title="Admin permission required — contact workspace organization admin"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border border-[#E5E7EB] text-[#6F7A71] cursor-not-allowed text-xs font-semibold opacity-75 min-h-[36px]"
              >
                <Lock size={14} aria-hidden="true" />
                <span>Decommission Scope Perimeter</span>
              </button>
            </div>
          </section>

          {/* 6. Session Management */}
          <section id="sessions" aria-labelledby="heading-sessions" className="bg-white rounded-2xl border border-[#E5E7EB] p-6 shadow-xs flex flex-col gap-5">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between pb-3 border-b border-[#E5E7EB] gap-2">
              <div className="flex items-center gap-2">
                <Laptop size={20} className="text-[#26734D]" aria-hidden="true" />
                <h2 id="heading-sessions" className="text-lg font-bold text-[#131E18]">Session Management</h2>
              </div>
              <button
                type="button"
                onClick={() => toast.success('Signed out of 2 other active sessions')}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl border border-[#BA1A1A] text-[#BA1A1A] hover:bg-[#FFDAD6]/30 text-xs font-semibold transition-colors min-h-[44px]"
              >
                <LogOut size={16} aria-hidden="true" />
                <span>Sign out all other sessions</span>
              </button>
            </div>

            <div className="divide-y divide-[#E5E7EB] flex flex-col text-xs">
              {/* Session 1 */}
              <div className="py-3.5 flex items-center justify-between gap-3">
                <div className="flex items-center gap-3.5">
                  <div className="w-10 h-10 rounded-xl bg-[#EDF8F0] text-[#26734D] flex items-center justify-center shrink-0">
                    <Laptop size={20} aria-hidden="true" />
                  </div>
                  <div className="flex flex-col min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-sm text-[#131E18] truncate">Chrome on macOS</span>
                      <span className="px-2 py-0.5 rounded-full bg-[#EDF8F0] text-[#1B5238] text-[10px] font-semibold">Current Device</span>
                    </div>
                    <span className="text-[#6F7A71] text-xs truncate">San Francisco, CA • IP: 45.33.32.156 • Active now</span>
                  </div>
                </div>
                <span className="w-2.5 h-2.5 rounded-full bg-[#26734D] shrink-0" title="Active now" />
              </div>

              {/* Session 2 */}
              <div className="py-3.5 flex items-center justify-between gap-3">
                <div className="flex items-center gap-3.5">
                  <div className="w-10 h-10 rounded-xl bg-[#F4F5F7] text-[#6F7A71] flex items-center justify-center shrink-0">
                    <Monitor size={20} aria-hidden="true" />
                  </div>
                  <div className="flex flex-col min-w-0">
                    <span className="font-semibold text-sm text-[#131E18] truncate">Firefox on Linux</span>
                    <span className="text-[#6F7A71] text-xs truncate">Frankfurt, DE • Last active 4h ago</span>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => toast.info('Firefox session terminated')}
                  className="px-3 py-1.5 rounded-xl border border-[#E5E7EB] text-[#6F7A71] hover:text-[#BA1A1A] hover:border-[#BA1A1A] text-xs font-medium transition-colors shrink-0 min-h-[36px]"
                >
                  Sign Out
                </button>
              </div>

              {/* Session 3 */}
              <div className="py-3.5 flex items-center justify-between gap-3">
                <div className="flex items-center gap-3.5">
                  <div className="w-10 h-10 rounded-xl bg-[#F4F5F7] text-[#6F7A71] flex items-center justify-center shrink-0">
                    <Smartphone size={20} aria-hidden="true" />
                  </div>
                  <div className="flex flex-col min-w-0">
                    <span className="font-semibold text-sm text-[#131E18] truncate">Safari on iOS</span>
                    <span className="text-[#6F7A71] text-xs truncate">New York, NY • Last active 2d ago</span>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => toast.info('Safari session terminated')}
                  className="px-3 py-1.5 rounded-xl border border-[#E5E7EB] text-[#6F7A71] hover:text-[#BA1A1A] hover:border-[#BA1A1A] text-xs font-medium transition-colors shrink-0 min-h-[36px]"
                >
                  Sign Out
                </button>
              </div>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
