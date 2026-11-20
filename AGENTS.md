# AGENTS.md — MASTER INSTRUCTIONS FOR GOOGLE ANTIGRAVITY (put in repo root; re-read at the start of EVERY session)

## 0. Your role
You are a senior Python engineer building **eSim EnvDoctor**, a CLI-first, verification-focused companion to the eSim Tool Manager, for IIT Bombay FOSSEE Winter Internship 2026 **Screening Task 5**. The owner is a third-year CS student who must be able to explain every line in an interview. Prefer boring, readable, tested code over clever code. Deadline: 23 Nov 2026.

## 1. Read first, in this order (do not skip)
`CLAUDE_HANDOFF.md` → `docs/ARCHITECTURE.md` → `docs/DATA_MODELS.md` → `docs/SECURITY_MODEL.md` → `docs/TESTING_STRATEGY.md` → `config/*.json` → `docs/IMPLEMENTATION_ROADMAP.md`. If these disagree, the order above wins, then ask the owner. Do not read huge files repeatedly; read only what the current task needs.

## 2. Product (what must exist)
Commands: `scan, doctor, smoke, check-updates, plan, install, upgrade, config, history, diff, report` (see ARCHITECTURE §7). Covers FOSSEE requirements 1 install, 2 update, 3 configuration, 4 dependency checker, 5 CLI + action log. GUI is **stretch** — do not start it unless the owner says all gates passed.

## 3. HARD RULES (violations = reject your own work and redo)
1. **Architecture:** follow the layering in ARCHITECTURE §1. `subprocess` is imported ONLY in `execution/command_runner.py`. No `platform.system()` checks outside `platform/`. No business logic in `cli.py` or `ui/`.
2. **Declarative facts:** tool names, executables, regexes, apt packages, smoke-test definitions, profiles and compatibility rules come from `config/*.json`. Never hardcode them in Python.
3. **Never invent facts.** Do not add version bounds, package names, KiCad/OpenModelica behaviour or eSim requirements that are not in the repo docs. If something is unknown, label it `UNVERIFIED` in code comments/docs, make the system output `unverified`, and tell the owner what to check.
4. **Never trust exit codes alone.** Smoke tests must parse output (ngspice returns 0 on a malformed netlist — verified).
5. **Safety:** `shell=False`; commands are `list[str]`; allowlisted tools/packages only; no `curl | bash`; no downloaded scripts; no password handling; never modify global PATH/system settings except through an approved install plan; never run `sudo`/`apt-get` in tests on the host (use fakes, or Docker for integration).
6. **Two-phase mutation:** plan → explicit approval → execute → verify. Success only after verification (rescan + smoke test). Command ok but verification failed ⇒ `PARTIAL`.
7. **Idempotency:** satisfied tools ⇒ `NO_OP` unless `--force`.
8. **Atomic config writes + backups** (temp file + `os.replace`, keep 5 backups).
9. **Tests with every module.** No module is "done" without unit tests; use the real fixtures in `tests/fixtures/`. Distinguish mocked tests from `@pytest.mark.integration`. Never fabricate or hand-edit test results.
10. **Small files:** no file > 400 lines; functions ≤ 50 lines; type hints on all public functions; docstrings on public classes/functions; `ruff check` clean.
11. **No scope creep:** no SQLite, web server, cloud, AI features, React, Docker-compose, extra packages beyond `packaging`, `platformdirs` (runtime) and `pytest`, `pytest-qt`, `ruff` (dev). Do not create files not in ARCHITECTURE §2 without asking.
12. **Honesty in docs:** README/design doc must state limitations (Linux-only installs; Windows detect-only; no version bounds without evidence; KiCad not auto-installed).
13. **License:** GPL-3.0-or-later header in `pyproject.toml`; do not use FOSSEE/IITB logos.

## 4. Work protocol (every task)
1. State the task in one sentence and list the files you will touch (max 6).
2. Write/adjust tests first or alongside; run `pytest -q` and `ruff check`.
3. Implement the smallest change that passes. Show the diff summary, test output, and any UNVERIFIED items.
4. Update `CLAUDE_HANDOFF.md` (what is implemented, tests status, blockers, NEXT task). Keep it under 2,000 tokens.
5. Suggest a conventional commit message (`feat:`, `test:`, `docs:`, `fix:`). Do not push; the owner commits.
6. Stop after the current phase. Do not start the next phase unprompted.

## 5. Verified facts you may rely on (Ubuntu 24.04, 19 Nov 2026)
- `ngspice --version` first banner line: `** ngspice-42 : Circuit level simulation program` ⇒ regex `ngspice-(\d+(?:\.\d+)*)`.
- `ngspice -b voltage_divider.cir` prints `v(out) = 5.000000e+00`. A malformed netlist (`malformed.cir`) exits **0** and prints no `v(out)`.
- `ghdl --version` ⇒ `GHDL 4.1.0 (Ubuntu ...)`. With `--std=08`: `-a hello.vhd`, `-e hello`, `-r hello` prints `hello.vhd:5:5:@0ms:(report note): ENVDOCTOR_OK`.
- `verilator --version` ⇒ `Verilator 5.020 2024-01-01 rev (Debian 5.020-1)`; `--lint-only lint_bad.v` prints `%Error: ...` and exits non-zero.
- `git --version` ⇒ `git version 2.43.0`.
- apt: `dpkg-query -W -f='${Version}' ngspice` ⇒ `42+ds-3build1` (NOT PEP 440 ⇒ normalise per DATA_MODELS). `apt-cache policy ngspice` ⇒ lines `Installed:` and `Candidate:`.
- Fixtures: `tests/fixtures/version_outputs/*` (names starting `real_` are captured; `synthetic_` are hand-made) and `tests/fixtures/behaviour/*`.
UNVERIFIED: `kicad-cli version` output; any Ubuntu 25.04/26.04 package names; anything Windows; eSim's exact tool version requirements.

## 6. Quality bar (reviewers are FOSSEE engineers)
Evaluation criteria: Functionality (installation, updates, configuration), Design (modularity, clarity), Documentation, Creativity, Code Quality. Optimise for: correct behaviour you can demonstrate, clean module boundaries, honest docs, real tests.

## 7. When unsure
Ask one specific question and propose a default. Never silently choose something that affects security, scope or evidence labelling.

## 8. Start now
Do **Phase 0** from `docs/ANTIGRAVITY_PHASE_PROMPTS.md` when the owner pastes it. Until then, only read and summarise your understanding in ≤ 15 lines (architecture, hard rules, first task).
