"""Domain-specific exceptions for eSim EnvDoctor."""

from __future__ import annotations


class EnvDoctorError(Exception):
    """Base exception for all eSim EnvDoctor errors."""


class CatalogError(EnvDoctorError):
    """Base exception for tool catalog issues."""


class CatalogNotFoundError(CatalogError):
    """Raised when tool catalog configuration file cannot be found."""


class CatalogValidationError(CatalogError):
    """Raised when tool catalog configuration is invalid."""


class ToolNotFoundError(EnvDoctorError):
    """Raised when a specified tool ID is not recognized."""


class ExecutionError(EnvDoctorError):
    """Base exception for process execution failures."""


class CommandTimeoutError(ExecutionError):
    """Raised when a command exceeds its allotted timeout."""


class ConfigurationError(EnvDoctorError):
    """Raised when user configuration cannot be read, validated, or written."""


class VerificationError(EnvDoctorError):
    """Raised when post-action environment verification fails."""


class CompatibilityError(EnvDoctorError):
    """Raised when evaluating compatibility rules encounters an error."""
