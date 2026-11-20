"""Unit tests for executable finder and CWD isolation."""

import os

from esim_envdoctor.discovery.executable_finder import (
    find_executables,
    get_safe_path_entries,
)
from esim_envdoctor.domain.enums import Tier
from esim_envdoctor.domain.models import ToolSpec


def test_get_safe_path_entries_excludes_cwd(tmp_path):
    """Verify get_safe_path_entries strips CWD, '.', and non-directories."""
    dir_a = tmp_path / "bin_a"
    dir_b = tmp_path / "bin_b"
    dir_a.mkdir()
    dir_b.mkdir()

    cwd = os.getcwd()
    raw_path = f".{os.pathsep}{dir_a}{os.pathsep}{cwd}{os.pathsep}{dir_b}{os.pathsep}"

    safe_entries = get_safe_path_entries(raw_path)
    assert str(dir_a.resolve()) in safe_entries
    assert str(dir_b.resolve()) in safe_entries
    assert "." not in safe_entries
    assert os.path.abspath(cwd) not in safe_entries


def test_find_executables_config_override_priority(tmp_path):
    """Verify config override takes precedence over PATH."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    path_exe = bin_dir / "mytool"
    path_exe.write_text("#!/bin/sh\n")
    path_exe.chmod(0o755)

    override_dir = tmp_path / "custom"
    override_dir.mkdir()
    override_exe = override_dir / "mytool_custom"
    override_exe.write_text("#!/bin/sh\n")
    override_exe.chmod(0o755)

    tool = ToolSpec(
        id="mytool",
        name="My Tool",
        tier=Tier.CRITICAL,
        role="Testing",
        executables={"linux": ["mytool"], "windows": ["mytool.exe"]},
        version_args=["--version"],
        version_regex=r"(\d+\.\d+)",
    )

    candidates = find_executables(
        tool=tool,
        host_os="linux",
        config_override_path=str(override_exe),
        path_env=str(bin_dir),
    )

    assert len(candidates) >= 1
    assert candidates[0].path == str(override_exe.resolve())
    assert candidates[0].source == "config"


def test_find_executables_returns_all_candidates(tmp_path):
    """Verify all valid candidates across PATH are returned in order."""
    dir1 = tmp_path / "path1"
    dir2 = tmp_path / "path2"
    dir1.mkdir()
    dir2.mkdir()

    exe1 = dir1 / "ngspice"
    exe2 = dir2 / "ngspice"
    exe1.write_text("#!/bin/sh\n")
    exe2.write_text("#!/bin/sh\n")
    exe1.chmod(0o755)
    exe2.chmod(0o755)

    tool = ToolSpec(
        id="ngspice",
        name="Ngspice",
        tier=Tier.CRITICAL,
        role="Simulation",
        executables={"linux": ["ngspice"]},
        version_args=["--version"],
        version_regex=r"(\d+)",
    )

    fake_path = f"{dir1}{os.pathsep}{dir2}"
    candidates = find_executables(tool=tool, host_os="linux", path_env=fake_path)

    paths = [c.path for c in candidates]
    assert str(exe1.resolve()) in paths
    assert str(exe2.resolve()) in paths
    assert candidates[0].path == str(exe1.resolve())
