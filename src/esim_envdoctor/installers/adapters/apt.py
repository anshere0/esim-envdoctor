"""APT package manager adapter for Debian/Ubuntu."""

from __future__ import annotations

import os
import re
import shutil

from esim_envdoctor.domain.interfaces import ICommandRunner
from esim_envdoctor.execution.command_runner import CommandRunner

# Allowlist regex: standard Debian package names
PKG_NAME_REGEX = re.compile(r"^[a-z0-9][a-z0-9+.-]*$")


class AptAdapter:
    """APT implementation of IPackageManagerAdapter."""

    def __init__(self, command_runner: ICommandRunner | None = None) -> None:
        self._runner = command_runner or CommandRunner()

    def is_available(self) -> bool:
        """Check if apt-get and apt-cache exist in PATH."""
        return shutil.which("apt-get") is not None and shutil.which("apt-cache") is not None

    def is_root(self) -> bool:
        """Check if current process runs as root (euid == 0)."""
        if hasattr(os, "geteuid"):
            return os.geteuid() == 0
        return False

    def validate_package_name(self, package_name: str) -> bool:
        """Verify package name matches safe Debian package regex."""
        return bool(PKG_NAME_REGEX.match(package_name))

    def get_package_policy(self, package_name: str) -> tuple[str | None, str | None]:
        """Query installed and candidate versions using apt-cache policy."""
        if not self.validate_package_name(package_name):
            return (None, None)

        res = self._runner.run(["apt-cache", "policy", package_name], timeout=15.0)
        if res.returncode != 0 or not res.stdout:
            return (None, None)

        installed: str | None = None
        candidate: str | None = None

        for raw_line in res.stdout.splitlines():
            line = raw_line.strip()
            if line.startswith("Installed:"):
                val = line.split(":", 1)[1].strip()
                if val and val != "(none)":
                    installed = val
            elif line.startswith("Candidate:"):
                val = line.split(":", 1)[1].strip()
                if val and val != "(none)":
                    candidate = val

        return (installed, candidate)

    def build_install_command(self, package_name: str, elevate: bool = False) -> list[str]:
        """Build argument list for apt-get install."""
        if not self.validate_package_name(package_name):
            raise ValueError(f"Invalid package name: {package_name}")

        cmd = ["apt-get", "install", "-y", package_name]
        if elevate and not self.is_root():
            return ["sudo"] + cmd
        return cmd

    def build_upgrade_command(self, package_name: str, elevate: bool = False) -> list[str]:
        """Build argument list for apt-get install --only-upgrade."""
        if not self.validate_package_name(package_name):
            raise ValueError(f"Invalid package name: {package_name}")

        cmd = ["apt-get", "install", "--only-upgrade", "-y", package_name]
        if elevate and not self.is_root():
            return ["sudo"] + cmd
        return cmd
