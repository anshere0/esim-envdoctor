"""Functional simulation smoke tests with negative controls."""

from __future__ import annotations

import math
import re
import shutil
import tempfile
import time
from pathlib import Path

from esim_envdoctor.domain.interfaces import ICommandRunner
from esim_envdoctor.domain.models import CommandResult, SmokeResult
from esim_envdoctor.execution.command_runner import CommandRunner

_NGSPICE_VOUT_REGEX = re.compile(r"v\(out\)\s*=\s*([-+0-9.eE]+)", re.IGNORECASE)


def parse_ngspice_voltage(stdout: str) -> float | None:
    """Parse v(out) value from ngspice print output."""
    match = _NGSPICE_VOUT_REGEX.search(stdout)
    if not match:
        return None
    try:
        return float(match.group(1))
    except ValueError:
        return None


def verify_ngspice_voltage(
    stdout: str,
    expected: float = 5.0,
    rel_tol: float = 1e-6,
) -> tuple[bool, float | None, str | None]:
    """Verify ngspice voltage divider output against expected value."""
    measured = parse_ngspice_voltage(stdout)
    if measured is None:
        return False, None, "Output did not contain 'v(out) = <value>' line."

    if not math.isclose(measured, expected, rel_tol=rel_tol):
        return (
            False,
            measured,
            f"Measured voltage {measured} V outside tolerance of {expected} V.",
        )

    return True, measured, None


def _find_default_examples_dir() -> Path:
    """Resolve default path to examples/smoke."""
    cwd_path = Path.cwd() / "examples" / "smoke"
    if cwd_path.is_dir():
        return cwd_path

    module_root = Path(__file__).resolve().parent.parent.parent.parent
    repo_path = module_root / "examples" / "smoke"
    if repo_path.is_dir():
        return repo_path

    return cwd_path


