# eSim EnvDoctor
*A verification-first diagnostic, installation, and environment companion to eSim's external toolchain.*  
**IIT Bombay FOSSEE Winter Internship 2026 — Screening Task 5 (Tool Manager)**

---

## 1. Overview & Purpose

eSim relies on a complex, multi-language ecosystem of external simulators and design tools (Ngspice, KiCad, GHDL, Verilator, OpenModelica, and Python). When simulation flows fail, users and instructors face cryptic errors without clear root-cause diagnosis.

**eSim EnvDoctor** is a verification-first tool manager companion that:
- **Discovers and verifies tools functionally:** Executes real smoke tests with negative controls (e.g., verifying a 5.0V DC operating point for Ngspice; testing compilation and run of VHDL with GHDL; checking Verilator syntax linting). Exit codes alone are never trusted because simulators such as Ngspice exit `0` even on malformed netlists.
- **Labels compatibility honestly:** When official upstream SemVer bounds do not exist, EnvDoctor defaults to reporting `UNVERIFIED` rather than guessing.
- **Performs safe two-phase mutations:** Every installation or upgrade goes through `Plan` $\rightarrow$ `Explicit Approval` $\rightarrow$ `Execute` $\rightarrow$ `Post-Verification`. Success is only reported if the newly installed tool passes a rescan and a functional smoke test.
- **Audits and diffs environment drift:** Tracks every operation in an append-only JSONL audit log and provides an automated `diff` command comparing any two environment snapshots.
- **Provides both CLI and GUI:** A full-featured CLI (`envdoctor`) and a responsive desktop GUI (`envdoctor-gui`) powered by PyQt6 with non-blocking `QThread` workers.

---

## 2. FOSSEE Task 5 Requirements Coverage

| FOSSEE Requirement | Implemented Feature & CLI Interface | Verification Method |
|---|---|---|
| **1. Installation** | `envdoctor plan install <tool>`<br>`envdoctor install <tool> [--yes] [--force]` | Two-phase state machine with live streaming, preflight package validation, and post-install smoke verification. Idempotent (`NO_OP` if satisfied). |
| **2. Updates** | `envdoctor check-updates`<br>`envdoctor upgrade <tool> [--yes]` | Queries package candidate versions via `apt-cache policy`; upgrades with `--only-upgrade` safely. |
| **3. Configuration** | `envdoctor config show`<br>`envdoctor config set-path <tool> <path>`<br>`envdoctor config unset-path <tool>`<br>`envdoctor config validate` | Validates executable paths and version extraction **before** writing. Writes atomically with 5 timestamped backups. Builds child environment overlays with custom paths prepended. |
| **4. Dependency Checker** | `envdoctor scan`<br>`envdoctor doctor [--profile <id>]`<br>`envdoctor smoke [--tool <id>]` | Capability profiles (`spice_engine`, `analog`, `digital`, `mixed_signal`, `modeling`) evaluated into `READY`, `DEGRADED`, `BLOCKED`, or `NOT_APPLICABLE` with evidence-backed diagnostic findings. |
| **5. Action Logging & UI** | `envdoctor history [--last N]`<br>`envdoctor diff [--a FILE] [--b FILE]`<br>`envdoctor-gui` (PyQt6 Desktop UI) | Append-only JSONL audit log with concurrency lock (`OperationLock`). Snapshot drift diff engine. 3-page desktop interface (Overview, Toolchain, Diagnostics+Logs). |

---

## 3. Quick Start Guide

### 3.1 Installation

Clone the repository and install with development dependencies:

```bash
git clone https://github.com/anshere0/esim-envdoctor.git
cd esim-envdoctor

# Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate    # On Windows: .venv\Scripts\activate

# Install in editable mode
pip install -e .[dev]
```

### 3.2 Basic CLI Usage

```bash
# 1. Discover all installed toolchain executables and versions
envdoctor scan

# 2. Run full diagnostic evaluation across capability profiles
envdoctor doctor

# 3. Inspect a dry-run mutation plan (changes nothing)
envdoctor plan install ngspice

# 4. Install tool with explicit confirmation and post-verification
envdoctor install ngspice

# 5. Review the audit action history
envdoctor history --last 5

# 6. Detect environment drift between the last two snapshots
envdoctor diff
```

### 3.3 Launching the Desktop GUI

```bash
# Launch the PyQt6 graphical interface
envdoctor-gui
```

The GUI offers three dedicated tabs:
1. **Overview:** Host metadata and workflow capability status badges (`READY`, `DEGRADED`, `BLOCKED`, `NOT_APPLICABLE`).
2. **Toolchain:** Discovered tools, versions, and paths.
3. **Diagnostics & Logs:** Diagnostic findings list and a real-time monospace execution log pane.

