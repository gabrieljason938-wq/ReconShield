import { describe, it, expect, vi, beforeEach } from 'vitest';
import '@testing-library/jest-dom/vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import LoginPage from '../LoginPage';
import { AuthProvider } from '@/features/auth/AuthContext';
import { ToastProvider } from '@/context/ToastContext';
import { api } from '@/api';
import { ApiError, API_ERROR_CODES } from '@/api/errors';

function renderLoginPage(initialRoute = '/login', routeState?: unknown) {
  return render(
    <ToastProvider>
      <AuthProvider>
        <MemoryRouter initialEntries={[{ pathname: initialRoute, state: routeState }]}>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/" element={<div data-testid="dashboard-page">Dashboard</div>} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>
    </ToastProvider>,
  );
}

describe('LoginPage Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    sessionStorage.clear();
    localStorage.clear();
  });

  it('renders all form fields, labels, buttons, and trust indicators', () => {
    renderLoginPage();

    expect(screen.getByRole('heading', { name: /welcome back/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/email address/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/^password/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/remember me/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /sign in/i })).toBeInTheDocument();
    expect(screen.getByText(/enterprise security architecture/i)).toBeInTheDocument();
    expect(screen.getAllByText(/wcag 2.2 aa/i)[0]).toBeInTheDocument();
  });

  it('validates empty required fields and displays inline error messages', async () => {
    renderLoginPage();

    const emailInput = screen.getByLabelText(/email address/i);
    const passwordInput = screen.getByLabelText(/^password/i);
    const submitBtn = screen.getByRole('button', { name: /sign in/i });

    // Clear pre-populated default values
    fireEvent.change(emailInput, { target: { value: '' } });
    fireEvent.change(passwordInput, { target: { value: '' } });

    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(screen.getByText(/email is required/i)).toBeInTheDocument();
      expect(screen.getByText(/password is required/i)).toBeInTheDocument();
    });
  });

  it('validates invalid email format', async () => {
    renderLoginPage();

    const emailInput = screen.getByLabelText(/email address/i);
    const submitBtn = screen.getByRole('button', { name: /sign in/i });

    fireEvent.change(emailInput, { target: { value: 'not-an-email' } });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(screen.getByText(/enter a valid email address/i)).toBeInTheDocument();
    });
  });

  it('toggles password visibility between masked and plain text', () => {
    renderLoginPage();

    const passwordInput = screen.getByLabelText(/^password/i);
    const toggleBtn = screen.getByLabelText(/show password/i);

    expect(passwordInput).toHaveAttribute('type', 'password');

    fireEvent.click(toggleBtn);
    expect(passwordInput).toHaveAttribute('type', 'text');
    expect(screen.getByLabelText(/hide password/i)).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText(/hide password/i));
    expect(passwordInput).toHaveAttribute('type', 'password');
  });

  it('handles failed-login flow and surfaces invalid-credentials error banner', async () => {
    renderLoginPage();

    const emailInput = screen.getByLabelText(/email address/i);
    const passwordInput = screen.getByLabelText(/^password/i);
    const submitBtn = screen.getByRole('button', { name: /sign in/i });

    // Type credentials that trigger failure in mock auth
    fireEvent.change(emailInput, { target: { value: 'unknown@domain.com' } });
    fireEvent.change(passwordInput, { target: { value: 'wrongpassword' } });

    fireEvent.click(submitBtn);

    // Verify invalid auth banner appears
    await waitFor(
      () => {
        const alert = document.getElementById('alert-invalid');
        expect(alert).toBeInTheDocument();
        expect(alert).toHaveTextContent(/incorrect email or password/i);
      },
      { timeout: 3000 },
    );

    // Check error attributes on inputs
    expect(emailInput).toHaveAttribute('aria-invalid', 'true');
    expect(passwordInput).toHaveAttribute('aria-invalid', 'true');
  });

  it('handles successful login flow and redirects to destination', async () => {
    renderLoginPage();

    const emailInput = screen.getByLabelText(/email address/i);
    const passwordInput = screen.getByLabelText(/^password/i);
    const submitBtn = screen.getByRole('button', { name: /sign in/i });

    fireEvent.change(emailInput, { target: { value: 'jaso@reconshield.io' } });
    fireEvent.change(passwordInput, { target: { value: 'assessment-key-2026' } });

    fireEvent.click(submitBtn);

    await waitFor(
      () => {
        expect(screen.getByText(/signed in\. redirecting…/i)).toBeInTheDocument();
      },
      { timeout: 3000 },
    );

    await waitFor(
      () => {
        expect(screen.getByTestId('dashboard-page')).toBeInTheDocument();
      },
      { timeout: 3000 },
    );
  });

  it('handles rate limit (429) error displaying retry time', async () => {
    vi.spyOn(api.auth, 'login').mockRejectedValueOnce(
      new ApiError({
        message: 'Rate limit exceeded',
        code: API_ERROR_CODES.RATE_LIMITED,
        statusCode: 429,
        retryAfter: 60,
      }),
    );

    renderLoginPage();

    const emailInput = screen.getByLabelText(/email address/i);
    const passwordInput = screen.getByLabelText(/^password/i);
    const submitBtn = screen.getByRole('button', { name: /sign in/i });

    fireEvent.change(emailInput, { target: { value: 'admin@reconshield.io' } });
    fireEvent.change(passwordInput, { target: { value: 'password123' } });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      const alert = document.getElementById('alert-invalid');
      expect(alert).toBeInTheDocument();
      expect(alert).toHaveTextContent(/too many login attempts\. please wait 60 seconds before retrying/i);
    });
  });

  it('handles deactivated/disabled user error with clear administrative guidance', async () => {
    vi.spyOn(api.auth, 'login').mockRejectedValueOnce(
      new ApiError({
        message: 'Account is deactivated. Contact your administrator.',
        code: API_ERROR_CODES.UNAUTHORIZED,
        statusCode: 401,
      }),
    );

    renderLoginPage();

    const emailInput = screen.getByLabelText(/email address/i);
    const passwordInput = screen.getByLabelText(/^password/i);
    const submitBtn = screen.getByRole('button', { name: /sign in/i });

    fireEvent.change(emailInput, { target: { value: 'disabled@reconshield.io' } });
    fireEvent.change(passwordInput, { target: { value: 'password123' } });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      const alert = document.getElementById('alert-invalid');
      expect(alert).toBeInTheDocument();
      expect(alert).toHaveTextContent(/this account has been deactivated\. please contact your administrator/i);
    });
  });

  it('handles server unavailable (503 / network error) with a safe error message', async () => {
    vi.spyOn(api.auth, 'login').mockRejectedValueOnce(
      new ApiError({
        message: 'Service Unavailable',
        code: API_ERROR_CODES.SERVICE_UNAVAILABLE,
        statusCode: 503,
      }),
    );

    renderLoginPage();

    const emailInput = screen.getByLabelText(/email address/i);
    const passwordInput = screen.getByLabelText(/^password/i);
    const submitBtn = screen.getByRole('button', { name: /sign in/i });

    fireEvent.change(emailInput, { target: { value: 'admin@reconshield.io' } });
    fireEvent.change(passwordInput, { target: { value: 'password123' } });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      const alert = document.getElementById('alert-invalid');
      expect(alert).toBeInTheDocument();
      expect(alert).toHaveTextContent(/authentication service is currently unavailable/i);
    });
  });

  it('displays session expired toast when arriving with expired session state', async () => {
    renderLoginPage('/login', { sessionExpired: true });

    await waitFor(() => {
      expect(screen.getByText(/your session has expired\. please sign in again/i)).toBeInTheDocument();
    });
  });
});
