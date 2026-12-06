import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import NewAssessmentPage from '../NewAssessmentPage';
import { ToastProvider } from '@/context/ToastContext';
import { AuthProvider } from '@/features/auth/AuthContext';
import { api } from '@/api';

vi.mock('@/api', async () => {
  const actual = await vi.importActual<any>('@/api');
  return {
    ...actual,
    api: {
      ...actual.api,
      assessments: {
        ...actual.api.assessments,
        create: vi.fn(),
      },
    },
  };
});

function renderNewAssessmentPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={['/assessments/new']}>
            <Routes>
              <Route path="/assessments/new" element={<NewAssessmentPage />} />
              <Route path="/assessments/:id" element={<div data-testid="detail-page">Detail</div>} />
            </Routes>
          </MemoryRouter>
        </AuthProvider>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

describe('NewAssessmentPage Form and Validation', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders page title, scope summary, warning, and profile cards', () => {
    renderNewAssessmentPage();

    expect(screen.getByRole('heading', { name: /new security assessment/i })).toBeInTheDocument();
    expect(screen.getAllByText(/basic website check/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/extended lab assessment/i)).toBeInTheDocument();
    expect(screen.getByText(/unauthorized testing is strictly prohibited/i)).toBeInTheDocument();
    expect(screen.getByText(/execution envelope/i)).toBeInTheDocument();
  });

  it('disables the Start Assessment button until authorization checkbox is checked', async () => {
    renderNewAssessmentPage();

    const submitBtn = screen.getByRole('button', { name: /start assessment/i });
    expect(submitBtn).toBeDisabled();

    // Check the authorization checkbox
    const authCheckbox = screen.getByLabelText(/i confirm i own this website/i);
    fireEvent.click(authCheckbox);

    // Form has default valid URL (https://demo.example.com), so button should become enabled
    await waitFor(() => {
      expect(submitBtn).not.toBeDisabled();
    });
  });

  it('shows validation error when target URL is invalid', async () => {
    renderNewAssessmentPage();

    const urlInput = screen.getByLabelText(/website or lab url/i);
    fireEvent.change(urlInput, { target: { value: 'not-valid-no-domain' } });

    const authCheckbox = screen.getByLabelText(/i confirm i own this website/i);
    fireEvent.click(authCheckbox);

    const submitBtn = screen.getByRole('button', { name: /start assessment/i });
    expect(submitBtn).toBeDisabled();

    await waitFor(() => {
      expect(screen.getByText(/enter a valid url/i)).toBeInTheDocument();
    });
  });

  it('successfully submits and calls api.assessments.create when form is valid', async () => {
    (api.assessments.create as any).mockResolvedValueOnce({
      data: { id: 'a-new-123', targetUrl: 'https://demo.example.com', status: 'queued' },
    });

    renderNewAssessmentPage();

    const authCheckbox = screen.getByLabelText(/i confirm i own this website/i);
    fireEvent.click(authCheckbox);

    const submitBtn = screen.getByRole('button', { name: /start assessment/i });
    await waitFor(() => expect(submitBtn).not.toBeDisabled());

    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(api.assessments.create).toHaveBeenCalledWith(
        expect.objectContaining({
          targetUrl: 'https://demo.example.com',
          profile: 'basic',
        }),
      );
    });
  });
});
