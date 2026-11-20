"""Unit tests for tool scanner with fake CommandRunner."""

from __future__ import annotations

import pytest

from esim_envdoctor.discovery.scanner import ToolScanner
from esim_envdoctor.domain.enums import Presence, Tier
from esim_envdoctor.domain.models import CommandResult, ToolSpec


class FakeCommandRunner:
    """Mock process runner returning predetermined CommandResult responses."""

    def __init__(self, responses: dict[str, CommandResult] | None = None) -> None:
        self.responses: dict[str, CommandResult] = responses or {}
        self.called_commands: list[list[str]] = []

    def run(
        self,
        argv: list[str],
        timeout: float = 30.0,
        cwd: str | None = None,
        env: dict[str, str] | None = None,
    ) -> CommandResult:
        self.called_commands.append(argv)
        cmd_key = argv[0] if argv else ""
        if cmd_key in self.responses:
            return self.responses[cmd_key]
        return CommandResult(
            argv=argv,
            returncode=0,
            stdout="Fake Tool version 1.2.3\n",
            stderr="",
            duration_s=0.05,
            timed_out=False,
            error=None,
        )


@pytest.fixture
def sample_tool():
    """Create a sample ToolSpec for tests."""
    return ToolSpec(
        id="sample_tool",
        name="Sample Tool",
        tier=Tier.CRITICAL,
        role="Testing",
        executables={"linux": ["sample_tool"], "windows": ["sample_tool.exe"]},
        version_args=["--version"],
        version_regex=r"version\s+(\d+\.\d+\.\d+)",
    )


def test_scanner_found_state(tmp_path, sample_tool):
    """Verify tool is detected as FOUND when executable exists and version parses."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    exe = bin_dir / "sample_tool"
    exe.write_text("#!/bin/sh\n")
    exe.chmod(0o755)

    runner = FakeCommandRunner({
        str(exe.resolve()): CommandResult(
            argv=[str(exe.resolve()), "--version"],
            returncode=0,
            stdout="sample_tool version 2.4.0 (build)\n",
            stderr="",
            duration_s=0.01,
            timed_out=False,
        )
    })

    scanner = ToolScanner(
        command_runner=runner,
        host_os="linux",
        path_env=str(bin_dir),
    )

    detection = scanner.scan_tool(sample_tool)
    assert detection.presence == Presence.FOUND
    assert detection.parsed_version == "2.4.0"
    assert detection.executable_path == str(exe.resolve())
    assert detection.error is None


def test_scanner_missing_state(sample_tool):
    """Verify tool is detected as MISSING when not in PATH."""
    runner = FakeCommandRunner()
    scanner = ToolScanner(
        command_runner=runner,
        host_os="linux",
        path_env="/empty/directory/path/xyz",
    )

    detection = scanner.scan_tool(sample_tool)
    assert detection.presence == Presence.MISSING
    assert detection.executable_path is None
    assert detection.parsed_version is None


def test_scanner_broken_timeout_state(tmp_path, sample_tool):
    """Verify tool is detected as BROKEN when version probe times out."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    exe = bin_dir / "sample_tool"
    exe.write_text("#!/bin/sh\n")
    exe.chmod(0o755)

    runner = FakeCommandRunner({
        str(exe.resolve()): CommandResult(
            argv=[str(exe.resolve()), "--version"],
            returncode=None,
            stdout="",
            stderr="",
            duration_s=10.0,
            timed_out=True,
            error="Command timed out after 10.0 seconds",
        )
    })

    scanner = ToolScanner(command_runner=runner, host_os="linux", path_env=str(bin_dir))
    detection = scanner.scan_tool(sample_tool)
    assert detection.presence == Presence.BROKEN
    assert "timed out" in (detection.error or "").lower()


def test_scanner_unparseable_state(tmp_path, sample_tool):
    """Verify tool is detected as UNPARSEABLE when output doesn't match regex."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    exe = bin_dir / "sample_tool"
    exe.write_text("#!/bin/sh\n")
    exe.chmod(0o755)

    runner = FakeCommandRunner({
        str(exe.resolve()): CommandResult(
            argv=[str(exe.resolve()), "--version"],
            returncode=0,
            stdout="Unrelated gibberish banner with no numbers\n",
            stderr="",
            duration_s=0.01,
            timed_out=False,
        )
    })

    scanner = ToolScanner(command_runner=runner, host_os="linux", path_env=str(bin_dir))
    detection = scanner.scan_tool(sample_tool)
    assert detection.presence == Presence.UNPARSEABLE
    assert detection.parsed_version is None
    assert detection.presence != Presence.MISSING
