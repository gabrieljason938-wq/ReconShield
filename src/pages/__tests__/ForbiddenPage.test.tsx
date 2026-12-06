import { describe, it, expect, vi, beforeEach } from 'vitest';
import '@testing-library/jest-dom/vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import ForbiddenPage from '../ForbiddenPage';
import { AuthProvider } from '@/features/auth/AuthContext';
import { ToastProvider } from '@/context/ToastContext';

function renderForbiddenPage() {
  return render(
    <ToastProvider>
      <AuthProvider>
        <MemoryRouter initialEntries={['/403']}>
          <Routes>
            <Route path="/403" element={<ForbiddenPage />} />
            <Route path="/" element={<div data-testid="dashboard-page">Dashboard</div>} />
            <Route path="/login" element={<div data-testid="login-page">Login</div>} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>
    </ToastProvider>,
  );
}

describe('ForbiddenPage Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders HTTP 403 badge, heading, explanation, and action buttons', () => {
    renderForbiddenPage();

    expect(screen.getByText(/access forbidden/i)).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: /insufficient permissions/i })).toBeInTheDocument();
    expect(screen.getByText(/you do not have the required role privileges/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /go back/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /dashboard/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /switch account/i })).toBeInTheDocument();
  });

  it('navigates to dashboard when Dashboard button is clicked', () => {
    renderForbiddenPage();

    const dashboardBtn = screen.getByRole('button', { name: /dashboard/i });
    fireEvent.click(dashboardBtn);

    expect(screen.getByTestId('dashboard-page')).toBeInTheDocument();
  });
});

