/**
 * src/api/hooks/useReports.ts
 */
import { useQuery, useMutation } from '@tanstack/react-query';
import { api } from '../index';

export const reportKeys = {
  all: ['reports'] as const,
  detail: (assessmentId: string) => [...reportKeys.all, 'detail', assessmentId] as const,
};

export function useReport(assessmentId: string) {
  return useQuery({
    queryKey: reportKeys.detail(assessmentId),
    queryFn: () => api.reports.get(assessmentId),
    staleTime: 5 * 60_000, // reports don't change often
    enabled: !!assessmentId,
  });
}

export function useReports() {
  return useQuery({
    queryKey: reportKeys.all,
    queryFn: () => api.reports.list(),
    staleTime: 5 * 60_000,
  });
}

/** Download the report as a CSV blob and trigger a browser download */
export function useExportCsv() {
  return useMutation({
    mutationFn: (assessmentId: string) => api.reports.exportCsv(assessmentId),
    onSuccess: (blob, assessmentId) => {
      triggerDownload(blob, `RS-${assessmentId}.csv`, 'text/csv');
    },
  });
}

/** Download the report as a PDF blob and trigger a browser download */
export function useExportPdf() {
  return useMutation({
    mutationFn: (assessmentId: string) => api.reports.exportPdf(assessmentId),
    onSuccess: (blob, assessmentId) => {
      triggerDownload(blob, `RS-${assessmentId}.pdf`, 'application/pdf');
    },
  });
}

function triggerDownload(blob: Blob, filename: string, mime: string) {
  const url = URL.createObjectURL(new Blob([blob], { type: mime }));
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