---

## 4. Clean Docker Demo (Verified Output)

EnvDoctor includes a standalone Docker container (`templates/Dockerfile.demo`) and test script (`scripts/demo_install.sh`) demonstrating a complete lifecycle from a clean Ubuntu 24.04 environment.

```bash
# Build the minimal demo image
docker build -t esim-envdoctor-demo -f templates/Dockerfile.demo .

# Run the interactive automated demo
docker run --rm -it esim-envdoctor-demo
```

### Verified Terminal Run Transcript:
```text
=================================================================
        eSim EnvDoctor — Interactive Installation Demo
=================================================================

>>> 1. Initial State Check (spice_engine profile)
Expectation: BLOCKED because 'ngspice' is not installed.
-----------------------------------------------------------------
eSim EnvDoctor — Host: linux Ubuntu 24.04.4 LTS (x86_64) [source: docker]

WORKFLOW CAPABILITIES:
PROFILE                STATUS          DETAILS
------------------------------------------------------------------------------
spice_engine           BLOCKED         Required tool 'ngspice' is missing.

>>> 2. Inspecting Mutation Plan
-----------------------------------------------------------------
Mutation Plan: INSTALL 'ngspice'
  Status:             READY
  Package:            ngspice
  Current Version:    -
  Candidate Version:  42+ds-3build1
  Requires Elevation: True
  Warning:            Requires sudo / root elevation.
  Command:            $ sudo apt-get install -y ngspice

>>> 3. Executing Safe Two-Phase Installation & Verification
-----------------------------------------------------------------
Plan for installing 'ngspice' (Package: ngspice):
  $ sudo apt-get install -y ngspice
  | Reading package lists...
  | Building dependency tree...
  | The following NEW packages will be installed:
  |   libice6 libsm6 libxaw7 libxft2 libxmu6 libxrender1 libxt6t64 ngspice x11-common
  | Setting up ngspice (42+ds-3build1) ...
Result: SUCCEEDED — Operation completed and verified successfully.

>>> 4. Verifying State After Installation
Expectation: READY with verified 5.0V voltage divider smoke test.
-----------------------------------------------------------------
WORKFLOW CAPABILITIES:
PROFILE                STATUS          DETAILS
------------------------------------------------------------------------------
spice_engine           READY           All required tools for 'Ngspice simulation engine' are satisfied.

>>> 5. Idempotency Check (Attempting Re-installation)
Expectation: NO_OP — tool already satisfied.
-----------------------------------------------------------------
Operation NO_OP: Tool 'ngspice' is already installed (42). Use --force to reinstall.

>>> 6. Audit Action Log
-----------------------------------------------------------------
TIMESTAMP                 EVENT              DETAILS
---------------------------------------------------------------------------
2026-11-20T14:54:57       plan_created       install ngspice (NO_OP)
2026-11-20T14:54:54       operation_result   SUCCEEDED : Operation completed and verified successfully.
2026-11-20T14:54:54       state_transition   cd384625 : VERIFYING -> SUCCEEDED
2026-11-20T14:54:54       state_transition   cd384625 : RUNNING -> VERIFYING
2026-11-20T14:54:42       state_transition   cd384625 : AWAITING_APPROVAL -> RUNNING
2026-11-20T14:54:42       state_transition   cd384625 : PREFLIGHT -> AWAITING_APPROVAL

=================================================================
              DEMO COMPLETED SUCCESSFULLY
=================================================================
```

---

## 5. Complete CLI Command Reference

| Subcommand | Arguments / Options | Description | Exit Codes |
|---|---|---|---|
| `scan` | `[--json]` | Discovers tools across configured paths, PATH, and defaults. | `0`: Success |
| `doctor` | `[--profile ID]` `[--install-source native\|flatpak\|docker]` `[--json\|--md]` `[--out FILE]` `[--no-redact]` | Runs full environment diagnostics, evaluates capability profiles, executes functional smoke tests, and saves a versioned snapshot. | `0`: READY<br>`10`: DEGRADED<br>`20`: BLOCKED |
| `smoke` | `[--tool ID]` | Runs standalone functional simulator smoke tests in isolated temporary sandboxes. | `0`: Passed<br>`1`: Failed |
| `check-updates`| `[--json]` | Checks system package manager (`apt`) for newer candidate versions. | `0`: Success |
| `plan` | `install\|upgrade TOOL [--json]` | Generates a dry-run mutation plan with preflight checks (returns `READY`, `NO_OP`, or `REFUSED`). | `0`: Success |
| `install` | `TOOL [-y\|--yes] [--force]` | Executes two-phase package installation with approval, live streaming, rescan, and smoke verification. | `0`: Success<br>`1`: Error<br>`4`: Cancelled |
| `upgrade` | `TOOL [-y\|--yes]` | Upgrades package to latest repository candidate with verification. | `0`: Success |
| `config` | `show [--json]`<br>`set-path TOOL PATH`<br>`unset-path TOOL`<br>`validate [--json]` | Manages tool executable overrides. Validates binaries before saving; maintains 5 atomic backups. | `0`: Success<br>`1`: Error |
| `history` | `[--last N]` | Reads append-only JSONL action history log. | `0`: Success |
| `diff` | `[--a FILE] [--b FILE] [--json]` | Computes structural drift between two snapshots (changed versions/paths, newly missing tools, capability transitions). | `0`: Success<br>`1`: Error |
| `report` | `--format json\|md [--out FILE] [--no-redact]` | Exports diagnostic reports with path redaction. | `0`: Success |
| `envdoctor-gui` | — | Launches PyQt6 desktop graphical user interface. | `0`: Success |

