import { describe, it, expect } from 'vitest';
import { AssessmentSchema } from '../schemas';

describe('AssessmentSchema runtime validation', () => {
  it('validates a real backend response payload for draft assessment (POST /assessments)', () => {
    const backendData = {
      id: "4e767fa4-5db5-598a-aba1-45c5e7b876b8",
      reportId: "RS-2026-4E76",
      targetUrl: "https://app.example.com",
      profile: "standard",
      status: "draft",
      startedAt: null,
      finishedAt: null,
      progress: 0,
      steps: [
        {
          key: "enumeration",
          label: "Target Enumeration & Scope Validation",
          state: "pending",
          message: null,
          startedAt: null,
          completedAt: null,
          durationSeconds: null
        },
        {
          key: "port_scan",
          label: "Permitted Domain & Service Discovery",
          state: "pending",
          message: null,
          startedAt: null,
          completedAt: null,
          durationSeconds: null
        },
        {
          key: "vulnerability_probe",
          label: "Security Checks & Header Inspection",
          state: "pending",
          message: null,
          startedAt: null,
          completedAt: null,
          durationSeconds: null
        },
        {
          key: "threat_analysis",
          label: "Vulnerability Analysis & Correlation",
          state: "pending",
          message: null,
          startedAt: null,
          completedAt: null,
          durationSeconds: null
        },
        {
          key: "report_generation",
          label: "Risk Scoring & Report Compilation",
          state: "pending",
          message: null,
          startedAt: null,
          completedAt: null,
          durationSeconds: null
        }
      ],
      highestSeverity: null,
      findingsCount: 0,
      criticalCount: 0,
      highCount: 0,
      mediumCount: 0,
      lowCount: 0,
      informationalCount: 0,
      assetsDiscovered: 0,
      initiatedBy: "System Administrator",
      notes: null,
      errorMessage: null
    };

    const result = AssessmentSchema.safeParse(backendData);
    expect(result.success).toBe(true);
  });

  it('validates running and completed assessment payloads with ISO timestamps (+00:00 offset)', () => {
    const runningData = {
      id: "a-running-001",
      reportId: "RS-2026-RUN1",
      targetUrl: "https://app.example.com",
      profile: "BASIC",
      status: "running",
      startedAt: "2026-11-23T06:10:35.861393+00:00",
      finishedAt: null,
      progress: 40,
      steps: [
        {
          key: "enumeration",
          label: "Target Enumeration",
          state: "completed",
          message: "Enumeration complete",
          startedAt: "2026-11-23T06:10:35.861393+00:00",
          completedAt: "2026-11-23T06:11:00.000000+00:00",
          durationSeconds: 25
        },
        {
          key: "port_scan",
          label: "Service Discovery",
          state: "in_progress",
          message: "Probing permitted ports",
          startedAt: "2026-11-23T06:11:00.000000+00:00",
          completedAt: null,
          durationSeconds: null
        }
      ],
      highestSeverity: "medium",
      findingsCount: 2,
      criticalCount: 0,
      highCount: 0,
      mediumCount: 1,
      lowCount: 1,
      informationalCount: 0,
      assetsDiscovered: 1,
      initiatedBy: "Security Assessor",
      notes: "Routine check",
      errorMessage: null
    };

    const result = AssessmentSchema.safeParse(runningData);
    expect(result.success).toBe(true);
  });

  it('rejects invalid payloads with type mismatches', () => {
    const invalidData = {
      id: "a-invalid",
      reportId: "RS-2026-0001",
      targetUrl: "https://example.com",
      profile: "unrestricted_invalid_profile", // invalid profile
      status: "invalid_status",
      progress: 150, // exceeds 100
      steps: [],
      highestSeverity: null,
      findingsCount: -5, // negative count
      criticalCount: 0,
      highCount: 0,
      mediumCount: 0,
      lowCount: 0,
      informationalCount: 0,
      assetsDiscovered: 0,
      initiatedBy: "Admin",
    };

    const result = AssessmentSchema.safeParse(invalidData);
    expect(result.success).toBe(false);
  });
});
