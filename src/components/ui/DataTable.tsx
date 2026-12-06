import * as React from 'react';
import { ArrowUpDown, ArrowUp, ArrowDown } from 'lucide-react';
import { cn } from '../../lib/utils';
import { Checkbox } from './Checkbox';
import { SkeletonRow } from './Skeleton';
import { EmptyState } from './EmptyState';

export type SortDirection = 'asc' | 'desc' | null;

export interface ColumnDef<T> {
  key: string;
  header: React.ReactNode;
  cell?: (item: T, index: number) => React.ReactNode;
  sortable?: boolean;
  className?: string;
  headerClassName?: string;
  width?: string;
}

export interface DataTableProps<T> {
  columns: ColumnDef<T>[];
  data: T[];
  keyField?: keyof T | ((item: T, index: number) => string | number);
  sortColumn?: string | null;
  sortDirection?: SortDirection;
  onSort?: (columnKey: string, direction: SortDirection) => void;
  selectable?: boolean;
  selectedKeys?: Set<string | number>;
  onSelectionChange?: (selectedKeys: Set<string | number>) => void;
  isLoading?: boolean;
  emptyState?: React.ReactNode;
  stickyHeader?: boolean;
  dense?: boolean;
  renderMobileCard?: (item: T, index: number, isSelected: boolean) => React.ReactNode;
  className?: string;
  ariaLabel?: string;
}

