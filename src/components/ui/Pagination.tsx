import { ChevronLeft, ChevronRight, MoreHorizontal } from 'lucide-react';
import { cn } from '../../lib/utils';

export interface PaginationProps {
  currentPage: number;
  totalPages: number;
  onPageChange: (page: number) => void;
  totalItems?: number;
  pageSize?: number;
  siblingCount?: number;
  className?: string;
}

export function Pagination({
  currentPage,
  totalPages,
  onPageChange,
  totalItems,
  pageSize,
  siblingCount = 1,
  className,
}: PaginationProps) {
  const getPageNumbers = () => {
    const totalNumbers = siblingCount * 2 + 3; // siblings + current + first + last
    const totalBlocks = totalNumbers + 2; // + 2 dots

    if (totalPages <= totalBlocks) {
      return Array.from({ length: totalPages }, (_, i) => i + 1);
    }

    const leftSiblingIndex = Math.max(currentPage - siblingCount, 1);
    const rightSiblingIndex = Math.min(currentPage + siblingCount, totalPages);

    const shouldShowLeftDots = leftSiblingIndex > 2;
    const shouldShowRightDots = rightSiblingIndex < totalPages - 2;

    const firstPageIndex = 1;
    const lastPageIndex = totalPages;

    if (!shouldShowLeftDots && shouldShowRightDots) {
      const leftItemCount = 3 + 2 * siblingCount;
      const leftRange = Array.from({ length: leftItemCount }, (_, i) => i + 1);
      return [...leftRange, 'DOTS', totalPages];
    }

    if (shouldShowLeftDots && !shouldShowRightDots) {
      const rightItemCount = 3 + 2 * siblingCount;
      const rightRange = Array.from(
        { length: rightItemCount },
        (_, i) => totalPages - rightItemCount + i + 1,
      );
      return [firstPageIndex, 'DOTS', ...rightRange];
    }

    if (shouldShowLeftDots && shouldShowRightDots) {
      const middleRange = Array.from(
        { length: rightSiblingIndex - leftSiblingIndex + 1 },
        (_, i) => leftSiblingIndex + i,
      );
      return [firstPageIndex, 'DOTS', ...middleRange, 'DOTS', lastPageIndex];
    }

    return [];
  };

  const pages = getPageNumbers();

  const startItem = totalItems !== undefined && pageSize !== undefined
    ? (currentPage - 1) * pageSize + 1
    : null;
  const endItem = totalItems !== undefined && pageSize !== undefined
    ? Math.min(currentPage * pageSize, totalItems)
    : null;

  return (
    <nav
      role="navigation"
      aria-label="Pagination Navigation"
      className={cn('flex flex-wrap items-center justify-between gap-3 w-full text-left', className)}
    >
      {totalItems !== undefined && startItem !== null && endItem !== null ? (
        <span className="text-xs text-[#69756D]">
          Showing <strong className="font-semibold text-[#17211B]">{startItem} - {endItem}</strong> of{' '}
          <strong className="font-semibold text-[#17211B]">{totalItems}</strong> items
        </span>
      ) : (
        <span className="text-xs text-[#69756D]">
          Page <strong className="font-semibold text-[#17211B]">{currentPage}</strong> of{' '}
          <strong className="font-semibold text-[#17211B]">{totalPages}</strong>
        </span>
      )}

      <div className="flex items-center gap-1 select-none">
        <button
          type="button"
          onClick={() => onPageChange(currentPage - 1)}
          disabled={currentPage <= 1}
          aria-label="Go to previous page"
          className="w-8 h-8 rounded-lg border border-[#E5E7EB] bg-white text-[#69756D] hover:bg-[#F4F5F7] hover:text-[#17211B] disabled:opacity-40 disabled:cursor-not-allowed flex items-center justify-center transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D]"
        >
          <ChevronLeft size={16} aria-hidden="true" />
        </button>

        {pages.map((p, index) => {
          if (p === 'DOTS') {
            return (
              <span
                key={`dots-${index}`}
                className="w-8 h-8 flex items-center justify-center text-[#69756D]"
                aria-hidden="true"
              >
                <MoreHorizontal size={14} />
              </span>
            );
          }

          const pageNum = p as number;
          const isCurrent = pageNum === currentPage;

          return (
            <button
              key={pageNum}
              type="button"
              onClick={() => onPageChange(pageNum)}
              aria-label={`Go to page ${pageNum}`}
              aria-current={isCurrent ? 'page' : undefined}
              className={cn(
                'w-8 h-8 rounded-lg font-mono text-xs font-semibold transition-all flex items-center justify-center',
                'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D]',
                isCurrent
                  ? 'bg-[#1B5238] text-white shadow-xs'
                  : 'bg-white border border-[#E5E7EB] text-[#17211B] hover:bg-[#F4F5F7] hover:border-[#BFC9C0]',
              )}
            >
              {pageNum}
            </button>
          );
        })}

        <button
          type="button"
          onClick={() => onPageChange(currentPage + 1)}
          disabled={currentPage >= totalPages}
          aria-label="Go to next page"
          className="w-8 h-8 rounded-lg border border-[#E5E7EB] bg-white text-[#69756D] hover:bg-[#F4F5F7] hover:text-[#17211B] disabled:opacity-40 disabled:cursor-not-allowed flex items-center justify-center transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D]"
        >
          <ChevronRight size={16} aria-hidden="true" />
        </button>
      </div>
    </nav>
  );
}
