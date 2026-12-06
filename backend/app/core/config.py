import json
from typing import List, Union
from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_ENV: str = Field(
        default="development",
        validation_alias=AliasChoices("APP_ENV", "ENVIRONMENT"),
        description="Application environment: development, staging, production, testing",
    )
    LOG_LEVEL: str = Field(
        default="INFO",
        description="Standard logging severity level: DEBUG, INFO, WARNING, ERROR, CRITICAL",
    )
    PROJECT_NAME: str = "ReconShield Assessment Engine"
    API_V1_PREFIX: str = "/api/v1"
    PORT: int = 8000
    HOST: str = "0.0.0.0"  # nosec: B104

    # Security & Cryptography
    JWT_SECRET_KEY: str = Field(
        ...,
        validation_alias=AliasChoices("JWT_SECRET_KEY", "SECRET_KEY"),
        description="Cryptographic secret key for signing and validating JWT tokens",
    )
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(
        default=480,
        description="Access token expiration lifespan in minutes",
    )
    JWT_ALGORITHM: str = Field(
        default="HS256",
        validation_alias=AliasChoices("JWT_ALGORITHM", "ALGORITHM"),
        description="Algorithm for JWT signature",
    )

    # Database
    DATABASE_URL: str = Field(
        default="sqlite+aiosqlite:///./reconshield.db",
        description="Asynchronous database connection URI",
    )

    # CORS
    CORS_ORIGINS: Union[List[str], str] = Field(
        default=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:8080",
            "http://127.0.0.1:8080",
        ],
        validation_alias=AliasChoices("CORS_ORIGINS", "BACKEND_CORS_ORIGINS"),
        description="Allowed origins for cross-origin requests",
    )

    # Rate Limiting & Auditing
    RATE_LIMIT_PER_MINUTE: int = 120
    RATE_LIMIT_LOGIN_PER_MINUTE: int = 5
    RATE_LIMIT_REGISTER_PER_MINUTE: int = 5
    RATE_LIMIT_PASSWORD_CHANGE_PER_MINUTE: int = 5
    RATE_LIMIT_ASSESSMENT_CREATE_PER_MINUTE: int = 10
    RATE_LIMIT_ASSESSMENT_START_PER_MINUTE: int = 10
    MAX_REQUEST_SIZE_BYTES: int = 2 * 1024 * 1024  # 2MB
    AUDIT_LOG_ENABLED: bool = True

    # Assessment Quotas & Anti-Abuse Controls
    QUOTA_MAX_CONCURRENT_PER_USER: int = Field(
        default=2,
        description="Maximum concurrent active assessments per user",
    )
    QUOTA_MAX_CONCURRENT_GLOBAL: int = Field(
        default=10,
        description="Maximum concurrent active assessments across all users",
    )
    QUOTA_MAX_PER_DAY_PER_USER: int = Field(
        default=50,
        description="Maximum assessments created per user per 24 hours",
    )
    QUOTA_MIN_INTERVAL_SAME_TARGET_SECONDS: int = Field(
        default=60,
        description="Minimum interval between assessments of the same target in seconds",
    )
    ENGINE_MAX_DECOMPRESSED_SIZE_BYTES: int = Field(
        default=10 * 1024 * 1024,
        description="Maximum decompressed response body size in bytes to guard against decompression bombs (10MB)",
    )

    # Target Validation & SSRF Controls
    ALLOWED_TARGET_PORTS: Union[List[int], str] = Field(
        default=[80, 443, 8080, 8443],
        description="Allowed ports for assessment targets",
    )
    ALLOWED_LAB_SCOPES: Union[List[str], str] = Field(
        default=[],
        description="Explicitly authorized internal laboratory scopes (domains, subnets, or CIDRs)",
    )

    # Security Assessment Engine Controls
    ENGINE_KILL_SWITCH: bool = Field(
        default=False,
        description="Global emergency kill-switch to immediately abort all engine outbound network traffic",
    )
    ENGINE_EXTENDED_ENABLED: bool = Field(
        default=True,
        description="Enable extended lab checks (port discovery and banner inspection) for authorized lab environments",
    )
    ENGINE_EXTENDED_PORTS: Union[List[int], str] = Field(
        default=[
            21, 22, 23, 25, 53, 80, 110, 111, 135, 139,
            143, 443, 445, 993, 995, 1433, 1521, 2049, 3306, 3389,
            5432, 5900, 6379, 8000, 8080, 8443, 8888, 9200, 27017,
        ],
        description="Fixed port list for extended service discovery (~30 common service ports)",
    )
    ENGINE_USER_AGENT: str = Field(
        default="ReconShield/1.0 (+authorized-assessment)",
        description="Audited User-Agent string for engine requests",
    )
    ENGINE_MAX_REDIRECTS: int = Field(
        default=5,
        description="Maximum redirect hops to follow (each hop re-validated for scope and SSRF)",
    )
    ENGINE_CONNECT_TIMEOUT_SECONDS: float = Field(
        default=5.0,
        description="Outbound network client connection timeout in seconds",
    )
    ENGINE_READ_TIMEOUT_SECONDS: float = Field(
        default=10.0,
        description="Outbound network client read timeout in seconds",
    )
    ENGINE_MAX_RESPONSE_BYTES: int = Field(
        default=10 * 1024 * 1024,
        description="Maximum response body size in bytes (10MB)",
    )
    ENGINE_MAX_HEADER_BYTES: int = Field(
        default=64 * 1024,
        description="Maximum response header size in bytes (64KB)",
    )
    ENGINE_RATE_LIMIT_RPS: float = Field(
        default=5.0,
        description="Per-target requests per second cap",
    )
    ENGINE_JOB_CONCURRENCY: int = Field(
        default=5,
        description="Maximum concurrent outbound requests per assessment job",
    )
    ENGINE_GLOBAL_CONCURRENCY: int = Field(
        default=20,
        description="Maximum global concurrent outbound requests across all assessment jobs",
    )
    ENGINE_REQUEST_BUDGET_PER_JOB: int = Field(
        default=100,
        description="Maximum total outbound requests allowed per assessment job",
    )
    ENABLE_CERT_TRANSPARENCY_DISCOVERY: bool = Field(
        default=False,
        description="Optional passive subdomain discovery from Certificate Transparency (disabled by default)",
    )
    TARGET_VERIFICATION_TOKEN_TTL_DAYS: int = Field(
        default=30,
        description="Lifespan in days for target ownership verification token",
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            if v.startswith("[") and v.endswith("]"):
                try:
                    return json.loads(v)
                except (json.JSONDecodeError, TypeError, ValueError):
                    pass
            return [i.strip() for i in v.split(",") if i.strip()]
        elif isinstance(v, list):
            return v
        raise ValueError("Invalid CORS_ORIGINS configuration")

    @field_validator("ALLOWED_TARGET_PORTS", "ENGINE_EXTENDED_PORTS", mode="before")
    @classmethod
    def assemble_allowed_ports(cls, v: Union[str, List[int], List[str]]) -> List[int]:
        if isinstance(v, str):
            if v.startswith("[") and v.endswith("]"):
                try:
                    return [int(x) for x in json.loads(v)]
                except (json.JSONDecodeError, TypeError, ValueError):
                    pass
            return [int(i.strip()) for i in v.split(",") if i.strip()]
        elif isinstance(v, list):
            return [int(x) for x in v]
        raise ValueError("Invalid ALLOWED_TARGET_PORTS configuration")

    @field_validator("ALLOWED_LAB_SCOPES", mode="before")
    @classmethod
    def assemble_lab_scopes(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            if v.startswith("[") and v.endswith("]"):
                try:
                    return json.loads(v)
                except (json.JSONDecodeError, TypeError, ValueError):
                    pass
            return [i.strip() for i in v.split(",") if i.strip()]
        elif isinstance(v, list):
            return [str(x).strip() for x in v if str(x).strip()]
        raise ValueError("Invalid ALLOWED_LAB_SCOPES configuration")

    @model_validator(mode="after")
    def validate_security_controls(self) -> "Settings":
        if not self.JWT_SECRET_KEY or not self.JWT_SECRET_KEY.strip():
            raise ValueError("JWT_SECRET_KEY is required and cannot be empty")


        key = self.JWT_SECRET_KEY.strip()
        is_dev = self.APP_ENV.lower() in ("development", "dev", "test", "testing")

        if is_dev:
            if len(key) < 16:
                raise ValueError("JWT_SECRET_KEY must be at least 16 characters in development")
        else:
            if len(key) < 32:
                raise ValueError(
                    f"JWT_SECRET_KEY must be at least 32 characters in {self.APP_ENV} environment"
                )
            weak_indicators = [
                "secret",
                "password",
                "replace_in_prod",
                "change_me",
                "changeme",
                "placeholder",
                "<change_me",
                "default",
                "123456",
                "qwerty",
                "reconshield_capstone",
                "admin",
            ]
            key_lower = key.lower()
            if any(indicator in key_lower for indicator in weak_indicators):
                raise ValueError(
                    f"JWT_SECRET_KEY contains weak/insecure placeholder text in {self.APP_ENV} environment"
                )
            if len(set(key)) < 10:
                raise ValueError(
                    f"JWT_SECRET_KEY has insufficient character entropy in {self.APP_ENV} environment"
                )

            # Never allow wildcard * origin in production or staging environments
            origins = self.CORS_ORIGINS if isinstance(self.CORS_ORIGINS, list) else [self.CORS_ORIGINS]
            if "*" in origins or any(o.strip() == "*" for o in origins):
                raise ValueError(
                    f"Wildcard '*' in CORS_ORIGINS is strictly prohibited in {self.APP_ENV} environment"
                )

        return self

    # Backward-compatibility property aliases
    @property
    def ENVIRONMENT(self) -> str:
        return self.APP_ENV

    @property
    def SECRET_KEY(self) -> str:
        return self.JWT_SECRET_KEY

    @property
    def ALGORITHM(self) -> str:
        return self.JWT_ALGORITHM

    @property
    def BACKEND_CORS_ORIGINS(self) -> List[str]:
        if isinstance(self.CORS_ORIGINS, list):
            return self.CORS_ORIGINS
        return [self.CORS_ORIGINS]

    @property
    def DEBUG(self) -> bool:
        return self.APP_ENV.lower() in ("development", "dev") or self.LOG_LEVEL.upper() == "DEBUG"

    @property
    def sync_database_url(self) -> str:
        """Returns the synchronous equivalent database URL for Alembic or sync operations."""
        url = self.DATABASE_URL
        if url.startswith("sqlite+aiosqlite://"):
            return url.replace("sqlite+aiosqlite://", "sqlite://")
        if url.startswith("postgresql+asyncpg://"):
            return url.replace("postgresql+asyncpg://", "postgresql+psycopg://")
        return url


settings = Settings()  # type: ignore[call-arg]
