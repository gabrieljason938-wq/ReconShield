import { describe, it, expect, vi } from 'vitest';
import '@testing-library/jest-dom/vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { DataTable, type ColumnDef } from '../DataTable';

interface TestRecord {
  id: string;
  host: string;
  severity: string;
  port: number;
}

const mockData: TestRecord[] = [
  { id: '1', host: 'api.demo.com', severity: 'High', port: 443 },
  { id: '2', host: 'db.demo.com', severity: 'Critical', port: 5432 },
];

const mockColumns: ColumnDef<TestRecord>[] = [
  { key: 'host', header: 'Target Host', sortable: true },
  { key: 'severity', header: 'Severity' },
  { key: 'port', header: 'Port', sortable: true },
];

describe('DataTable', () => {
  it('renders columns and data rows', () => {
    render(<DataTable columns={mockColumns} data={mockData} keyField="id" />);
    expect(screen.getByText('Target Host')).toBeInTheDocument();
    expect(screen.getByText('api.demo.com')).toBeInTheDocument();
    expect(screen.getByText('db.demo.com')).toBeInTheDocument();
  });

  it('triggers onSort when sortable column header is clicked', () => {
    const handleSort = vi.fn();
    render(
      <DataTable
        columns={mockColumns}
        data={mockData}
        sortColumn="host"
        sortDirection="asc"
        onSort={handleSort}
      />,
    );

    const sortButton = screen.getByRole('button', { name: /Target Host/i });
    fireEvent.click(sortButton);
    expect(handleSort).toHaveBeenCalledWith('host', 'desc');
  });

  it('has aria-sort attribute on sorted headers', () => {
    render(
      <DataTable
        columns={mockColumns}
        data={mockData}
        sortColumn="host"
        sortDirection="asc"
      />,
    );
    const hostHeader = screen.getByRole('columnheader', { name: /Target Host/i });
    expect(hostHeader).toHaveAttribute('aria-sort', 'ascending');
  });

  it('handles row selection via checkboxes', () => {
    const handleSelectionChange = vi.fn();
    render(
      <DataTable
        columns={mockColumns}
        data={mockData}
        selectable
        selectedKeys={new Set(['1'])}
        onSelectionChange={handleSelectionChange}
      />,
    );

    const selectAllCheckbox = screen.getByLabelText(/Select all rows/i);
    expect(selectAllCheckbox).toBeInTheDocument();

    const rowCheckbox = screen.getByLabelText(/Select row 2/i);
    fireEvent.click(rowCheckbox);
    expect(handleSelectionChange).toHaveBeenCalled();
  });

  it('displays empty state when data array is empty', () => {
    render(
      <DataTable
        columns={mockColumns}
        data={[]}
        emptyState={<div>No vulnerability data found</div>}
      />,
    );
    expect(screen.getByText('No vulnerability data found')).toBeInTheDocument();
  });
});
