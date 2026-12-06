import * as React from 'react';
import { useSearchParams, Link } from 'react-router-dom';
import {
  Bell,
  CheckCheck,
  ShieldAlert,
  CheckCircle2,
  AlertTriangle,
  Clock,
  FileText,
  Info,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  Check,
  FilterX,
  RefreshCw,
} from 'lucide-react';
import {
  useNotifications,
  useMarkNotificationRead,
  useMarkAllNotificationsRead,
} from '@/api/hooks/useNotifications';
import { Skeleton } from '@/components/ui/Skeleton';
import { ErrorState } from '@/components/ui/ErrorState';
import { EmptyState } from '@/components/ui/EmptyState';
import { useToastContext } from '@/context/ToastContext';
import { formatDate } from '@/lib/utils';
import type { Notification, NotificationType } from '@/api/schemas';

const PAGE_SIZE = 15;

function getNotificationVisual(type: NotificationType) {
  switch (type) {
    case 'assessment_complete':
      return {
        Icon: CheckCircle2,
        iconColor: 'text-[#26734D] bg-[#DDF4E5]',
      };
    case 'assessment_failed':
      return {
        Icon: AlertTriangle,
        iconColor: 'text-[#CF1919] bg-[#FEE2E2]',
      };
    case 'finding_added':
      return {
        Icon: ShieldAlert,
        iconColor: 'text-[#CF1919] bg-[#FEE2E2]',
      };
    case 'finding_updated':
      return {
        Icon: Info,
        iconColor: 'text-[#205EE6] bg-[#DBEAFE]',
      };
    case 'report_ready':
      return {
        Icon: FileText,
        iconColor: 'text-[#26734D] bg-[#DDF4E5]',
      };
    case 'system':
    default:
      return {
        Icon: Clock,
        iconColor: 'text-[#69756D] bg-[#F4F5F7]',
      };
  }
}

function getResourceLink(notification: Notification): string | null {
  if (!notification.resourceId) return null;
  switch (notification.resourceType) {
    case 'assessment':
      return `/assessments/${notification.resourceId}`;
    case 'finding':
      return `/vulnerabilities/${notification.resourceId}`;
    case 'report':
      return `/reports/${notification.resourceId}`;
    default:
      return null;
  }
}

