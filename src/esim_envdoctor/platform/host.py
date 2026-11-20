"""Host operating system, architecture, and environment detection."""

from __future__ import annotations

import platform
import sys
from dataclasses import dataclass
from pathlib import Path

from esim_envdoctor.domain.enums import InstallSource


@dataclass(frozen=True)
class HostInfo:
    """Detected host system information."""

    os: str
    os_release: str
    arch: str
    python_version: str
    install_source: InstallSource

    def to_dict(self) -> dict[str, str]:
        """Convert host details to dictionary."""
        source_val = (
            self.install_source.value
            if isinstance(self.install_source, InstallSource)
            else str(self.install_source)
        )
        return {
            "os": self.os,
            "os_release": self.os_release,
            "arch": self.arch,
            "python_version": self.python_version,
            "install_source": source_val,
        }


def detect_os() -> str:
    """Return normalized OS name: 'linux', 'windows', 'macos', or 'unknown'."""
    system_name = platform.system().lower()
    if system_name.startswith("linux"):
        return "linux"
    if system_name.startswith("win"):
        return "windows"
    if system_name.startswith("darwin"):
        return "macos"
    return "unknown"


def _read_linux_release(os_release_path: str = "/etc/os-release") -> str:
    """Parse Linux distribution name and version from /etc/os-release."""
    path = Path(os_release_path)
    if not path.is_file():
        return platform.release()

    fields: dict[str, str] = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                fields[k.strip()] = v.strip().strip('"').strip("'")
    except OSError:
        return platform.release()

    pretty = fields.get("PRETTY_NAME")
    if pretty:
        return pretty

    name = fields.get("NAME", "Linux")
    version = fields.get("VERSION_ID", "")
    return f"{name} {version}".strip()


def detect_os_release(os_type: str, os_release_path: str = "/etc/os-release") -> str:
    """Detect OS release and distribution version."""
    if os_type == "linux":
        return _read_linux_release(os_release_path)
    if os_type == "windows":
        rel = platform.release()
        ver = platform.version()
        return f"Windows {rel} (build {ver})"
    if os_type == "macos":
        mac_ver = platform.mac_ver()[0]
        return f"macOS {mac_ver}" if mac_ver else "macOS"
    return platform.release() or "unknown"


def detect_install_source(
    config_source: str | None = None,
    flatpak_indicator: str = "/.flatpak-info",
    docker_indicator: str = "/.dockerenv",
) -> InstallSource:
    """Detect eSim installation source with config override support."""
    if config_source:
        try:
            return InstallSource(config_source.lower())
        except ValueError:
            return InstallSource.UNKNOWN

    if Path(flatpak_indicator).exists():
        return InstallSource.FLATPAK

    if Path(docker_indicator).exists():
        return InstallSource.DOCKER

    return InstallSource.UNKNOWN


def detect_host(
    config_install_source: str | None = None,
    os_release_path: str = "/etc/os-release",
) -> HostInfo:
    """Detect and return complete host system metadata."""
    os_type = detect_os()
    return HostInfo(
        os=os_type,
        os_release=detect_os_release(os_type, os_release_path),
        arch=platform.machine(),
        python_version=f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        install_source=detect_install_source(config_install_source),
    )
