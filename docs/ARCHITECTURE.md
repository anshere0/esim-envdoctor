# ARCHITECTURE — eSim EnvDoctor
(This is also the basis of the FOSSEE "Design Document" deliverable; copy/condense into `docs/DESIGN.md` on Day 4.)

## 1. Layers (dependency direction: top may import below, never upward)
```
cli.py / ui/ (optional)          Presentation: parses args, prints, exit codes. NO business logic.
services/                        Application services: scan, doctor, install, upgrade, config, report, history
compatibility/  diagnostics/     Rules engine, capability graph, findings, smoke tests
discovery/      installers/      Scanner + version parsing | planner, executor, verifier, adapters (apt)
platform/       configuration/   Host info, package-manager detect | config store, validator, backup, env overlay
persistence/    execution/       JSON snapshots + JSONL action log | CommandRunner (the ONLY place subprocess is used)
domain/                          Dataclasses, enums, interfaces, exceptions (imports nothing from the project)
```
Rules: (R1) `subprocess` only in `execution/command_runner.py`. (R2) No `if platform.system()` outside `platform/`. (R3) Tool facts live in `config/*.json`, not code. (R4) Services return domain objects; CLI formats them. (R5) Every mutating action goes through `InstallationExecutor` and is logged.

## 2. Repository layout
```
esim-envdoctor/
├─ AGENTS.md  README.md  LICENSE(GPL-3.0-or-later)  pyproject.toml  CLAUDE_HANDOFF.md
├─ config/  tool_catalog.json  capability_profiles.json  compatibility_rules.json
├─ docs/    DESIGN.md ARCHITECTURE.md DATA_MODELS.md SECURITY_MODEL.md TESTING_STRATEGY.md
│           COMPATIBILITY_MATRIX.md EXISTING_FOSSEE_RESEARCH.md DIFFERENTIATION_AND_GAP_ANALYSIS.md DEMO_SCRIPT.md
├─ examples/smoke/  voltage_divider.cir hello.vhd lint_ok.v lint_bad.v malformed.cir
├─ src/esim_envdoctor/
│   ├─ __init__.py  __main__.py  cli.py
│   ├─ domain/        models.py enums.py interfaces.py exceptions.py
│   ├─ execution/     command_runner.py
│   ├─ platform/      host.py package_managers.py environment.py
│   ├─ discovery/     catalog.py scanner.py executable_finder.py version_parser.py
│   ├─ compatibility/ rules.py profiles.py engine.py
│   ├─ diagnostics/   findings.py engine.py smoke_tests.py
│   ├─ installers/    planner.py executor.py verifier.py adapters/{base.py,apt.py}
│   ├─ configuration/ store.py validator.py backup.py
│   ├─ persistence/   snapshots.py action_log.py
│   ├─ services/      scan_service.py doctor_service.py install_service.py config_service.py report_service.py
│   └─ ui/ (STRETCH)  app.py pages/{overview.py,toolchain.py,diagnostics.py}
├─ tests/ unit/ integration/ fixtures/ conftest.py
└─ .github/workflows/tests.yml     templates/Dockerfile.demo
```

## 3. Main flows
**scan:** catalogue → for each tool: `executable_finder` (config override → PATH `shutil.which` → known dirs) → `CommandRunner` runs version args → `version_parser` → `ToolDetection` (states: FOUND / MISSING / BROKEN / UNPARSEABLE). Multiple candidates are all reported; the first valid one is "active".
**doctor:** scan → `CompatibilityEngine.assess` (rules; default UNVERIFIED) → `smoke_tests` for each FOUND tool that defines one → `CapabilityEngine` per profile (Ready/Degraded/Blocked/Not-applicable) → `DiagnosticEngine` creates findings with evidence → snapshot saved → report.
**install / upgrade:** `InstallationPlanner.create_plan` (preflight: host supported? package manager present? package allowlisted? `apt-cache policy` Candidate exists? already satisfied → NO_OP) → show plan → approval (prompt or `--yes`) → `InstallationExecutor` runs argument-list commands with streamed output → `EnvironmentVerifier` rescans + smoke test → `OperationResult` → action log entry.
**config:** `ConfigStore` loads/validates; `set-path` validates the executable and that its version probe works, then atomic write + backup. `environment.build_child_env()` returns a COPY of `os.environ` with configured tool dirs prepended — never mutates the parent or the OS.

