/**
 * src/lib/csv.ts
 * Safe CSV generation with defense against spreadsheet formula injection (CWE-1236 / OWASP CSV Injection).
 */

/**
 * Sanitizes a single CSV cell value and wraps it with double quotes.
 * If the value starts with formula triggers (=, +, -, @, \t, \r),
 * it prepends a single quote (') to force spreadsheet software (Excel, Calc, Sheets)
 * to evaluate the cell strictly as plain text.
 */
export function sanitizeCsvCell(value: unknown): string {
  if (value === null || value === undefined) {
    return '""';
  }
  let str = String(value);

  // Protect against spreadsheet formula injection by prefixing cells starting with = + - @ \t \r
  if (/^[=+\-@\t\r]/.test(str)) {
    str = `'${str}`;
  }

  // Escape existing double quotes by doubling them
  const escaped = str.replace(/"/g, '""');
  return `"${escaped}"`;
}

export interface CsvColumn<T> {
  key: keyof T | string;
  label: string;
  format?: (row: T) => unknown;
}

/**
 * Generates an RFC-4180 compliant CSV string with formula injection protection.
 */
export function generateCsv<T>(
  columns: CsvColumn<T>[],
  data: T[]
): string {
  const headerRow = columns.map((col) => sanitizeCsvCell(col.label)).join(',');
  const dataRows = data.map((row) =>
    columns
      .map((col) => {
        const val = col.format
          ? col.format(row)
          : (row as Record<string, unknown>)[col.key as string];
        return sanitizeCsvCell(val);
      })
      .join(',')
  );

  return [headerRow, ...dataRows].join('\r\n');
}

/**
 * Triggers a browser download of the CSV content.
 */
export function downloadCsvFile(csvContent: string, filename: string): void {
  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename.endsWith('.csv') ? filename : `${filename}.csv`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