export function DataTable<T extends Record<string, any>>({
  columns,
  data,
  keyField = 'id',
  sortColumn,
  sortDirection,
  onSort,
  selectable = false,
  selectedKeys = new Set(),
  onSelectionChange,
  isLoading = false,
  emptyState,
  stickyHeader = true,
  dense = false,
  renderMobileCard,
  className,
  ariaLabel = 'Data Table',
}: DataTableProps<T>) {
  const getItemKey = (item: T, index: number): string | number => {
    if (typeof keyField === 'function') {
      return keyField(item, index);
    }
    return item[keyField] !== undefined ? item[keyField] : index;
  };

  const handleSelectAll = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!onSelectionChange) return;
    if (e.target.checked) {
      const allKeys = new Set(data.map((item, idx) => getItemKey(item, idx)));
      onSelectionChange(allKeys);
    } else {
      onSelectionChange(new Set());
    }
  };

  const handleSelectRow = (key: string | number) => {
    if (!onSelectionChange) return;
    const newSelected = new Set(selectedKeys);
    if (newSelected.has(key)) {
      newSelected.delete(key);
    } else {
      newSelected.add(key);
    }
    onSelectionChange(newSelected);
  };

  const handleHeaderSort = (colKey: string, isSortable?: boolean) => {
    if (!isSortable || !onSort) return;
    let nextDirection: SortDirection = 'asc';
    if (sortColumn === colKey) {
      if (sortDirection === 'asc') nextDirection = 'desc';
      else if (sortDirection === 'desc') nextDirection = null;
    }
    onSort(colKey, nextDirection);
  };

  const isAllSelected = data.length > 0 && data.every((item, idx) => selectedKeys.has(getItemKey(item, idx)));
  const isPartiallySelected = data.some((item, idx) => selectedKeys.has(getItemKey(item, idx))) && !isAllSelected;

  const totalColumns = columns.length + (selectable ? 1 : 0);

  return (
    <div className={cn('w-full flex flex-col text-left', className)}>
      {/* Mobile Card Fallback (shown on screens < md if renderMobileCard provided) */}
      {renderMobileCard && (
        <div className="flex flex-col gap-3 md:hidden">
          {isLoading ? (
            <div className="p-6 text-center text-xs text-[#69756D]">Loading records...</div>
          ) : data.length === 0 ? (
            emptyState || (
              <EmptyState
                icon={<ArrowUpDown size={24} />}
                title="No records found"
                description="There are no items to display in this list."
              />
            )
          ) : (
            data.map((item, idx) => {
              const key = getItemKey(item, idx);
              const isSelected = selectedKeys.has(key);
              return (
                <div key={key} className="relative">
                  {renderMobileCard(item, idx, isSelected)}
                </div>
              );
            })
          )}
        </div>
      )}

      {/* Desktop / Standard Table View */}
      <div
        className={cn(
          'w-full overflow-x-auto rounded-2xl border border-[#E5E7EB] bg-white shadow-xs',
          renderMobileCard ? 'hidden md:block' : 'block',
        )}
      >
        <table
          className="w-full text-left border-collapse min-w-[640px]"
          aria-label={ariaLabel}
        >
          <thead>
            <tr
              className={cn(
                'bg-[#F8FAF8] border-b border-[#E5E7EB] text-[#69756D] font-mono text-[11px] font-semibold uppercase tracking-wider',
                stickyHeader && 'sticky top-0 z-10',
              )}
            >
              {selectable && (
                <th scope="col" className="w-12 px-4 py-3.5 text-center">
                  <div className="flex items-center justify-center">
                    <Checkbox
                      checked={isAllSelected}
                      indeterminate={isPartiallySelected}
                      onChange={handleSelectAll}
                      aria-label="Select all rows"
                    />
                  </div>
                </th>
              )}

              {columns.map((col) => {
                const isCurrentSort = sortColumn === col.key;
                const ariaSortValue = isCurrentSort
                  ? sortDirection === 'asc'
                    ? 'ascending'
                    : sortDirection === 'desc'
                      ? 'descending'
                      : 'none'
                  : col.sortable
                    ? 'none'
                    : undefined;

                return (
                  <th
                    key={col.key}
                    scope="col"
                    aria-sort={ariaSortValue}
                    style={{ width: col.width }}
                    className={cn('px-4 py-3.5', col.headerClassName)}
                  >
                    {col.sortable ? (
                      <button
                        type="button"
                        onClick={() => handleHeaderSort(col.key, col.sortable)}
                        className="inline-flex items-center gap-1.5 font-semibold text-[#69756D] hover:text-[#17211B] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D] rounded-md px-1 -ml-1 py-0.5"
                      >
                        <span>{col.header}</span>
                        {isCurrentSort && sortDirection === 'asc' ? (
                          <ArrowUp size={13} className="text-[#26734D]" aria-hidden="true" />
                        ) : isCurrentSort && sortDirection === 'desc' ? (
                          <ArrowDown size={13} className="text-[#26734D]" aria-hidden="true" />
                        ) : (
                          <ArrowUpDown size={12} className="opacity-40" aria-hidden="true" />
                        )}
                      </button>
                    ) : (
                      col.header
                    )}
                  </th>
                );
              })}
            </tr>
          </thead>

          <tbody className="divide-y divide-[#E5E7EB]">
            {isLoading ? (
              Array.from({ length: 4 }).map((_, i) => (
                <SkeletonRow key={i} cols={totalColumns} />
              ))
            ) : data.length === 0 ? (
              <tr>
                <td colSpan={totalColumns} className="p-8 text-center">
                  {emptyState || (
                    <EmptyState
                      icon={<ArrowUpDown size={24} />}
                      title="No records found"
                      description="There are no items matching the current query."
                    />
                  )}
                </td>
              </tr>
            ) : (
              data.map((item, idx) => {
                const key = getItemKey(item, idx);
                const isSelected = selectedKeys.has(key);

                return (
                  <tr
                    key={key}
                    aria-selected={selectable ? isSelected : undefined}
                    className={cn(
                      'transition-colors group hover:bg-[#EDF8F0]/60',
                      isSelected ? 'bg-[#DDF4E5]/40' : 'bg-white',
                      dense ? 'h-[52px]' : 'h-[64px]',
                    )}
                  >
                    {selectable && (
                      <td className="px-4 py-3 text-center w-12">
                        <div className="flex items-center justify-center">
                          <Checkbox
                            checked={isSelected}
                            onChange={() => handleSelectRow(key)}
                            aria-label={`Select row ${idx + 1}`}
                          />
                        </div>
                      </td>
                    )}

                    {columns.map((col) => {
                      const cellContent = col.cell
                        ? col.cell(item, idx)
                        : item[col.key];

                      return (
                        <td
                          key={col.key}
                          className={cn('px-4 py-3 text-sm text-[#17211B]', col.className)}
                        >
                          {cellContent}
                        </td>
                      );
                    })}
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
