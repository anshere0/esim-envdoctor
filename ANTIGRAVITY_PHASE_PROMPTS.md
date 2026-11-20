# ANTIGRAVITY_PHASE_PROMPTS — paste ONE prompt at a time. Start every new session with the Session Opener.

## Session Opener (paste first, every session)
```
Read AGENTS.md and CLAUDE_HANDOFF.md. In <= 12 lines tell me: (1) the current phase, (2) the hard rules you will obey, (3) the exact next task. Do not write code yet.
```

## Phase 0 — Scaffold + read the real eSim code (Day 1, ~2.5 h)
```
PHASE 0. Goals:
A) Create the repo skeleton exactly as in docs/ARCHITECTURE.md section 2 (empty modules with docstrings only, __init__.py files), pyproject.toml (use templates/pyproject.toml), .gitignore, LICENSE note (GPL-3.0-or-later), pytest + ruff config, a trivial `envdoctor --version` that works via `python -m esim_envdoctor`.
B) Add .github/workflows/tests.yml from templates/.
C) RESEARCH (read-only, do not copy code): clone https://github.com/FOSSEE/eSim into ../eSim-reference (do not modify). Find and summarise in docs/EXISTING_FOSSEE_RESEARCH.md under a new heading "Phase 0 findings": (1) what src/projManagement/Validation.py checks, (2) which tool versions Ubuntu/install-eSim.sh and nghdl/install-nghdl.sh install (quote file + line numbers), (3) whether any toolManager directory exists on master and on the PR #588 branch, (4) any existing smoke/verification logic. Label anything you could not verify as UNVERIFIED.
D) Update the last column of docs/DIFFERENTIATION_AND_GAP_ANALYSIS.md from your findings.
Acceptance: `pip install -e .[dev]`, `pytest -q` (0 tests ok), `ruff check` clean, `python -m esim_envdoctor --version` prints a version. Do NOT implement features. Update CLAUDE_HANDOFF.md.
```

## Phase 1 — Domain, runner, catalogue, version parser (Day 1)
```
PHASE 1. Implement: domain/{enums,models,exceptions,interfaces}.py exactly per docs/DATA_MODELS.md; execution/command_runner.py (shell=False, list[str] argv, timeout with terminate->kill, concurrent stdout/stderr reading, bounded tail of 2000 lines, errors="replace", maps FileNotFoundError/PermissionError/TimeoutExpired into CommandResult, accepts an env dict copy); discovery/catalog.py (load+validate config/tool_catalog.json, helpful errors); discovery/version_parser.py per DATA_MODELS "Version normalisation rules".
Tests: tests/unit/test_version_parser.py using EVERY file in tests/fixtures/version_outputs (real_ and synthetic_), plus Debian cases `42+ds-3build1`, `1:2.3-1`; test_command_runner.py (missing exe, timeout, non-zero exit, non-UTF8 bytes via sys.executable -c).
Acceptance: all tests green; GHDL 0.37 parses; unparseable => UNPARSEABLE state, never MISSING. Report any regex that needed changing and why.
```

## Phase 2 — Scanner + `scan` (Day 1 evening)
```
PHASE 2. Implement discovery/executable_finder.py (order: config override -> shutil.which -> known dirs from catalogue incl. windows_search_globs; never search CWD; return ALL candidates), discovery/scanner.py (ToolDetection with presence states FOUND/MISSING/BROKEN/UNPARSEABLE), platform/host.py (os, release via /etc/os-release, arch, install_source detection stub returning "unknown" unless config says otherwise), services/scan_service.py, cli `scan [--json]` with human table and JSON output.
Tests with a fake CommandRunner and a temp PATH. Acceptance: `envdoctor scan --json` on my machine lists all catalogue tools with correct states; resolved absolute paths shown; tests green. No smoke tests yet.
```

## Phase 3 — Compatibility, capabilities, findings (Day 2 morning)
```
PHASE 3. Implement compatibility/{rules,profiles,engine}.py and diagnostics/{findings,engine}.py per ARCHITECTURE section 5 and DATA_MODELS finding catalogue. Rules come ONLY from config/compatibility_rules.json: with no tool_version_rules every tool must be UNVERIFIED (INFO finding), host Ubuntu 24.04 => platform SUPPORTED(documented). Capability verdicts: READY/DEGRADED/BLOCKED/NOT_APPLICABLE; Flatpak install source makes mixed_signal NOT_APPLICABLE with the documented reason. Every verdict lists the check ids behind it.
Tests: required missing=>BLOCKED, optional missing=>DEGRADED, unverified does not degrade, flatpak case, finding ids stable.
Acceptance: pure functions, no subprocess usage, tests green. Do not invent version bounds.
```

## Phase 4 — Smoke tests, `doctor`, snapshots, reports (Day 2)
```
PHASE 4. Implement diagnostics/smoke_tests.py driven by the "smoke_tests" section of config/tool_catalog.json: ngspice voltage divider (parse v(out) with regex, float compare rel tol 1e-6 to 5.0), ghdl compile/run (marker ENVDOCTOR_OK), verilator lint with negative control, kicad version-only. Use tempfile.TemporaryDirectory, copy sources from examples/smoke/, timeouts from catalogue, cleanup guaranteed. Exit code alone must never decide pass/fail.
Then services/doctor_service.py, persistence/snapshots.py (atomic JSON), report_service.py (JSON + Markdown), redact(), CLI `smoke`, `doctor [--profile] [--json|--md] [--out]`, `report`, exit codes 0/10/20.
Tests: unit tests with recorded outputs from tests/fixtures/behaviour (malformed netlist rc=0 => FAIL); redaction test; integration tests marked `integration` that run the real tools (skip if not installed).
Acceptance: on my machine `envdoctor doctor` prints Ready/Degraded/Blocked per profile with evidence; `--json` validates against DATA_MODELS keys.
```