export default function NotificationsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { toast } = useToastContext();

  const page = Math.max(1, parseInt(searchParams.get('page') ?? '1', 10));

  const {
    data: envelope,
    isLoading,
    isError,
    refetch,
  } = useNotifications(page, PAGE_SIZE);

  const markReadMutation = useMarkNotificationRead();
  const markAllMutation = useMarkAllNotificationsRead();

  const notifications = envelope?.data ?? [];
  const total = envelope?.total ?? notifications.length;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const hasUnread = notifications.some((n) => !n.isRead);

  const handlePageChange = (newPage: number) => {
    const updated = new URLSearchParams(searchParams);
    if (newPage <= 1) {
      updated.delete('page');
    } else {
      updated.set('page', String(newPage));
    }
    setSearchParams(updated, { replace: true });
  };

  const handleMarkAllRead = async () => {
    try {
      await markAllMutation.mutateAsync();
      toast.success('All notifications marked as read.');
    } catch {
      toast.error('Failed to mark all notifications as read.');
    }
  };

  const handleMarkSingleRead = async (id: string, e?: React.MouseEvent) => {
    if (e) {
      e.preventDefault();
      e.stopPropagation();
    }
    try {
      await markReadMutation.mutateAsync(id);
      toast.info('Notification marked as read.');
    } catch {
      toast.error('Failed to update notification status.');
    }
  };

  return (
    <div className="flex flex-col gap-6 w-full max-w-5xl mx-auto">
      {/* Header & Mark All Read Action */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex flex-col gap-1">
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-[#17211B]">Notifications</h1>
            {total > 0 && (
              <span className="px-2.5 py-0.5 rounded-full bg-[#E4F1E7] text-xs font-semibold text-[#005A37]">
                {total} total
              </span>
            )}
          </div>
          <p className="text-sm text-[#69756D]">
            Security alerts, probe dispatch updates, and assessment activity.
          </p>
        </div>

        <button
          type="button"
          onClick={handleMarkAllRead}
          disabled={!hasUnread || markAllMutation.isPending}
          className="h-9 px-3.5 rounded-lg bg-white border border-[#E5E7EB] hover:bg-[#F8FAF8] disabled:opacity-50 disabled:cursor-not-allowed text-[#17211B] text-xs font-semibold flex items-center gap-1.5 transition-colors w-fit shadow-xs"
        >
          <CheckCheck size={14} className={hasUnread ? 'text-[#005A37]' : 'text-[#69756D]'} />
          <span>{markAllMutation.isPending ? 'Marking...' : 'Mark All Read'}</span>
        </button>
      </div>

      {/* Main Content Area */}
      {isLoading ? (
        <div className="bg-white rounded-2xl border border-[#E5E7EB] shadow-xs divide-y divide-[#E5E7EB] overflow-hidden">
          {Array.from({ length: 5 }).map((_, i) => (
            <div key={i} className="p-4 flex items-start gap-3.5">
              <Skeleton className="w-8 h-8 rounded-lg shrink-0" />
              <div className="flex-1 flex flex-col gap-2">
                <div className="flex items-center justify-between">
                  <Skeleton className="h-4 w-48" />
                  <Skeleton className="h-3 w-20" />
                </div>
                <Skeleton className="h-3 w-full max-w-md" />
              </div>
            </div>
          ))}
        </div>
      ) : isError ? (
        <ErrorState
          title="Could not load notifications"
          message="An error occurred while fetching your alerts and audit activity."
          onRetry={() => refetch()}
        />
      ) : notifications.length === 0 ? (
        <div className="bg-white rounded-2xl border border-[#E5E7EB] p-12 text-center flex flex-col items-center justify-center gap-3 shadow-xs">
          <div className="w-12 h-12 rounded-2xl bg-[#EAF7ED] text-[#005A37] flex items-center justify-center mb-1">
            <Bell size={24} />
          </div>
          <h3 className="text-base font-bold text-[#17211B]">No notifications right now</h3>
          <p className="text-xs text-[#69756D] max-w-sm">
            You are all caught up! When security assessments complete, findings are uncovered, or system alerts occur, they will appear here.
          </p>
        </div>
      ) : (
        <div className="flex flex-col gap-4">
          <div className="bg-white rounded-2xl border border-[#E5E7EB] shadow-xs divide-y divide-[#E5E7EB] overflow-hidden">
            {notifications.map((n) => {
              const { Icon, iconColor } = getNotificationVisual(n.type);
              const resourceLink = getResourceLink(n);

              return (
                <div
                  key={n.id}
                  onClick={() => !n.isRead && handleMarkSingleRead(n.id)}
                  className={`p-4 flex items-start gap-3.5 hover:bg-[#F8FAF8] transition-colors cursor-pointer ${
                    !n.isRead ? 'bg-[#EDF8F0]/40' : ''
                  }`}
                >
                  <div className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 ${iconColor}`}>
                    <Icon size={16} />
                  </div>

                  <div className="flex-1 flex flex-col gap-0.5 min-w-0">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className={`text-xs ${!n.isRead ? 'font-bold text-[#17211B]' : 'font-semibold text-[#3F4942]'}`}>
                          {n.title}
                        </span>
                        {!n.isRead && (
                          <span className="px-1.5 py-0.2 rounded bg-[#005A37] text-white text-[10px] font-bold">
                            New
                          </span>
                        )}
                      </div>
                      <span className="text-[11px] text-[#69756D] font-mono shrink-0">
                        {formatDate(n.createdAt, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })}
                      </span>
                    </div>

                    <p className="text-xs text-[#69756D] leading-relaxed mt-0.5 break-words">
                      {n.message}
                    </p>

                    {resourceLink && (
                      <div className="mt-1.5 flex items-center gap-2">
                        <Link
                          to={resourceLink}
                          onClick={(e) => e.stopPropagation()}
                          className="inline-flex items-center gap-1 text-xs font-semibold text-[#005A37] hover:underline"
                        >
                          <span>View Details</span>
                          <ExternalLink size={12} />
                        </Link>
                      </div>
                    )}
                  </div>

                  {!n.isRead && (
                    <button
                      type="button"
                      onClick={(e) => handleMarkSingleRead(n.id, e)}
                      title="Mark as read"
                      aria-label="Mark notification as read"
                      className="p-1.5 rounded-lg text-[#69756D] hover:text-[#005A37] hover:bg-[#EAF7ED] transition-colors shrink-0 mt-0.5"
                    >
                      <Check size={14} />
                    </button>
                  )}
                </div>
              );
            })}
          </div>

          {/* Pagination Controls */}
          {totalPages > 1 && (
            <div className="bg-white rounded-2xl border border-[#E5E7EB] p-3 flex items-center justify-between text-xs shadow-2xs">
              <span className="text-[#69756D]">
                Page <strong className="text-[#17211B] font-bold">{page}</strong> of{' '}
                <strong className="text-[#17211B] font-bold">{totalPages}</strong> ({total} items)
              </span>

              <div className="flex items-center gap-1">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => handlePageChange(page - 1)}
                  aria-label="Previous page"
                  className="p-1.5 rounded-lg border border-[#E5E7EB] text-[#17211B] hover:bg-[#F8FAF8] disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                >
                  <ChevronLeft size={16} />
                </button>
                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => handlePageChange(page + 1)}
                  aria-label="Next page"
                  className="p-1.5 rounded-lg border border-[#E5E7EB] text-[#17211B] hover:bg-[#F8FAF8] disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                >
                  <ChevronRight size={16} />
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
