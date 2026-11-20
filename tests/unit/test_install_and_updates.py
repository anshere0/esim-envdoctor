"""Unit tests for installation planning, state machine, verification, and audit logging."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from esim_envdoctor.cli import main
from esim_envdoctor.domain.enums import OpState, Presence, Tier
from esim_envdoctor.domain.models import (
    CommandResult,
    InstallPlan,
    SmokeResult,
    ToolDetection,
    ToolSpec,
)
from esim_envdoctor.installers.adapters.apt import AptAdapter
from esim_envdoctor.installers.executor import InstallationExecutor
from esim_envdoctor.installers.planner import InstallationPlanner
from esim_envdoctor.installers.verifier import EnvironmentVerifier
from esim_envdoctor.persistence.action_log import ActionLogger, LockError, OperationLock
from esim_envdoctor.platform.host import HostInfo
from esim_envdoctor.services.install_service import InstallService


class FakeAdapter:
    """Mock package manager adapter."""

    def __init__(
        self,
        policies: dict[str, tuple[str | None, str | None]] | None = None,
        is_root: bool = False,
        is_available: bool = True,
    ) -> None:
        self.policies = policies or {}
        self._is_root = is_root
        self._is_available = is_available

    def is_available(self) -> bool:
        return self._is_available

    def is_root(self) -> bool:
        return self._is_root

    def get_package_policy(self, package_name: str) -> tuple[str | None, str | None]:
        return self.policies.get(package_name, (None, None))

    def build_install_command(self, package_name: str, elevate: bool = False) -> list[str]:
        cmd = ["apt-get", "install", "-y", package_name]
        return ["sudo"] + cmd if elevate and not self._is_root else cmd

    def build_upgrade_command(self, package_name: str, elevate: bool = False) -> list[str]:
        cmd = ["apt-get", "install", "--only-upgrade", "-y", package_name]
        return ["sudo"] + cmd if elevate and not self._is_root else cmd


class FakeRunner:
    """Mock command runner simulating external executions."""

    def __init__(self, responses: dict[tuple[str, ...], CommandResult] | None = None) -> None:
        self.responses = responses or {}
        self.calls: list[list[str]] = []

    def run(
        self,
        cmd: list[str],
        timeout: float = 10.0,
        env: dict[str, str] | None = None,
        cwd: str | Path | None = None,
    ) -> CommandResult:
        self.calls.append(cmd)
        key = tuple(cmd)
        if key in self.responses:
            return self.responses[key]
        return CommandResult(
            argv=list(cmd),
            returncode=0,
            stdout="Operation succeeded\n",
            stderr="",
            duration_s=0.05,
        )


def _make_dummy_tool(
    tool_id: str = "ngspice",
    apt_package: str | None = "ngspice",
    auto_install_allowed: bool = True,
    smoke_test: str | None = "ngspice_voltage_divider",
) -> ToolSpec:
    return ToolSpec(
        id=tool_id,
        name=tool_id.capitalize(),
        tier=Tier.CRITICAL,
        role="simulation",
        executables={"linux": [tool_id], "windows": [f"{tool_id}.exe"]},
        version_args=["--version"],
        version_regex=r"(\d+(?:\.\d+)*)",
        apt_package=apt_package,
        auto_install_allowed=auto_install_allowed,
        smoke_test=smoke_test,
    )


def _make_dummy_host(os_name: str = "linux", release: str = "24.04") -> HostInfo:
    return HostInfo(
        os=os_name,
        os_release=release,
        arch="x86_64",
        python_version="3.12.3",
        install_source="native",
    )


def test_apt_adapter_parse_policy():
    """Verify parsing of apt-cache policy outputs."""
    runner = FakeRunner({
        ("apt-cache", "policy", "ngspice"): CommandResult(
            argv=["apt-cache", "policy", "ngspice"],
            returncode=0,
            stdout="ngspice:\n  Installed: 42+ds-3build1\n  Candidate: 42+ds-3build1\n",
            stderr="",
            duration_s=0.01,
        ),
        ("apt-cache", "policy", "ghdl"): CommandResult(
            argv=["apt-cache", "policy", "ghdl"],
            returncode=0,
            stdout="ghdl:\n  Installed: (none)\n  Candidate: 4.1.0\n",
            stderr="",
            duration_s=0.01,
        ),
        ("apt-cache", "policy", "unavailable"): CommandResult(
            argv=["apt-cache", "policy", "unavailable"],
            returncode=0,
            stdout="unavailable:\n  Installed: (none)\n  Candidate: (none)\n",
            stderr="",
            duration_s=0.01,
        ),
    })

    adapter = AptAdapter(command_runner=runner)
    assert adapter.get_package_policy("ngspice") == ("42+ds-3build1", "42+ds-3build1")
    assert adapter.get_package_policy("ghdl") == (None, "4.1.0")
    assert adapter.get_package_policy("unavailable") == (None, None)
    assert adapter.validate_package_name("ngspice-doc") is True
    assert adapter.validate_package_name("bad;rm -rf") is False


def test_planner_refused_on_non_linux(tmp_path: Path):
    """Ensure automated installation is refused on non-Linux platforms."""
    host = _make_dummy_host(os_name="windows", release="11")
    tool = _make_dummy_tool("ngspice")
    adapter = FakeAdapter({"ngspice": (None, "42")})
    scanner = MagicMock()

    planner = InstallationPlanner([tool], adapter, scanner, host)
    plan = planner.create_plan("install", "ngspice")
    assert plan.status == "REFUSED"
    assert "Windows is detect-only" in (plan.refusal_reason or "")


def test_planner_refused_when_auto_install_disabled():
    """Ensure tools like KiCad or OpenModelica refuse auto-installation."""
    host = _make_dummy_host(os_name="linux", release="24.04")
    kicad = _make_dummy_tool("kicad", apt_package="kicad", auto_install_allowed=False)
    adapter = FakeAdapter({"kicad": (None, "8.0")})
    scanner = MagicMock()

    planner = InstallationPlanner([kicad], adapter, scanner, host)
    plan = planner.create_plan("install", "kicad")
    assert plan.status == "REFUSED"
    assert "auto_install_allowed=false" in (plan.refusal_reason or "")


def test_planner_refused_when_candidate_is_none():
    """Ensure planning refuses when apt package has candidate (none)."""
    host = _make_dummy_host(os_name="linux", release="24.04")
    tool = _make_dummy_tool("ngspice")
    adapter = FakeAdapter({"ngspice": (None, None)})
    scanner = MagicMock()

    planner = InstallationPlanner([tool], adapter, scanner, host)
    plan = planner.create_plan("install", "ngspice")
    assert plan.status == "REFUSED"
    assert "is (none)" in (plan.refusal_reason or "")


def test_planner_no_op_when_already_satisfied():
    """Ensure install plan returns NO_OP if tool already exists unless forced."""
    host = _make_dummy_host(os_name="linux", release="24.04")
    tool = _make_dummy_tool("ngspice")
    adapter = FakeAdapter({"ngspice": ("42", "42")})

    scanner = MagicMock()
    scanner.scan_tool.return_value = ToolDetection(
        tool_id="ngspice",
        presence=Presence.FOUND,
        executable_path="/usr/bin/ngspice",
        candidates=("/usr/bin/ngspice",),
        raw_version_output="ngspice-42",
        parsed_version="42",
        source="path",
        error=None,
        checked_at="2026-11-20T10:00:00Z",
    )

    planner = InstallationPlanner([tool], adapter, scanner, host)
    plan_noop = planner.create_plan("install", "ngspice", force=False)
    assert plan_noop.status == "NO_OP"

    plan_force = planner.create_plan("install", "ngspice", force=True)
    assert plan_force.status == "READY"


def test_executor_succeeded_lifecycle(tmp_path: Path):
    """Test full execution lifecycle reaching SUCCEEDED state."""
    tool = _make_dummy_tool("ngspice")
    plan = InstallPlan(
        plan_id="p-123",
        action="install",
        tool_id="ngspice",
        package="ngspice",
        commands=(("apt-get", "install", "-y", "ngspice"),),
        status="READY",
    )

    runner = FakeRunner()
    verifier = MagicMock()
    verifier.verify.return_value = (True, {"verified": True})
    logger = ActionLogger(log_path=tmp_path / "actions.jsonl")

    executor = InstallationExecutor(runner, verifier, logger=logger, tool_specs={"ngspice": tool})
    res = executor.execute(plan)

    assert res.final_state == OpState.SUCCEEDED
    state_names = [t["state"] for t in res.transitions]
    assert state_names == [
        OpState.CREATED.value,
        OpState.PREFLIGHT.value,
        OpState.AWAITING_APPROVAL.value,
        OpState.RUNNING.value,
        OpState.VERIFYING.value,
        OpState.SUCCEEDED.value,
    ]


def test_executor_partial_state_when_verification_fails(tmp_path: Path):
    """Ensure command success with verification failure results in PARTIAL state."""
    tool = _make_dummy_tool("ngspice")
    plan = InstallPlan(
        plan_id="p-456",
        action="install",
        tool_id="ngspice",
        package="ngspice",
        commands=(("apt-get", "install", "-y", "ngspice"),),
        status="READY",
    )

    runner = FakeRunner()
    verifier = MagicMock()
    verifier.verify.return_value = (False, {"error": "Smoke test failed post-install"})
    logger = ActionLogger(log_path=tmp_path / "actions.jsonl")

    executor = InstallationExecutor(runner, verifier, logger=logger, tool_specs={"ngspice": tool})
    res = executor.execute(plan)

    assert res.final_state == OpState.PARTIAL
    assert "post-verification failed" in res.summary


def test_executor_failed_when_command_fails(tmp_path: Path):
    """Ensure command returncode non-zero results in FAILED state."""
    tool = _make_dummy_tool("ngspice")
    plan = InstallPlan(
        plan_id="p-789",
        action="install",
        tool_id="ngspice",
        package="ngspice",
        commands=(("apt-get", "install", "-y", "ngspice"),),
        status="READY",
    )

    runner = FakeRunner({
        ("apt-get", "install", "-y", "ngspice"): CommandResult(
            argv=["apt-get", "install", "-y", "ngspice"],
            returncode=100,
            stdout="",
            stderr="E: Unable to locate package",
            duration_s=0.1,
        )
    })
    verifier = MagicMock()
    logger = ActionLogger(log_path=tmp_path / "actions.jsonl")

    executor = InstallationExecutor(runner, verifier, logger=logger, tool_specs={"ngspice": tool})
    res = executor.execute(plan)

    assert res.final_state == OpState.FAILED
    assert verifier.verify.called is False


def test_executor_cancelled_on_interrupt(tmp_path: Path):
    """Ensure KeyboardInterrupt transitions state to CANCELLED."""
    tool = _make_dummy_tool("ngspice")
    plan = InstallPlan(
        plan_id="p-cancel",
        action="install",
        tool_id="ngspice",
        package="ngspice",
        commands=(("apt-get", "install", "-y", "ngspice"),),
        status="READY",
    )

    runner = MagicMock()
    runner.run.side_effect = KeyboardInterrupt()
    verifier = MagicMock()
    logger = ActionLogger(log_path=tmp_path / "actions.jsonl")

    executor = InstallationExecutor(runner, verifier, logger=logger, tool_specs={"ngspice": tool})
    res = executor.execute(plan)

    assert res.final_state == OpState.CANCELLED
    assert "cancelled" in res.summary.lower()


def test_operation_lock_prevents_concurrency(tmp_path: Path):
    """Ensure lock prevents second concurrent operation."""
    lock_file = tmp_path / "test.lock"

    with OperationLock(lock_path=lock_file):
        assert lock_file.is_file()
        with pytest.raises(LockError), OperationLock(lock_path=lock_file):
            pass

    assert not lock_file.is_file()


def test_action_logger_flushes_and_retrieves_history(tmp_path: Path):
    """Ensure append-only action log flushes per line and retrieves records."""
    log_file = tmp_path / "actions.jsonl"
    logger = ActionLogger(log_path=log_file)

    logger.log_event("custom_event_1", {"key": "val1"})
    logger.log_event("custom_event_2", {"key": "val2"})

    history = logger.get_history(limit=1)
    assert len(history) == 1
    assert history[0]["event"] == "custom_event_2"

    full_history = logger.get_history()
    assert len(full_history) == 2


def test_verifier_rescan_and_smoke():
    """Verify EnvironmentVerifier executes rescan and smoke test."""
    scanner = MagicMock()
    smoke_runner = MagicMock()
    tool = _make_dummy_tool("ngspice")

    scanner.scan_tool.return_value = ToolDetection(
        tool_id="ngspice",
        presence=Presence.FOUND,
        executable_path="/usr/bin/ngspice",
        candidates=("/usr/bin/ngspice",),
        raw_version_output="ngspice-42",
        parsed_version="42",
        source="path",
        error=None,
        checked_at="2026-11-20T10:00:00Z",
    )
    smoke_runner.run_smoke_test.return_value = SmokeResult(
        tool_id="ngspice",
        test_id="voltage_divider",
        passed=True,
        duration_s=0.05,
    )

    verifier = EnvironmentVerifier(scanner, smoke_runner)
    ok, details = verifier.verify(tool)
    assert ok is True
    assert details["detection"].presence == Presence.FOUND
    assert details["smoke"].passed is True


def test_cli_install_subcommands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    """Test CLI dispatch for check-updates, plan, install, and history."""
    host = _make_dummy_host(os_name="linux", release="24.04")
    tool = _make_dummy_tool("ngspice")
    adapter = FakeAdapter({"ngspice": (None, "42")})
    runner = FakeRunner()

    scanner = MagicMock()
    scanner.scan_tool.return_value = ToolDetection(
        tool_id="ngspice",
        presence=Presence.MISSING,
        executable_path=None,
        candidates=(),
        raw_version_output=None,
        parsed_version=None,
        source="path",
        error=None,
        checked_at="2026-11-20T10:00:00Z",
    )

    smoke_runner = MagicMock()
    smoke_runner.run_smoke_test.return_value = SmokeResult(
        tool_id="ngspice",
        test_id="voltage_divider",
        passed=True,
        duration_s=0.01,
    )

    logger = ActionLogger(log_path=tmp_path / "actions.jsonl")

    svc = InstallService(
        command_runner=runner,
        adapter=adapter,
        scanner=scanner,
        smoke_runner=smoke_runner,
        logger=logger,
        host=host,
    )
    monkeypatch.setattr("esim_envdoctor.cli.InstallService", lambda: svc)

    # 1. check-updates
    rc = main(["check-updates", "--json"])
    assert rc == 0
    out = capsys.readouterr().out
    data = json.loads(out)
    assert any(item["tool_id"] == "ngspice" for item in data)

    # 2. plan
    rc = main(["plan", "install", "ngspice", "--json"])
    assert rc == 0
    plan_data = json.loads(capsys.readouterr().out)
    assert plan_data["status"] == "READY"
    assert plan_data["package"] == "ngspice"

    # 3. install with --yes
    def mock_found_scan(t):
        return ToolDetection(
            tool_id="ngspice",
            presence=Presence.FOUND,
            executable_path="/usr/bin/ngspice",
            candidates=("/usr/bin/ngspice",),
            raw_version_output="ngspice-42",
            parsed_version="42",
            source="path",
            error=None,
            checked_at="2026-11-20T10:00:00Z",
        )

    scanner.scan_tool.side_effect = [
        scanner.scan_tool.return_value,  # for plan
        mock_found_scan(tool),           # for verify
    ]

    rc = main(["install", "ngspice", "--yes"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "SUCCEEDED" in out

    # 4. history
    rc = main(["history"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "plan_created" in out or "state_transition" in out