## Phase 5 — Configuration (Day 3 morning)
```
PHASE 5. Implement configuration/{store,validator,backup}.py and platform/environment.py (build_child_env returns a COPY of os.environ with configured tool dirs prepended; never mutates global state), services/config_service.py, CLI `config show|set-path|unset-path|validate`. Config dir via platformdirs, overridden by ENVDOCTOR_HOME. set-path must verify: absolute, exists, is executable, and its version probe works (use the scanner) BEFORE writing. Atomic write (temp file in same dir + os.replace), timestamped backups (keep 5), schema_version.
Tests: crash-safety (monkeypatch os.replace to raise => original intact), backup rotation, invalid path rejected, override wins in scanner, env overlay does not touch os.environ.
Acceptance: all green.
```

## Phase 6 — Install, upgrade, update check (Day 3 — most important)
```
PHASE 6. Implement installers/{planner,executor,verifier}.py and installers/adapters/{base,apt}.py, persistence/action_log.py (append-only JSONL, flushed per line), lock file, services/install_service.py, CLI `check-updates`, `plan install|upgrade`, `install`, `upgrade`, `history`.
Rules: allowlist from catalogue; apt_package null or auto_install_allowed=false => REFUSED with explanation; parse `apt-cache policy <pkg>` (Installed/Candidate; Candidate (none) => REFUSED); commands are list[str]: ["apt-get","install","-y",pkg] and ["apt-get","install","--only-upgrade","-y",pkg], prefixed with "sudo" only when not root; env DEBIAN_FRONTEND=noninteractive; no password handling; state machine per ARCHITECTURE section 4 with every transition logged; stream output lines live; cancel on Ctrl-C => CANCELLED; after commands: rescan + smoke test; SUCCEEDED only if verification passes else PARTIAL; satisfied tool => NO_OP unless --force; confirmation prompt unless --yes.
Tests: ALL with a FakeBackend/FakeRunner (state transitions, NO_OP, REFUSED cases, PARTIAL, cancel, lock). Never run apt on the host in unit tests.
Integration (Docker only): templates/Dockerfile.demo + a script scripts/demo_install.sh that shows BLOCKED -> install ngspice -> READY -> second run NO_OP. Tell me the exact docker commands to run; I run them.
Acceptance: unit tests green; I will run the Docker demo myself and paste output.
```

## Phase 7 — Hardening, `diff`, CI (Day 4 morning)
```
PHASE 7. Add: stress test (child prints 200000 lines; finishes < 30 s; bounded memory), timeout/cancel tests, `diff` (compare two snapshots: changed versions/paths, newly missing, readiness changes), ruff + type-hint pass, CI green on ubuntu-latest and windows-latest (windows runs only unit tests; do NOT claim Windows tool support anywhere). Fix any file > 400 lines. List remaining TODOs honestly.
```

## Phase 8 — OPTIONAL thin GUI (only if I say "all gates passed"; hard stop after 3 hours)
```
PHASE 8. PyQt6 optional extra. Three pages (Overview, Toolchain, Diagnostics+log). All logic via services in a QThread worker; no logic in widgets; UI must not freeze during scan/doctor. Entry point `envdoctor-gui`. Tests with pytest-qt offscreen (window opens; table populated from a fake service). If anything blocks, stop and report.
```

## Phase 9 — Documentation and submission pack (Day 4 evening)
```
PHASE 9. Produce docs/DESIGN.md (condensed from ARCHITECTURE: overall design, module breakdown, how installation/updates/configuration/dependency-check/logging interact, diagrams in ASCII or mermaid), finalise README.md (install, run, test, Docker demo, command reference, limitations, positioning vs the existing Tool Manager, a "Verification evidence" section that I will fill with REAL outputs), docs/COMPATIBILITY_MATRIX.md regenerated from config/compatibility_rules.json + Phase 0 findings, CHANGELOG. Do not claim anything untested. List every UNVERIFIED item in a "Known limitations" section.
```

## Utility prompts
**Review (use after each phase):**
```
Act as a strict FOSSEE reviewer. Check the last phase against AGENTS.md hard rules 1-13. List violations, untested paths, any hardcoded tool facts, any file > 400 lines, any place where success is reported without verification. Output a numbered fix list; do not change code yet.
```
**Debug:**
```
Here is the failing test output: <paste>. Explain the root cause in plain language first (no jargon), then propose the minimal fix, then apply it and re-run only the affected tests.
```
**Reset (if Antigravity drifts or builds a monolith):**
```
Stop. Revert to the architecture in docs/ARCHITECTURE.md. List which files violate layering or size limits, split them, and do not add features. Re-run all tests.
```
**Explain-to-me (for interview prep):**
```
Explain module <name> as if I must defend it in an interview: purpose, data flow, 3 design decisions and the alternatives rejected, 3 failure modes and how the tests cover them. Plain language.
```