class SmokeTestRunner:
    """Executes functional simulator smoke tests in isolated temporary directories."""

    def __init__(
        self,
        command_runner: ICommandRunner | None = None,
        examples_dir: Path | str | None = None,
    ) -> None:
        self._runner: ICommandRunner = command_runner or CommandRunner()
        self._examples_dir = (
            Path(examples_dir) if examples_dir else _find_default_examples_dir()
        )

    def run_smoke_test(
        self,
        tool_id: str,
        executable_path: str,
        test_id: str | None = None,
    ) -> SmokeResult:
        """Dispatch and execute the declared smoke test for a tool."""
        if tool_id == "ngspice":
            return self.run_ngspice_voltage_divider(executable_path)
        if tool_id == "ghdl":
            return self.run_ghdl_compile_run(executable_path)
        if tool_id == "verilator":
            return self.run_verilator_lint(executable_path)
        if tool_id == "kicad":
            return self.run_kicad_cli(executable_path)

        return SmokeResult(
            tool_id=tool_id,
            test_id=test_id or "unknown",
            passed=False,
            error=f"No smoke test implementation exists for tool '{tool_id}'.",
        )

    def run_ngspice_voltage_divider(self, exe: str) -> SmokeResult:
        """Run ngspice voltage divider circuit simulation."""
        test_id = "ngspice_voltage_divider"
        cir_src = self._examples_dir / "voltage_divider.cir"
        if not cir_src.is_file():
            return SmokeResult(
                tool_id="ngspice", test_id=test_id, passed=False, error="Circuit file missing."
            )

        start = time.perf_counter()
        with tempfile.TemporaryDirectory(prefix="envdoctor_ngspice_") as tmp_dir:
            target_cir = Path(tmp_dir) / "voltage_divider.cir"
            shutil.copyfile(cir_src, target_cir)
            res = self._runner.run([exe, "-b", str(target_cir)], timeout=20.0)

        duration = time.perf_counter() - start
        combined = f"{res.stdout}\n{res.stderr}".strip()
        passed, val, err = verify_ngspice_voltage(combined, 5.0, 1e-6)
        evidence = tuple(line for line in combined.splitlines() if "v(out)" in line.lower())

        return SmokeResult(
            tool_id="ngspice",
            test_id=test_id,
            passed=passed,
            measured=val,
            expected=5.0,
            tolerance=1e-6,
            duration_s=round(duration, 3),
            evidence=evidence,
            error=err if not passed else None,
        )

    def run_ghdl_compile_run(self, exe: str) -> SmokeResult:
        """Run GHDL VHDL analysis, elaboration, and simulation steps."""
        test_id = "ghdl_compile_run"
        vhd_src = self._examples_dir / "hello.vhd"
        if not vhd_src.is_file():
            return SmokeResult(
                tool_id="ghdl", test_id=test_id, passed=False, error="VHDL example missing."
            )

        start = time.perf_counter()
        with tempfile.TemporaryDirectory(prefix="envdoctor_ghdl_") as tmp_dir:
            work_dir = Path(tmp_dir)
            shutil.copyfile(vhd_src, work_dir / "hello.vhd")
            r_a = self._runner.run(
                [exe, "-a", "--std=08", "hello.vhd"], cwd=str(work_dir), timeout=20.0
            )
            if r_a.returncode != 0:
                return _build_ghdl_fail(test_id, "Analyze step failed", r_a, start)

            r_e = self._runner.run(
                [exe, "-e", "--std=08", "hello"], cwd=str(work_dir), timeout=20.0
            )
            if r_e.returncode != 0:
                return _build_ghdl_fail(test_id, "Elaborate step failed", r_e, start)

            r_r = self._runner.run(
                [exe, "-r", "--std=08", "hello"], cwd=str(work_dir), timeout=20.0
            )

        duration = time.perf_counter() - start
        combined = f"{r_r.stdout}\n{r_r.stderr}".strip()
        if r_r.returncode == 0 and "ENVDOCTOR_OK" in combined:
            return SmokeResult(
                tool_id="ghdl",
                test_id=test_id,
                passed=True,
                duration_s=round(duration, 3),
                evidence=tuple(line for line in combined.splitlines() if "ENVDOCTOR_OK" in line),
            )
        return SmokeResult(
            tool_id="ghdl",
            test_id=test_id,
            passed=False,
            duration_s=round(duration, 3),
            error="Marker 'ENVDOCTOR_OK' not found in simulation output.",
        )

    def run_verilator_lint(self, exe: str) -> SmokeResult:
        """Run Verilator linting with positive and negative control files."""
        test_id = "verilator_lint"
        ok_src = self._examples_dir / "lint_ok.v"
        bad_src = self._examples_dir / "lint_bad.v"
        if not ok_src.is_file() or not bad_src.is_file():
            return SmokeResult(
                tool_id="verilator", test_id=test_id, passed=False, error="Lint fixtures missing."
            )

        start = time.perf_counter()
        with tempfile.TemporaryDirectory(prefix="envdoctor_verilator_") as tmp_dir:
            work_dir = Path(tmp_dir)
            shutil.copyfile(ok_src, work_dir / "lint_ok.v")
            shutil.copyfile(bad_src, work_dir / "lint_bad.v")

            r_ok = self._runner.run(
                [exe, "--lint-only", "-Wall", "lint_ok.v"], cwd=str(work_dir), timeout=15.0
            )
            r_bad = self._runner.run(
                [exe, "--lint-only", "lint_bad.v"], cwd=str(work_dir), timeout=15.0
            )

        duration = time.perf_counter() - start
        bad_output = f"{r_bad.stdout}\n{r_bad.stderr}"
        if r_ok.returncode == 0 and r_bad.returncode != 0 and "%Error" in bad_output:
            err_lines = tuple(ln for ln in bad_output.splitlines() if "%Error" in ln)
            return SmokeResult(
                tool_id="verilator",
                test_id=test_id,
                passed=True,
                duration_s=round(duration, 3),
                evidence=err_lines,
            )
        return SmokeResult(
            tool_id="verilator",
            test_id=test_id,
            passed=False,
            duration_s=round(duration, 3),
            error="Verilator failed positive lint or did not catch negative control error.",
        )

    def run_kicad_cli(self, exe: str) -> SmokeResult:
        """Run kicad-cli version command."""
        test_id = "kicad_cli_version_only"
        start = time.perf_counter()
        res = self._runner.run([exe, "version"], timeout=15.0)
        duration = time.perf_counter() - start

        if res.returncode == 0 and res.stdout.strip():
            return SmokeResult(
                tool_id="kicad",
                test_id=test_id,
                passed=True,
                duration_s=round(duration, 3),
                evidence=(res.stdout.strip(),),
            )
        return SmokeResult(
            tool_id="kicad",
            test_id=test_id,
            passed=False,
            duration_s=round(duration, 3),
            error=res.error or "kicad-cli version returned non-zero or empty output.",
        )


def _build_ghdl_fail(test_id: str, prefix: str, r: CommandResult, start: float) -> SmokeResult:
    """Build SmokeResult for GHDL step failure."""
    dur = round(time.perf_counter() - start, 3)
    err = r.error or f"{prefix} (exit code {r.returncode})"
    return SmokeResult(tool_id="ghdl", test_id=test_id, passed=False, duration_s=dur, error=err)
