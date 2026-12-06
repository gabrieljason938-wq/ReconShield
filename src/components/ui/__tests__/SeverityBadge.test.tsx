import { describe, it, expect } from 'vitest';
import '@testing-library/jest-dom/vitest';
import { render, screen, cleanup } from '@testing-library/react';
import { SeverityBadge } from '../SeverityBadge';

describe('SeverityBadge', () => {
  it('renders Critical severity with icon and label', () => {
    render(<SeverityBadge severity="critical" />);
    const badge = screen.getByRole('status');
    expect(badge).toBeInTheDocument();
    expect(badge).toHaveAttribute('aria-label', 'Severity: Critical');
    expect(badge).toHaveTextContent('Critical');
    cleanup();
  });

  it('renders all severity levels correctly', () => {
    const levels = ['critical', 'high', 'medium', 'low', 'informational', 'passed'] as const;

    levels.forEach((level) => {
      const { unmount } = render(<SeverityBadge severity={level} />);
      const badge = screen.getByRole('status');
      expect(badge).toBeInTheDocument();
      unmount();
    });
  });

  it('supports sm and lg sizes without crashing', () => {
    const { rerender } = render(<SeverityBadge severity="high" size="sm" />);
    expect(screen.getByRole('status')).toHaveClass('text-[10px]');

    rerender(<SeverityBadge severity="high" size="lg" />);
    expect(screen.getByRole('status')).toHaveClass('text-xs');
    cleanup();
  });

  it('renders informational alias as Info/Informational', () => {
    render(<SeverityBadge severity="informational" />);
    const badge = screen.getByRole('status');
    expect(badge).toHaveAttribute('aria-label', 'Severity: Informational');
    cleanup();
  });
});
