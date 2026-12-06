import { type ClassValue, clsx } from 'clsx';
import { twMerge } from 'tailwind-merge';
import type { Severity, Status } from '../types';
import { getSeverityConfig, getStatusConfig } from './enumMappings';

/** Merge Tailwind classes safely */
export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/** Format ISO datetime to readable string */
export function formatDate(iso: string, opts?: Intl.DateTimeFormatOptions | string): string {
  const d = new Date(iso);
  if (isNaN(d.getTime())) return iso;
  if (typeof opts === 'string') {
    if (opts === 'MMM D') {
      return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
    }
    return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
  }
  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    ...opts,
  }).format(d);
}

/** Format duration in seconds to human-readable */
export function formatDuration(seconds: number): string {
  if (seconds < 60) return `${seconds}s`;
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  if (m < 60) return s > 0 ? `${m}m ${s}s` : `${m}m`;
  const h = Math.floor(m / 60);
  const rem = m % 60;
  return rem > 0 ? `${h}h ${rem}m` : `${h}h`;
}

/** Severity → Tailwind badge classes (bg + text) backed by enumMappings */
export function severityBadgeClasses(severity: Severity | string): string {
  return getSeverityConfig(severity).badgeClass;
}

/** Status → Tailwind badge classes backed by enumMappings */
export function statusBadgeClasses(status: Status | string): string {
  return getStatusConfig(status).badgeClass;
}

/** Risk score → color class */
export function riskScoreColor(score: number): string {
  if (score >= 75) return 'text-[#991b1b]';
  if (score >= 50) return 'text-[#92400e]';
  if (score >= 25) return 'text-[#1d4ed8]';
  return 'text-[#386d51]';
}
