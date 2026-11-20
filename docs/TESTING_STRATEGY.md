# TESTING_STRATEGY
Never fabricate results. In the README, report only what you ran, with date and environment.

## Layers
| Layer | Marker | What | Needs real tools? |
|---|---|---|---|
| Unit | (default) | parsers, rules, profiles, state machine, config store, redaction, planner with fake backend | no |
| Behaviour/stress | `stress` | 200k-line child output, timeouts, cancellation | no (uses `sys.executable`) |
| Integration | `integration` | real ngspice/ghdl/verilator smoke tests; real `apt-get` in Docker | yes |
| CLI | (default) | `envdoctor ... --json` via `subprocess`/`CliRunner`-style calls with fake catalogue | no |
| GUI (stretch) | `gui` | window opens, scan populates table (pytest-qt, offscreen) | no |

## Mandatory test cases (map each to a file in `tests/unit` unless noted)
**Version parser** (`test_version_parser.py`) — use files in `tests/fixtures/version_outputs/`:
- real ngspice-42 → `42`; synthetic ngspice-45.2 → `45.2`; real GHDL 4.1.0 → `4.1.0`; **synthetic GHDL 0.37 → `0.37` (regression: two components)**; real Verilator `5.020` → compares > `5.9`? (assert Version("5.020") == Version("5.20")); real git → `2.43.0`; synthetic kicad `9.0.2`; unparseable → UNPARSEABLE (not MISSING); Debian `42+ds-3build1` → `42`; epoch `1:2.3-1` → `2.3`.
**Scanner**: missing exe → MISSING; exe that exits non-zero → BROKEN; timeout → BROKEN with timed_out; PATH with spaces handled; config override wins over PATH; multiple candidates all listed; CWD never searched.
**Compatibility**: no rule ⇒ UNVERIFIED; platform rule for ubuntu 24.04 ⇒ SUPPORTED(documented); unknown OS ⇒ HOST_UNSUPPORTED warning; UNVERIFIED never lowers readiness.
**Capabilities**: required missing ⇒ BLOCKED; optional missing ⇒ DEGRADED; all ok ⇒ READY; Flatpak install source ⇒ `mixed_signal` NOT_APPLICABLE (not BLOCKED).
**Smoke (unit, fake runner)**: ngspice output with `v(out) = 5.000000e+00` ⇒ pass; output without v(out) and rc=0 ⇒ **fail** (`tests/fixtures/behaviour/real_ngspice_batch_malformed_stdout_rc0.txt`); wrong value 4.0 ⇒ fail; temp dir removed after run (even on exception).
**Planner/Executor** (fake backend): present+verified ⇒ NO_OP; `--force` ⇒ proceeds; Candidate none ⇒ REFUSED; non-allowlisted tool ⇒ REFUSED; `auto_install_allowed:false` ⇒ REFUSED; command exit 0 but verification fails ⇒ **PARTIAL, not SUCCEEDED**; Ctrl-C ⇒ CANCELLED; state transitions only along the valid graph; every transition logged.
**Config** (`test_configuration.py`): atomic write (monkeypatch `os.replace` to raise ⇒ original file intact); backup created, only last 5 kept; invalid path rejected; schema_version mismatch handled; `unset-path` works.
**Redaction**: home dir and username removed from JSON/MD exports.
**Process runner (stress)**: child prints ≥200,000 lines — completes in < 30 s without deadlock; memory bounded; child sleeping beyond timeout ⇒ killed, `timed_out=True`; non-UTF8 bytes ⇒ no crash (`errors="replace"`).
**Idempotency (integration, Docker)**: `install ngspice` twice ⇒ second is NO_OP.

## Integration tests (`tests/integration`) — run on Ubuntu
1. `test_ngspice_smoke_real`: real binary ⇒ `v(out) ≈ 5.0` (rel tol 1e-6).
2. `test_ghdl_smoke_real`, `test_verilator_smoke_real` (incl. negative control).
3. `test_apt_policy_parse_real`: parse real `apt-cache policy ngspice`.
4. `test_install_flow_docker`: shell script in CI/Docker: container without ngspice ⇒ `doctor` exit 20 ⇒ `install ngspice --yes` ⇒ exit 0 ⇒ `doctor --profile spice_engine` exits 0 with ngspice FOUND + smoke pass (the `analog` profile would stay BLOCKED because KiCad is not auto-installable — expected and documented).

> Demo note: `analog` requires KiCad (not auto-installable in MVP), so the clean-container demo uses profile `spice_engine` (requires only ngspice) to show BLOCKED → READY.

## CI (`.github/workflows/tests.yml`, template in `templates/`)
- `ubuntu-latest`: `apt-get install ngspice ghdl verilator`; `pip install -e .[dev]`; `ruff check`; `pytest -m "not gui"` (includes integration).
- `windows-latest`: `pip install -e .[dev]`; `pytest -m "not integration and not gui and not stress"`; this proves only that the code imports and unit tests pass on Windows — **do not claim Windows tool support**.
- Mocked tests are never labelled "integration".

## Quality gates (a phase is not done until all pass)
| Gate | Criterion |
|---|---|
| G1 Discovery | every catalogue tool has detection + tests |
| G2 Parsing | all fixtures pass; unknown format ⇒ UNPARSEABLE |
| G3 Smoke | ngspice real test passes; malformed netlist test fails correctly |
| G4 Install | Docker demo: BLOCKED → install → verified → READY; 2nd run NO_OP |
| G5 Config | atomic/backup/validation tests pass |
| G6 Docs | README steps reproduced by you from a clean environment |
| G7 Lint | `ruff check` clean; type hints on public functions |

## What to record for the README ("Verification evidence" section)
Date, OS (`lsb_release -a`), tool versions, exact commands, pass/fail counts, and one captured demo transcript. Include failures you saw and fixed.
