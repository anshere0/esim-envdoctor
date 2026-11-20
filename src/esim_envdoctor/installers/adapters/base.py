"""Abstract base package manager adapter protocol."""

from __future__ import annotations

from typing import Protocol


class IPackageManagerAdapter(Protocol):
    """Protocol for system package manager interactions."""

    def is_available(self) -> bool:
        """Check if package manager binary is available on host."""
        ...

    def is_root(self) -> bool:
        """Check if current process has root / administrative privileges."""
        ...

    def get_package_policy(self, package_name: str) -> tuple[str | None, str | None]:
        """Query installed and candidate versions for package.

        Returns (installed_version, candidate_version).
        None means not installed or candidate is (none).
        """
        ...

    def build_install_command(self, package_name: str, elevate: bool = False) -> list[str]:
        """Construct command arguments to install a package."""
        ...

    def build_upgrade_command(self, package_name: str, elevate: bool = False) -> list[str]:
        """Construct command arguments to upgrade a package."""
        ...
