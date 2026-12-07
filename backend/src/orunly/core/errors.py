"""Typed domain exceptions mapped to unified i18n-friendly API errors."""

from typing import Any


class OrunlyError(Exception):
    """Base application exception."""

    def __init__(
        self,
        code: str,
        message_key: str,
        status_code: int = 500,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message_key)
        self.code = code
        self.message_key = message_key
        self.status_code = status_code
        self.details = details or {}


class RegionNotFoundError(OrunlyError):
    def __init__(self, region_id: str) -> None:
        super().__init__(
            code="REGION_NOT_FOUND",
            message_key="errors.region_not_found",
            status_code=404,
            details={"region_id": region_id},
        )


class InvalidComparisonError(OrunlyError):
    def __init__(self, min_count: int, max_count: int, received: int) -> None:
        super().__init__(
            code="INVALID_COMPARISON",
            message_key="errors.invalid_comparison",
            status_code=400,
            details={"min": min_count, "max": max_count, "received": received},
        )


class DataSourceError(OrunlyError):
    def __init__(self, source_id: str, reason: str) -> None:
        super().__init__(
            code="DATA_SOURCE_ERROR",
            message_key="errors.data_source_error",
            status_code=502,
            details={"source_id": source_id, "reason": reason},
        )
