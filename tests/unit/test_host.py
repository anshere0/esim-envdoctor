"""Unit tests for host platform and environment detection."""

from esim_envdoctor.domain.enums import InstallSource
from esim_envdoctor.platform.host import (
    _read_linux_release,
    detect_host,
    detect_install_source,
    detect_os,
)


def test_detect_os_returns_valid_string():
    """Verify detect_os returns one of the supported names."""
    os_name = detect_os()
    assert os_name in {"linux", "windows", "macos", "unknown"}


def test_read_linux_release_from_mock_file(tmp_path):
    """Verify /etc/os-release parsing extracts PRETTY_NAME or NAME+VERSION."""
    release_file = tmp_path / "os-release"
    content = (
        'NAME="Ubuntu"\n'
        'VERSION="24.04 LTS (Noble Numbat)"\n'
        'ID=ubuntu\n'
        'PRETTY_NAME="Ubuntu 24.04 LTS"\n'
    )
    release_file.write_text(content)
    result = _read_linux_release(str(release_file))
    assert result == "Ubuntu 24.04 LTS"


def test_detect_install_source_overrides_and_indicators(tmp_path):
    """Verify install source resolution logic."""
    assert detect_install_source("flatpak") == InstallSource.FLATPAK
    assert detect_install_source("docker") == InstallSource.DOCKER
    assert detect_install_source("invalid_str") == InstallSource.UNKNOWN

    flatpak_file = tmp_path / ".flatpak-info"
    flatpak_file.touch()
    assert detect_install_source(flatpak_indicator=str(flatpak_file)) == InstallSource.FLATPAK

    docker_file = tmp_path / ".dockerenv"
    docker_file.touch()
    assert (
        detect_install_source(
            flatpak_indicator=str(tmp_path / "non_existent"),
            docker_indicator=str(docker_file),
        )
        == InstallSource.DOCKER
    )


def test_detect_host_returns_populated_host_info():
    """Verify detect_host returns complete populated HostInfo."""
    host = detect_host()
    assert host.os in {"linux", "windows", "macos", "unknown"}
    assert host.arch != ""
    assert host.python_version != ""
    assert isinstance(host.install_source, InstallSource)
