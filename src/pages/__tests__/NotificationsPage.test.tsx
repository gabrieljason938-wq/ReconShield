import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import NotificationsPage from '../NotificationsPage';
import { ToastProvider } from '@/context/ToastContext';
import { api } from '@/api';

vi.mock('@/api', async () => {
  const actual = await vi.importActual<any>('@/api');
  return {
    ...actual,
    api: {
      ...actual.api,
      notifications: {
        list: vi.fn(),
        markRead: vi.fn(),
        markAllRead: vi.fn(),
      },
    },
  };
});

const mockNotifications = [
  {
    id: 'notif-1',
    type: 'finding_added',
    title: 'High Severity Finding Detected',
    message: 'Expired TLS certificate identified on target https://staging.demo.example.com',
    isRead: false,
    createdAt: '2026-10-10T14:22:00.000Z',
    resourceId: 'f-001',
    resourceType: 'finding',
  },
  {
    id: 'notif-2',
    type: 'assessment_complete',
    title: 'Assessment RS-2026-0024 Completed',
    message: 'Probe scan finalized with score 76/100. Report ready for download.',
    isRead: true,
    createdAt: '2026-10-10T13:00:00.000Z',
    resourceId: 'a-001',
    resourceType: 'assessment',
  },
];

function renderWithClient(initialRoute = '/notifications') {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: 0 },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <MemoryRouter initialEntries={[initialRoute]}>
          <NotificationsPage />
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

describe('NotificationsPage Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(api.notifications.list).mockResolvedValue({
      data: mockNotifications as any,
      total: 2,
      page: 1,
      pageSize: 15,
      hasNextPage: false,
      hasPrevPage: false,
      isMock: true,
    });
    vi.mocked(api.notifications.markRead).mockResolvedValue(undefined as any);
    vi.mocked(api.notifications.markAllRead).mockResolvedValue(undefined as any);
  });

  it('renders notifications list with title, message, and New badge for unread', async () => {
    renderWithClient();

    expect(await screen.findByText('High Severity Finding Detected')).toBeInTheDocument();
    expect(screen.getByText('Notifications')).toBeInTheDocument();
    expect(screen.getByText('Assessment RS-2026-0024 Completed')).toBeInTheDocument();
    expect(screen.getByText('New')).toBeInTheDocument();
    expect(screen.getByText(/Expired TLS certificate/i)).toBeInTheDocument();
  });

  it('calls api.notifications.markAllRead when "Mark All Read" is clicked', async () => {
    renderWithClient();

    await screen.findByText('High Severity Finding Detected');
    const markAllBtn = screen.getByRole('button', { name: /mark all read/i });
    expect(markAllBtn).toBeEnabled();

    fireEvent.click(markAllBtn);

    await waitFor(() => {
      expect(api.notifications.markAllRead).toHaveBeenCalled();
    });
  });

  it('calls api.notifications.markRead when individual mark as read is clicked', async () => {
    renderWithClient();

    const markReadBtn = await screen.findByRole('button', { name: /mark notification as read/i });
    fireEvent.click(markReadBtn);

    await waitFor(() => {
      expect(api.notifications.markRead).toHaveBeenCalledWith('notif-1');
    });
  });

  it('renders empty state when there are no notifications', async () => {
    vi.mocked(api.notifications.list).mockResolvedValue({
      data: [],
      total: 0,
      page: 1,
      pageSize: 15,
      hasNextPage: false,
      hasPrevPage: false,
      isMock: true,
    });

    renderWithClient();

    expect(await screen.findByText(/no notifications right now/i)).toBeInTheDocument();
  });

  it('renders error state on API failure and allows retry', async () => {
    vi.mocked(api.notifications.list).mockRejectedValue(new Error('Network error'));

    renderWithClient();

    expect(await screen.findByText(/could not load notifications/i)).toBeInTheDocument();
    const retryBtn = screen.getByRole('button', { name: /try again/i });
    expect(retryBtn).toBeInTheDocument();
  });
});