---

## 6. Verification Evidence

All tests and tools have been rigorously executed in both host and isolated container environments:

| Environment | Test Target | Command Executed | Result | Details |
|---|---|---|---|---|
| **Ubuntu 24.04.4 LTS (Docker)** | Full Test Suite + Integration | `pytest -q` | **92 passed, 1 skipped** in 28.15s | Real ngspice (42+ds-3build1), GHDL (4.1.0), and Verilator (5.020) functional smoke tests passing. |
| **Ubuntu 24.04.4 LTS (Docker)** | Interactive Demo | `scripts/demo_install.sh` | **100% SUCCEEDED** | BLOCKED $\rightarrow$ Install $\rightarrow$ READY $\rightarrow$ NO_OP idempotency verified. |
| **Windows 11 (Python 3.14)** | Unit & GUI Tests | `pytest tests/unit/test_ui.py -q` | **6 passed** in 1.73s | PyQt6 MainWindow, pages, and async QThread workers tested offscreen with `pytest-qt`. |
| **All Environments** | Code Quality & Formatting | `ruff check .` | **All checks passed!** | Zero lint or formatting errors across codebase. |
| **All Environments** | Stress & Bounds | `pytest -m stress` | **Passed in 0.33s** | Child process printed 200,000 lines; bounded memory verified (< 2,000 lines retained). |

---

## 7. Positioning vs Existing eSim Tool Manager

In FOSSEE's `FOSSEE/eSim` repository, PRs **#534**, **#575**, and **#588** (merged into `feature/tool-manager-integration`) implement the initial Tool Manager. 

eSim EnvDoctor is specifically designed as a **complementary verification companion**, introducing key architectural capabilities absent from the existing Tool Manager:

1. **Functional Verification vs Simple Presence:** The existing Tool Manager uses `shutil.which` (`Validation.py`). EnvDoctor executes real simulator circuits with negative controls.
2. **Two-Phase Mutation Safety:** The existing scripts execute package manager commands directly without verification. EnvDoctor mandates `Plan` $\rightarrow$ `Approval` $\rightarrow$ `Execute` $\rightarrow$ `Verify`.
3. **Environment Drift Auditing:** EnvDoctor provides persistent atomic snapshots and an automated `diff` command to detect broken dependencies or version drift.
4. **Honest Compatibility:** EnvDoctor avoids hardcoded assumptions, default-labelling unverified versions as `UNVERIFIED` with actionable diagnostic findings.

---

## 8. Known Limitations (Honest Assessment)

- **Linux-Only Automated Package Installation:** Automated installation and upgrades are implemented for Debian/Ubuntu using `apt`. On Windows and macOS, EnvDoctor operates in **detect-only mode** (probing presence, versions, and smoke tests, but refusing system package mutations).
- **KiCad and OpenModelica Auto-Install:** KiCad 8/9 requires external Launchpad PPAs, and OpenModelica requires custom upstream repository keys. To maintain safety without modifying global APT sources unprompted, both tools are marked `auto_install_allowed=false`.
- **Tool Version Bounds:** eSim does not publish formal SemVer bounds for its dependencies. Version compatibility is therefore labelled `UNVERIFIED` (an informational finding) rather than making unfounded guarantees.
- **`kicad-cli` Probe:** KiCad smoke testing is limited to version extraction; full headless schematic/PCB export testing requires specific KiCad project fixtures.

---

## 9. License

This project is licensed under the **GNU General Public License v3.0 or later (GPL-3.0-or-later)**, matching the open-source license of eSim.

---

## 10. Changelog

### [0.1.0] — 2026-11-20

