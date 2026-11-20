# PROJECT_BRIEF — eSim EnvDoctor
**One line:** a verification-first, capability-aware companion to eSim's Tool Manager that answers "can this machine actually run my eSim workflow, and if not, what exactly is wrong and how do I fix it safely?"

## Problem
eSim relies on external executables (Ngspice, KiCad, GHDL, Verilator, OpenModelica, …). Failures are often silent: tool present but wrong/broken, PATH wrong, install "succeeded" but binary doesn't run (earlier FOSSEE interns report false-success and version-parser bugs). Existing Tool Manager work focuses on install/uninstall UX; this project adds an **assurance layer**.

## Goals (map to FOSSEE Task 5)
| FOSSEE req | EnvDoctor feature | MVP? |
|---|---|---|
| 1 Install | `plan`/`install` via apt with approval + post-install verification + idempotency | MUST |
| 2 Update | `check-updates`, `upgrade` (same executor, `--only-upgrade`) | MUST |
| 3 Config | JSON config, path overrides, validation, atomic write + backup, env overlay | MUST |
| 4 Dependencies | capability profiles → Ready/Degraded/Blocked with evidence-backed findings | MUST |
| 5 UI + log | CLI (`scan/doctor/smoke/plan/install/upgrade/config/history/diff/report`), JSONL action log | MUST |
| 6 Optional | adapter interface; Ubuntu apt only | partial |
| Creativity | smoke tests incl. negative controls; drift diff; redacted shareable report | MUST (cheap) |
| GUI | thin PyQt6 viewer (3 pages) | STRETCH |

## Non-goals
Replacing the FOSSEE Tool Manager · Windows/macOS installers · web UI · cloud · AI features · SQLite · inventing version bounds · packaging for PyPI.

## Users
eSim students on Ubuntu/WSL; FOSSEE maintainers triaging "it doesn't simulate" reports (shareable JSON/Markdown report with redaction).

## Success criteria (what a reviewer can verify in 10 minutes)
1. Fresh Ubuntu 24.04 container: `envdoctor doctor --profile spice_engine` reports **Blocked** (ngspice missing).
2. `envdoctor install ngspice` shows plan → approval → install → version detected → voltage divider = 5.0 V → **SUCCEEDED**; second run is a **no-op** (idempotent).
3. `envdoctor doctor --json` and `--md` produce redacted reports; `envdoctor diff` shows what changed.
4. `pytest` green; CI green on Ubuntu; Windows job green for unit tests.
5. README steps reproduce all of the above.

## Constraints
Deadline 23 Nov 2026; solo; AI-assisted; Python ≥3.10; must be defensible line-by-line in an interview.
