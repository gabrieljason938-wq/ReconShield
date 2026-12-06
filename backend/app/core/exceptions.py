from typing import Any, Dict, List, Optional


class ReconShieldException(Exception):
    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_SERVER_ERROR",
        status_code: int = 500,
        field_errors: Optional[List[Dict[str, Any]]] = None,
    ):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.field_errors = field_errors or []


class UnauthorizedException(ReconShieldException):
    def __init__(self, message: str = "Invalid or expired authentication credentials"):
        super().__init__(
            message=message,
            code="UNAUTHORIZED",
            status_code=401,
        )


class ForbiddenException(ReconShieldException):
    def __init__(
        self,
        message: str = "You do not have permission to perform this action",
        code: str = "FORBIDDEN",
    ):
        super().__init__(
            message=message,
            code=code,
            status_code=403,
        )


class OutOfScopeException(ReconShieldException):
    def __init__(
        self,
        message: str = "The requested target domain is outside verified assessment scope",
    ):
        super().__init__(
            message=message,
            code="FORBIDDEN",
            status_code=403,
        )


class TargetOwnershipVerificationFailedError(ReconShieldException):
    def __init__(self, message: str):
        super().__init__(
            message=message,
            code="TARGET_VERIFICATION_FAILED",
            status_code=403,
        )


class NotFoundException(ReconShieldException):
    def __init__(self, resource: str, resource_id: str):
        super().__init__(
            message=f"{resource} '{resource_id}' was not found",
            code="NOT_FOUND",
            status_code=404,
        )


class ConflictException(ReconShieldException):
    def __init__(self, message: str, code: str = "CONFLICT"):
        super().__init__(
            message=message,
            code=code,
            status_code=409,
        )


class ValidationException(ReconShieldException):
    def __init__(
        self,
        message: str = "Validation failed for one or more fields",
        code: str = "VALIDATION_ERROR",
        field_errors: Optional[List[Dict[str, Any]]] = None,
    ):
        super().__init__(
            message=message,
            code=code,
            status_code=422,
            field_errors=field_errors,
        )


class RateLimitedException(ReconShieldException):
    def __init__(
        self,
        message: str = "Rate limit exceeded. Please wait before retrying",
        retry_after: int = 60,
    ):
        super().__init__(
            message=message,
            code="RATE_LIMITED",
            status_code=429,
        )
        self.retry_after = retry_after
        self.headers = {"Retry-After": str(retry_after)}


class PayloadTooLargeException(ReconShieldException):
    def __init__(
        self,
        message: str = "Request payload exceeds maximum permitted size",
    ):
        super().__init__(
            message=message,
            code="PAYLOAD_TOO_LARGE",
            status_code=413,
        )