Initial release of eSim EnvDoctor, a verification-first companion to eSim's Tool Manager for IIT Bombay FOSSEE Winter Internship 2026 Screening Task 5.

#### Added

##### Core Discovery & Process Execution (Phases 1 & 2)
- Safe process runner (`CommandRunner`) with strict isolation (`shell=False`), timeout kill semantics, and bounded tail buffer (`MAX_TAIL_LINES = 2000`).
- Declarative tool catalog (`tool_catalog.json`) covering 7 toolchains across 3 tiers: `ngspice`, `kicad`, `ghdl`, `verilator`, `openmodelica`, `python`, and `git`.
- Multi-source executable finder probing configuration directory overrides, system `PATH`, and standard platform directories.
- Regex version parser extracting clean version strings from raw CLI banners.
- CLI command `envdoctor scan [--json]`.

##### Compatibility Rules & Capability Workflows (Phase 3)
- Pure rules engine (`CompatibilityEngine`) evaluating host operating systems and installation sources from declarative JSON.
- Capability profiles (`spice_engine`, `analog`, `digital`, `mixed_signal`, `modeling`) yielding 4 distinct readiness verdicts: `READY`, `DEGRADED`, `BLOCKED`, and `NOT_APPLICABLE`.
- Flatpak install source exclusions for `mixed_signal` per documented eSim upstream limitations.
- Diagnostic findings catalog with stable IDs, severity tiers (`CRITICAL`, `WARNING`, `INFO`), and remediation actions.

##### Functional Smoke Testing & Diagnostics (Phase 4)
- Simulator smoke test runner executing in isolated temporary directories:
  - `ngspice`: Parses `v(out)` from DC voltage divider netlist and asserts equality to 5.0V within $10^{-6}$ relative tolerance.
  - `ghdl`: Compiles and runs `hello.vhd` checking for `ENVDOCTOR_OK` marker note.
  - `verilator`: Validates `lint_ok.v` and verifies negative control failure on `lint_bad.v`.
  - `kicad`: Probes version output.
- `DoctorService` generating atomic, versioned `EnvironmentSnapshot` JSON documents.
- PII and home path redaction (`redact()`, `redact_data()`).
- CLI commands `envdoctor doctor` and `envdoctor smoke`.

##### Configuration Management & Overlays (Phase 5)
- User configuration store (`ConfigStore`) supporting `show`, `set-path`, `unset-path`, and `validate`.
- Pre-mutation executable validation ensuring paths exist, are executable, and return valid version banners before saving.
- Crash-safe atomic writes using temporary files and filesystem replace (`os.replace`) with 5 timestamped backups.
- Child environment builder (`build_child_env`) constructing isolated `os.environ` copies with configured directories prepended to `PATH`.

##### Two-Phase Installation & Mutations (Phase 6)
- Debian/Ubuntu APT adapter (`AptAdapter`) with safe package name validation and candidate version querying via `apt-cache policy`.
- Preflight mutation planner rejecting unsupported platforms, missing packages, and candidate `(none)`.
- State machine installation executor tracking every transition (`PREFLIGHT`, `AWAITING_APPROVAL`, `RUNNING`, `VERIFYING`, `SUCCEEDED`, `PARTIAL`, `FAILED`, `CANCELLED`).
- Environment verifier performing post-execution rescan and functional smoke test.
- Concurrent execution lock (`OperationLock`) and append-only audit trail (`ActionLogger` / `actions.jsonl`).
- CLI commands `check-updates`, `plan`, `install`, `upgrade`, and `history`.
- Docker demonstration container (`templates/Dockerfile.demo`) and test script (`scripts/demo_install.sh`).

##### Hardening, Stress Testing, & Snapshot Drift Diff (Phase 7)
- Child execution stress test verifying 200,000 lines drained in < 1s with bounded memory.
- Process timeout and clean termination verification tests.
- Structural snapshot drift diff engine detecting newly installed tools, newly missing tools, version changes, path changes, and readiness transitions.
- CLI command `envdoctor diff [--a FILE] [--b FILE] [--json]`.
- Refactored test fixtures ensuring all files remain strictly under 400 lines.

##### Desktop Graphical User Interface (Phase 8)
- Lightweight desktop companion built with PyQt6.
- Three distinct pages:
  - **Overview Page:** Host environment info and capability workflow profile status table.
  - **Toolchain Page:** Complete inventory of discovered tools, versions, and paths.
  - **Diagnostics & Logs Page:** Diagnostic findings table and real-time execution log pane.
- Non-blocking asynchronous `QThread` workers (`ScanWorker`, `DoctorWorker`, `InstallWorker`).
- Entry point `envdoctor-gui` registered in package metadata.
- Offscreen unit test suite using `pytest-qt`.

