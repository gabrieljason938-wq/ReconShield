import { describe, it, expect, vi } from 'vitest';
import '@testing-library/jest-dom/vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { Stepper, type StepItem } from '../Stepper';

describe('Stepper', () => {
  const sampleSteps: StepItem[] = [
    { id: '1', label: 'Enumeration', status: 'completed' },
    { id: '2', label: 'Port Scanning', status: 'completed' },
    { id: '3', label: 'Active Probing', status: 'in_progress', description: 'Sending probes' },
    { id: '4', label: 'Threat Analysis', status: 'pending' },
    { id: '5', label: 'Exploit Check', status: 'failed' },
    { id: '6', label: 'Optional Report', status: 'skipped' },
  ];

  it('renders all step labels', () => {
    render(<Stepper steps={sampleSteps} />);
    expect(screen.getByText('Enumeration')).toBeInTheDocument();
    expect(screen.getByText('Port Scanning')).toBeInTheDocument();
    expect(screen.getByText('Active Probing')).toBeInTheDocument();
    expect(screen.getByText('Threat Analysis')).toBeInTheDocument();
    expect(screen.getByText('Exploit Check')).toBeInTheDocument();
    expect(screen.getByText('Optional Report')).toBeInTheDocument();
  });

  it('sets aria-current="step" on the in_progress step item', () => {
    render(<Stepper steps={sampleSteps} />);
    const currentStep = screen.getByRole('listitem', { current: 'step' });
    expect(currentStep).toBeInTheDocument();
    expect(currentStep).toHaveTextContent('Active Probing');
  });

  it('calls onStepClick when step button is clicked', () => {
    const handleStepClick = vi.fn();
    render(<Stepper steps={sampleSteps} onStepClick={handleStepClick} />);
    const firstStepButton = screen.getByRole('button', { name: /Enumeration/i });
    fireEvent.click(firstStepButton);
    expect(handleStepClick).toHaveBeenCalledWith(0, sampleSteps[0]);
  });

  it('supports horizontal orientation', () => {
    render(<Stepper steps={sampleSteps} orientation="horizontal" />);
    const list = screen.getByRole('list');
    expect(list).toHaveClass('w-full');
    const items = screen.getAllByRole('listitem');
    expect(items[0]).toHaveClass('flex-1');
  });
});
