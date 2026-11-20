"""Domain enumerations for eSim EnvDoctor."""

from enum import Enum


class Tier(str, Enum):
    """Tool criticality tier."""

    CRITICAL = "critical"
    IMPORTANT = "important"
    OPTIONAL = "optional"
    DEVELOPER = "developer"


class Presence(str, Enum):
    """Tool presence detection state."""

    FOUND = "FOUND"
    MISSING = "MISSING"
    BROKEN = "BROKEN"
    UNPARSEABLE = "UNPARSEABLE"


class Compat(str, Enum):
    """Tool compatibility verdict."""

    SUPPORTED = "SUPPORTED"
    UNSUPPORTED = "UNSUPPORTED"
    UNVERIFIED = "UNVERIFIED"


class EvidenceLevel(str, Enum):
    """Evidence confidence level."""

    DOCUMENTED = "documented"
    OBSERVED = "observed"
    REPORTED = "reported"
    NONE = "none"


class Readiness(str, Enum):
    """Workflow capability readiness verdict."""

    READY = "READY"
    DEGRADED = "DEGRADED"
    BLOCKED = "BLOCKED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class Severity(str, Enum):
    """Diagnostic finding severity."""

    CRITICAL = "CRITICAL"
    WARNING = "WARNING"
    INFO = "INFO"


class InstallSource(str, Enum):
    """Installation source of eSim."""

    NATIVE = "native"
    FLATPAK = "flatpak"
    DOCKER = "docker"
    UNKNOWN = "unknown"


class OpState(str, Enum):
    """State of an installation or upgrade operation."""

    CREATED = "CREATED"
    PREFLIGHT = "PREFLIGHT"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    RUNNING = "RUNNING"
    VERIFYING = "VERIFYING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    PARTIAL = "PARTIAL"
    CANCELLED = "CANCELLED"
    REFUSED = "REFUSED"
    NO_OP = "NO_OP"
