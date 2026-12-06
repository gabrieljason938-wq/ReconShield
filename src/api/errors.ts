/**
 * src/api/errors.ts
 *
 * Typed API errors with discriminated union — every failure the
 * client can produce is representable as a structured object rather
 * than a plain Error string.
 */

// ─────────────────────────────────────────────────────────────
// Error codes — mirrors HTTP status codes + domain errors
// ─────────────────────────────────────────────────────────────

export const API_ERROR_CODES = {
  // Network / transport
  NETWORK_ERROR: 'NETWORK_ERROR',
  TIMEOUT: 'TIMEOUT',
  // Auth
  UNAUTHORIZED: 'UNAUTHORIZED',
  FORBIDDEN: 'FORBIDDEN',
  // Resource
  NOT_FOUND: 'NOT_FOUND',
  CONFLICT: 'CONFLICT',
  // Validation
  VALIDATION_ERROR: 'VALIDATION_ERROR',
  // Server
  INTERNAL_SERVER_ERROR: 'INTERNAL_SERVER_ERROR',
  SERVICE_UNAVAILABLE: 'SERVICE_UNAVAILABLE',
  // Rate-limit
  RATE_LIMITED: 'RATE_LIMITED',
  // Domain
  ASSESSMENT_ALREADY_RUNNING: 'ASSESSMENT_ALREADY_RUNNING',
  TARGET_UNREACHABLE: 'TARGET_UNREACHABLE',
  EXPORT_GENERATION_FAILED: 'EXPORT_GENERATION_FAILED',
  // Unknown
  UNKNOWN: 'UNKNOWN',
} as const;

export type ApiErrorCode = (typeof API_ERROR_CODES)[keyof typeof API_ERROR_CODES];

// ─────────────────────────────────────────────────────────────
// Field-level validation error (mirrors standard JSON:API / RFC 9457)
// ─────────────────────────────────────────────────────────────

export interface FieldError {
  field: string;
  message: string;
  code?: string;
}

// ─────────────────────────────────────────────────────────────
// The main typed error class
// ─────────────────────────────────────────────────────────────

export class ApiError extends Error {
  readonly code: ApiErrorCode;
  readonly statusCode: number | undefined;
  readonly fieldErrors: FieldError[] | undefined;
  readonly requestId: string | undefined;
  readonly isMock: boolean;
  readonly retryAfter: number | undefined;

  constructor(options: {
    message: string;
    code: ApiErrorCode;
    statusCode?: number;
    fieldErrors?: FieldError[];
    requestId?: string;
    isMock?: boolean;
    retryAfter?: number;
    cause?: unknown;
  }) {
    super(options.message, { cause: options.cause });
    this.name = 'ApiError';
    this.code = options.code;
    this.statusCode = options.statusCode;
    this.fieldErrors = options.fieldErrors;
    this.requestId = options.requestId;
    this.isMock = options.isMock ?? false;
    this.retryAfter = options.retryAfter;
  }

  /** Returns true if the error is a 401 / session expiry */
  isAuthError(): boolean {
    return this.code === API_ERROR_CODES.UNAUTHORIZED;
  }

  /** Returns true if retrying is likely to help */
  isRetryable(): boolean {
    return (
      this.code === API_ERROR_CODES.NETWORK_ERROR ||
      this.code === API_ERROR_CODES.TIMEOUT ||
      this.code === API_ERROR_CODES.SERVICE_UNAVAILABLE ||
      (this.statusCode !== undefined && this.statusCode >= 500)
    );
  }

  toJSON() {
    return {
      name: this.name,
      message: this.message,
      code: this.code,
      statusCode: this.statusCode,
      fieldErrors: this.fieldErrors,
      requestId: this.requestId,
    };
  }
}

// ─────────────────────────────────────────────────────────────
// Factory helpers
// ─────────────────────────────────────────────────────────────

export function notFoundError(resource: string, id: string, isMock = false): ApiError {
  return new ApiError({
    message: `${resource} with id "${id}" was not found.`,
    code: API_ERROR_CODES.NOT_FOUND,
    statusCode: 404,
    isMock,
  });
}

export function validationError(
  message: string,
  fieldErrors?: FieldError[],
  isMock = false,
): ApiError {
  return new ApiError({
    message,
    code: API_ERROR_CODES.VALIDATION_ERROR,
    statusCode: 422,
    fieldErrors,
    isMock,
  });
}

export function unauthorizedError(isMock = false): ApiError {
  return new ApiError({
    message: 'Authentication required. Please log in.',
    code: API_ERROR_CODES.UNAUTHORIZED,
    statusCode: 401,
    isMock,
  });
}

export function networkError(cause?: unknown): ApiError {
  return new ApiError({
    message: 'Network request failed. Check your connection.',
    code: API_ERROR_CODES.NETWORK_ERROR,
    cause,
  });
}

/** Type-guard: check if an unknown error is a typed ApiError */
export function isApiError(err: unknown): err is ApiError {
  return err instanceof ApiError;
}