## 4. Operation state machine
```
CREATED → PREFLIGHT → AWAITING_APPROVAL → RUNNING → VERIFYING → SUCCEEDED
              │              │                │          └────→ FAILED | PARTIAL
              ├→ NO_OP (already satisfied)    ├→ FAILED   (PARTIAL = command ok, verification failed)
              └→ REFUSED (preflight)          └→ CANCELLED (Ctrl-C / timeout)
```
Valid transitions are encoded in one dict and unit-tested; every transition is logged with a timestamp. **SUCCEEDED requires post-verification pass.**

## 5. Capability verdict algorithm
For profile P with required R and optional O, given install_source S:
1. If S not in P.applicable_install_sources → `NOT_APPLICABLE` (with documented reason).
2. If any tool in R is MISSING or BROKEN, or its smoke test FAILED → `BLOCKED`.
3. Else if any tool in O is MISSING/BROKEN, or any R tool has an UNSUPPORTED rule verdict → `DEGRADED`.
4. Else `READY`. (`UNVERIFIED` compatibility never lowers readiness; it adds an INFO finding.)
Every verdict lists the check ids that produced it (traceability). No numeric scores.

## 6. Exit codes (CLI)
`0` success/ready · `10` degraded · `20` blocked · `2` usage error · `3` operation failed · `4` operation cancelled · `1` unexpected error.

## 7. CLI surface (MVP)
```
envdoctor scan [--json]
envdoctor doctor [--profile ID] [--install-source native|flatpak|docker|unknown] [--json|--md] [--out FILE] [--redact/--no-redact]
envdoctor smoke [--tool ID]
envdoctor check-updates [--json]
envdoctor plan install|upgrade TOOL [--json]          # never changes the system
envdoctor install TOOL [--yes] [--force]              # plan → prompt → run → verify
envdoctor upgrade TOOL [--yes]
envdoctor config show | set-path TOOL PATH | unset-path TOOL | validate
envdoctor history [--last N]
envdoctor diff [--a FILE --b FILE]                    # default: last two snapshots
envdoctor report --format json|md [--out FILE]
envdoctor --version
```
Env var `ENVDOCTOR_HOME` overrides config/data dirs (tests, Docker).

## 8. Persistence (no database)
`platformdirs` dirs: `config.json` (+ `config.json.bak.<ts>`, keep 5), `snapshots/<ts>.json`, `actions.jsonl` (append-only; one JSON object per event; flushed per line). Writes are atomic (temp file in same dir + `os.replace`). Exports pass through `redact()` (home → `~`, username removed).

## 9. Optional thin GUI (STRETCH — only after all CLI gates pass)
PyQt6 as optional extra (`pip install .[gui]`). Three pages: Overview (readiness per profile), Toolchain (table + detail), Diagnostics (findings + log pane). Calls the same services in a `QThread` worker; for installs, stream output lines to the log pane via signals. No logic in widgets. Acceptance: window opens, scan runs without freezing, findings match CLI JSON. If this isn't done by the end of Day 4 morning, cut it.

## 10. Extension points (for the design doc)
`PackageManagerAdapter` (add dnf/winget/brew) · `ToolSpec` entries (add tools without code) · compatibility rules JSON · profile JSON · future integration with the FOSSEE Tool Manager (adapter, NOT built).

## 11. Design decisions and why
| Decision | Why | Rejected alternative |
|---|---|---|
| Declarative JSON catalogue | tool facts reviewable by maintainers; no code change to add tool | hardcoded per-tool classes |
| Parse output, not exit codes | verified ngspice rc=0 on malformed netlist | trust rc |
| apt only | testable end-to-end in Docker/CI; honest scope | multi-backend with no tests |
| JSON/JSONL not SQLite | zero deps, human-diffable, enough for MVP | SQLite |
| CLI first | task accepts CLI; testable; 4 days | full PyQt6 first |
| `unverified` default | refuses to invent compatibility | guessed min versions |
