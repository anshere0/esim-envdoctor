"""Unit and integration tests for smoke verification, snapshots, reports, and doctor service."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

import pytest

from esim_envdoctor.cli import main
from esim_envdoctor.diagnostics.smoke_tests import (
    SmokeTestRunner,
    parse_ngspice_voltage,
    verify_ngspice_voltage,
)
from esim_envdoctor.domain.enums import (
    Compat,
    EvidenceLevel,
    Presence,
    Readiness,
    Severity,
)
from esim_envdoctor.domain.interfaces import ICommandRunner
from esim_envdoctor.domain.models import (
    CapabilityAssessment,
    CommandResult,
    DiagnosticFinding,
    EnvironmentSnapshot,
    SmokeResult,
    ToolDetection,
    VersionAssessment,
)
from esim_envdoctor.persistence.snapshots import (
    get_latest_snapshot,
    list_snapshots,
    redact,
    redact_data,
    save_snapshot,
    snapshot_to_dict,
)
from esim_envdoctor.services.doctor_service import DoctorService, _calculate_exit_code


class FakeCommandRunner(ICommandRunner):
    """Fake command runner configured with pre-recorded outputs."""

    def __init__(self, responses: dict[str, CommandResult] | None = None) -> None:
        self.responses: dict[str, CommandResult] = responses or {}
        self.calls: list[list[str]] = []

    def run(
        self,
        argv: list[str],
        timeout: float = 30.0,
        env: dict[str, str] | None = None,
        cwd: str | None = None,
    ) -> CommandResult:
        self.calls.append(argv)
        cmd_key = " ".join(argv)
        for pattern, res in self.responses.items():
            if pattern in cmd_key:
                return res
        return CommandResult(argv=argv, returncode=0, stdout="", stderr="", duration_s=0.01)


def test_ngspice_smoke_good_output():
    """Verify ngspice voltage parsing on real captured simulation output."""
    fixture_path = Path("tests/fixtures/behaviour/real_ngspice_batch_good_stdout.txt")
    stdout = fixture_path.read_text(encoding="utf-8")

    val = parse_ngspice_voltage(stdout)
    assert val is not None
    assert pytest.approx(5.0, rel=1e-6) == val

    passed, measured, err = verify_ngspice_voltage(stdout, expected=5.0, rel_tol=1e-6)
    assert passed is True
    assert measured == 5.0
    assert err is None


def test_ngspice_smoke_malformed_rc0_fails():
    """CRITICAL TEST: Malformed netlist exits 0 on ngspice-42 but must FAIL smoke check."""
    fixture_path = Path("tests/fixtures/behaviour/real_ngspice_batch_malformed_stdout_rc0.txt")
    stdout = fixture_path.read_text(encoding="utf-8")

    val = parse_ngspice_voltage(stdout)
    assert val is None

    passed, measured, err = verify_ngspice_voltage(stdout, expected=5.0)
    assert passed is False
    assert measured is None
    assert "Output did not contain" in err


def test_ghdl_and_verilator_fixtures():
    """Verify GHDL and Verilator captured output fixtures contain expected markers."""
    ghdl_out = Path("tests/fixtures/behaviour/real_ghdl_run_stdout.txt").read_text(encoding="utf-8")
    assert "ENVDOCTOR_OK" in ghdl_out

    verilator_err = Path("tests/fixtures/behaviour/real_verilator_lint_bad_stderr.txt").read_text(
        encoding="utf-8"
    )
    assert "%Error" in verilator_err


def test_smoke_runner_with_fakes():
    """Test SmokeTestRunner across tools using FakeCommandRunner."""
    good_cir = Path("tests/fixtures/behaviour/real_ngspice_batch_good_stdout.txt").read_text(
        encoding="utf-8"
    )
    fake_runner = FakeCommandRunner({
        "ngspice": CommandResult(
            argv=[], returncode=0, stdout=good_cir, stderr="", duration_s=0.02
        ),
        "-r": CommandResult(
            argv=[], returncode=0, stdout="report: ENVDOCTOR_OK", stderr="", duration_s=0.01
        ),
        "lint_ok.v": CommandResult(
            argv=[], returncode=0, stdout="", stderr="", duration_s=0.01
        ),
        "lint_bad.v": CommandResult(
            argv=[], returncode=1, stdout="", stderr="%Error: syntax error", duration_s=0.01
        ),
        "version": CommandResult(
            argv=[], returncode=0, stdout="kicad-cli 8.0.4", stderr="", duration_s=0.01
        ),
    })

    runner = SmokeTestRunner(command_runner=fake_runner)

    res_ng = runner.run_smoke_test("ngspice", "fake-ngspice")
    assert res_ng.passed is True
    assert res_ng.measured == 5.0

    res_ghdl = runner.run_smoke_test("ghdl", "fake-ghdl")
    assert res_ghdl.passed is True

    res_ver = runner.run_smoke_test("verilator", "fake-verilator")
    assert res_ver.passed is True

    res_kicad = runner.run_smoke_test("kicad", "fake-kicad-cli")
    assert res_kicad.passed is True

    import copy
    from dataclasses import asdict

    for res in (res_ng, res_ghdl, res_ver, res_kicad):
        assert isinstance(res.evidence, tuple)
        copy.deepcopy(res)
        asdict(res)


def test_path_redaction():
    """Verify user home and path redaction."""
    home = str(Path.home())
    sensitive_path = f"{home}/projects/circuit.cir"
    redacted = redact(sensitive_path)
    assert home not in redacted
    assert "~" in redacted

    nested = {"path": sensitive_path, "sub": [{"file": sensitive_path}]}
    redacted_dict = redact_data(nested)
    assert home not in redacted_dict["path"]
    assert home not in redacted_dict["sub"][0]["file"]


def test_snapshots_atomic_save_load_roundtrip():
    """Verify atomic snapshot persistence and full dataclass roundtrip."""
    with tempfile.TemporaryDirectory(prefix="envdoctor_snaps_") as tmp_dir:
        dir_path = Path(tmp_dir)
        snap = EnvironmentSnapshot(
            snapshot_version=1,
            generated_at="2026-11-20T10:00:00Z",
            tool_version="envdoctor 0.1.0",
            host={
                "os": "ubuntu",
                "os_release": "24.04",
                "arch": "x86_64",
                "install_source": "native",
            },
            esim_target_release="2.6",
            detections=(
                ToolDetection(tool_id="python", presence=Presence.FOUND, parsed_version="3.12.0"),
            ),
            assessments=(
                VersionAssessment(
                    tool_id="python", compat=Compat.UNVERIFIED, evidence_level=EvidenceLevel.NONE
                ),
            ),
            smoke_results=(
                SmokeResult(
                    tool_id="ngspice", test_id="voltage_divider", passed=True, measured=5.0
                ),
            ),
            capabilities=(
                CapabilityAssessment(
                    profile_id="core", readiness=Readiness.READY, satisfied=("python",)
                ),
            ),
            findings=(
                DiagnosticFinding(
                    id="COMPAT_UNVERIFIED:python",
                    severity=Severity.INFO,
                    title="Unverified",
                    description="No rules",
                ),
            ),
        )

        saved_file = save_snapshot(snap, snapshots_dir=dir_path)
        assert saved_file.is_file()

        snaps = list_snapshots(dir_path)
        assert len(snaps) == 1

        loaded = get_latest_snapshot(dir_path)
        assert loaded is not None
        assert loaded.snapshot_version == 1
        assert len(loaded.detections) == 1
        assert loaded.detections[0].tool_id == "python"
        assert loaded.capabilities[0].readiness == Readiness.READY


def test_doctor_service_exit_codes():
    """Verify calculation of exit codes: 0 (ready), 10 (degraded), 20 (blocked)."""
    snap_ready = EnvironmentSnapshot(
        capabilities=(CapabilityAssessment(profile_id="p1", readiness=Readiness.READY),)
    )
    assert _calculate_exit_code(snap_ready) == 0

    snap_deg = EnvironmentSnapshot(
        capabilities=(
            CapabilityAssessment(profile_id="p1", readiness=Readiness.READY),
            CapabilityAssessment(profile_id="p2", readiness=Readiness.DEGRADED),
        )
    )
    assert _calculate_exit_code(snap_deg) == 10

    snap_blocked = EnvironmentSnapshot(
        capabilities=(
            CapabilityAssessment(profile_id="p1", readiness=Readiness.READY),
            CapabilityAssessment(profile_id="p2", readiness=Readiness.BLOCKED),
        )
    )
    assert _calculate_exit_code(snap_blocked) == 20


def test_doctor_json_schema_keys():
    """Verify doctor --json contains all 10 keys from DATA_MODELS."""
    doc_service = DoctorService()
    snapshot, _ = doc_service.run_doctor(run_smoke=False, save_to_disk=False)
    data = snapshot_to_dict(snapshot)

    expected_keys = {
        "snapshot_version",
        "generated_at",
        "tool_version",
        "host",
        "esim_target_release",
        "detections",
        "assessments",
        "smoke_results",
        "capabilities",
        "findings",
    }
    assert expected_keys.issubset(data.keys())


def test_cli_doctor_and_smoke_dispatch(capsys):
    """Test CLI commands dispatch without errors."""
    rc = main(["doctor", "--profile", "core", "--no-redact"])
    captured = capsys.readouterr()
    assert rc in (0, 10, 20)
    assert "WORKFLOW CAPABILITIES" in captured.out or "core" in captured.out

    rc_smoke = main(["smoke"])
    captured_smoke = capsys.readouterr()
    assert rc_smoke in (0, 20)
    assert "TOOL" in captured_smoke.out


@pytest.mark.integration
def test_real_tools_smoke_integration():
    """Integration test running real tools on the host if installed."""
    runner = SmokeTestRunner()
    ngspice_exe = shutil.which("ngspice")
    if not ngspice_exe:
        pytest.skip("ngspice not installed on host")

    res = runner.run_smoke_test("ngspice", ngspice_exe)
    assert res.passed is True
    assert res.measured is not None
    assert pytest.approx(5.0, rel=1e-5) == res.measured


def test_smoke_runner_default_examples_dir_from_other_cwd(tmp_path, monkeypatch):
    """Verify SmokeTestRunner finds default examples/smoke from another cwd."""
    monkeypatch.chdir(tmp_path)
    runner = SmokeTestRunner()
    assert runner._examples_dir.is_dir()
    assert (runner._examples_dir / "voltage_divider.cir").is_file()

