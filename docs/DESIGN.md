# eSim EnvDoctor — Design Document
*Screening Task 5: Tool Manager Companion for eSim (IIT Bombay FOSSEE Winter Internship 2026)*

---

## 1. Executive Summary & Design Philosophy

eSim relies on a heterogeneous set of external simulation tools: Ngspice, KiCad, GHDL, Verilator, OpenModelica, and Python. Existing eSim tooling (such as PRs #534, #575, and #588 on `feature/tool-manager-integration`) focuses on presence checking via `shutil.which` without version extraction, runtime validation, or safe rollback-ready mutations.

**eSim EnvDoctor** is a verification-first companion designed to complement eSim's Tool Manager. Its design follows four strict architectural tenets:

1. **Never Trust Exit Codes Alone:** Simulators can exit 0 on fatal errors. For example, `ngspice -b malformed.cir` exits with return code `0` while outputting errors. EnvDoctor executes functional smoke tests (e.g., verifying a 5.0V DC operating point on a resistive divider within $10^{-6}$ relative tolerance) to ensure tools are fully operational.
2. **Evidence-Backed Compatibility (Default UNVERIFIED):** Compatibility is never guessed. Without machine-readable version specifications from upstream eSim, tool versions are reported as `UNVERIFIED` (an `INFO` diagnostic finding). Host platforms, tools, and PDK limitations are evaluated strictly from declarative facts in `config/*.json`.
3. **Safe Two-Phase Mutation Lifecycle:** Every mutation follows `Plan` $\rightarrow$ `Approval` $\rightarrow$ `Execution` $\rightarrow$ `Verification`. An operation is only reported as `SUCCEEDED` if a post-install rescan and functional smoke test pass. Commands succeeding with failed tests yield a `PARTIAL` state.
4. **Isolated, Bounded Execution:** Subprocess execution is strictly quarantined to `CommandRunner`. No shell expansion (`shell=False`), only allowlisted argument lists, bounded tail memory (2,000 lines max), and non-interactive environment overlays (`DEBIAN_FRONTEND=noninteractive`).

---

## 2. Layered Architecture

```
+------------------------------------------------------------------------+
|                          Presentation Layer                            |
|     CLI (cli.py)                     PyQt6 Desktop GUI (ui/app.py)    |
|   11 subcommands:                     Pages: Overview, Toolchain,     |
|   scan, doctor, smoke, plan,                 Diagnostics & Logs        |
|   install, upgrade, config,          Workers: QThread (non-blocking)   |
|   history, diff, report, check-updates                                 |
+-----------------------------------+------------------------------------+
                                    |
+-----------------------------------v------------------------------------+
|                            Service Layer                               |
|   ScanService · DoctorService · InstallService · ConfigService         |
|   ReportService (Terminal / JSON / Markdown) · DiffEngine              |
+-----------------------------------+------------------------------------+
                                    |
+-----------------------------------v------------------------------------+
|                         Domain & Engine Layer                          |
|   - Discovery:       Scanner, ExecutableFinder, VersionParser          |
|   - Compatibility:   CompatibilityEngine (rules evaluation)            |
|   - Diagnostics:     DiagnosticEngine, SmokeTestRunner (simulations)   |
|   - Installation:    Planner, Executor (State Machine), Verifier       |
|   - Adapters:        IPackageManagerAdapter (AptAdapter)               |
+-----------------------------------+------------------------------------+
                                    |
+-----------------------------------v------------------------------------+
|                    Persistence & Foundation Layer                      |
|   - ConfigStore:     Atomic JSON writes, timestamped backups (keep 5)  |
|   - Snapshots:       Atomic JSON snapshots, drift diff computation     |
|   - ActionLogger:    Append-only JSONL event history, OperationLock    |
|   - Platform:        HostDetector, EnvironmentOverlay (PATH prepend)   |
|   - Execution:       CommandRunner (The ONLY subprocess boundary)      |
+------------------------------------------------------------------------+
```

---

## 3. Module Breakdown & Subsystem Interactions

### 3.1 Discovery Subsystem (`discovery/`)
- **`catalog.py`:** Loads `config/tool_catalog.json` validating IDs, roles, tiers (`CRITICAL`, `SECONDARY`, `UTILITY`), and executables.
- **`executable_finder.py`:** Searches configured directory overrides first, then system `PATH`, then standard OS install locations.
- **`version_parser.py`:** Executes declared version arguments (e.g. `--version`) and extracts clean SemVer/distro version strings using tool-specific regular expressions.

### 3.2 Compatibility & Diagnostics (`compatibility/`, `diagnostics/`)
- **`rules.py` & `profiles.py`:** Reads `config/compatibility_rules.json` and `config/capability_profiles.json`.
- **`engine.py`:** Evaluates workflow profiles (`spice_engine`, `mixed_signal`, `digital`, `analog`, `modeling`) into readiness verdicts:
  - `READY`: All required tools present and verified.
  - `DEGRADED`: Critical tools present, optional tools missing.
  - `BLOCKED`: Required tool missing or broken.
  - `NOT_APPLICABLE`: Profile excluded by environment (e.g., Flatpak container lacking NGHDL/SKY130).
- **`smoke_tests.py`:** Copies test circuits from `examples/smoke/` into isolated `tempfile.TemporaryDirectory` sandboxes, runs simulators, and checks outputs:
  - Ngspice: DC operating point calculation on `voltage_divider.cir` checking `v(out) == 5.0V`.
  - GHDL: Compiles and runs `hello.vhd` checking for `ENVDOCTOR_OK` marker note.
  - Verilator: Validates `lint_ok.v` (passes) and negative control `lint_bad.v` (exits non-zero with error).

### 3.3 Mutation Subsystem (`installers/`, `persistence/`)
- **`planner.py`:** Preflight verification. Confirms Linux/APT host, checks allowlist, parses `apt-cache policy <pkg>` to verify `Candidate != (none)`. If tool already present and functional, produces `NO_OP` unless `--force`.
- **`executor.py`:** State machine orchestrator. Streams output live, handles Ctrl-C interrupts, and prevents concurrent runs via `OperationLock`.
- **`verifier.py`:** Post-execution rescan and smoke test. Guarantees that commands returning 0 actually yielded an operational tool.

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PREFLIGHT
    CREATED --> CANCELLED: user interrupt
    PREFLIGHT --> NO_OP: already satisfied
    PREFLIGHT --> REFUSED: non-linux / no candidate / not allowed
    PREFLIGHT --> AWAITING_APPROVAL: preflight valid
    AWAITING_APPROVAL --> RUNNING: approved (--yes or prompt)
    AWAITING_APPROVAL --> CANCELLED: declined
    RUNNING --> VERIFYING: command rc == 0
    RUNNING --> FAILED: command rc != 0
    RUNNING --> CANCELLED: interrupt
    VERIFYING --> SUCCEEDED: rescan + smoke test passed
    VERIFYING --> PARTIAL: rescan or smoke test failed
```

---

## 4. Snapshot Drift Diff Architecture

EnvDoctor automatically records an atomic JSON snapshot in `~/.local/share/esim-envdoctor/snapshots/` whenever `doctor` runs.

The `diff` engine (`persistence/snapshots.py`) compares any two snapshots (defaulting to the last two):
- **Tool Level:** Flags newly installed tools, newly missing tools, version changes, and executable path changes.
- **Workflow Level:** Flags changes in capability profile readiness (`BLOCKED` $\rightarrow$ `READY`).
- **Diagnostic Level:** Tracks newly emerged findings and resolved findings.

---

## 5. Security & Isolation Model

| Threat | Mitigation in EnvDoctor |
|---|---|
| Command Injection | `shell=False` enforced globally; commands passed strictly as `list[str]`. |
| Arbitrary Package Installs | Hardcoded allowlist checked against `tool_catalog.json`; package names validated against `^[a-z0-9][a-z0-9+.-]*$`. |
| Untrusted Download Scripts | No `curl | bash` or downloaded installation scripts; native distribution package manager (`apt`) only. |
| Corrupt Config Writes | Atomic replacement (`tempfile.NamedTemporaryFile` + `os.replace` in same directory); keeps last 5 timestamped backups. |
| Sensitive Information Leaks | Automatic redaction of user home directories and usernames before writing reports or exporting JSON (`redact_data()`). |
| Pipe Deadlocks & Memory DoS | Concurrently drained `stdout`/`stderr` reader threads into a fixed-capacity `collections.deque(maxlen=2000)`. Drains 200,000 lines in < 1s with bounded memory. |

---

## 6. Desktop UI Architecture (`ui/`)

The PyQt6 interface provides a responsive, non-blocking experience:
- **`OverviewPage`:** Visual cards and table of host platform information and workflow capabilities with color-coded status badges.
- **`ToolchainPage`:** Table of all discovered tools, version numbers, executable paths, and detection sources.
- **`DiagnosticsPage`:** Split view with diagnostic findings and a real-time monospace terminal log pane.
- **`QThread Workers`:** `ScanWorker`, `DoctorWorker`, and `InstallWorker` run background tasks off the GUI thread, streaming lines and updating widgets purely via Qt signals without locking the user interface.
