# CLAUDE_HANDOFF (keep < 2,000 tokens; update after every phase)
Updated: 20 Nov 2026 (Phase 1 complete) · Deadline: 23 Nov 2026

## Purpose
eSim EnvDoctor — CLI-first verification/compatibility/repair companion to eSim's Tool Manager. FOSSEE Winter Internship 2026, Screening Task 5. Must show install + version check; covers reqs 1–5.

## Positioning
Complements (not replaces) existing Tool Manager (PRs #534/#575/#588 merged into `feature/tool-manager-integration`). Differentiators: functional smoke tests with negative controls, evidence-labelled compatibility (default UNVERIFIED), capability verdicts (Ready/Degraded/Blocked/N-A), plan→approve→install→verify, drift diff, redacted reports.

## Locked decisions
CLI-first (GUI stretch) · apt-only installer (Ubuntu) · Windows detect-only · JSON/JSONL no SQLite · deps: packaging, platformdirs · Python ≥3.10 · GPL-3.0-or-later · shell=False + allowlist · exit codes alone never trusted · KiCad/OpenModelica not auto-installed · private repo + collaborators Eyantra698Sumanto & OfficialVarad · email subject "eSim Winter Internship - 2026 Submission Task 5".

## Verified facts (Ubuntu 24.04 & eSim source)
- ngspice-42: `--version`; `-b` prints `v(out) = 5.000000e+00`; malformed netlist ⇒ rc 0, no v(out).
- GHDL 4.1.0 (`--std=08` a/e/r ok, marker ENVDOCTOR_OK). Verilator 5.020 (`--lint-only`; bad file ⇒ `%Error`, non-zero). dpkg version `42+ds-3build1`.
- eSim VERSION 2.6. Ubuntu 24.04/25.04/26.04, Windows 10/11, Flatpak lacks NGHDL/Makerchip/SKY130.
- PRs #534, #575, #588: All merged into `feature/tool-manager-integration` by Sumanto Kar. No `src/toolManager` on `master`.
- `Validation.py`: `validateTool()` is only `shutil.which()`. No version check, no smoke test.
- `install-eSim.sh` & `install-nghdl.sh`: KiCad 8/9 (apt), custom ngspice-45.2, ghdl-llvm/gcc (purges mcode), Verilator (>= 5), Icarus Verilog.
- `src/maker/ToolchainCheck.py`: Simulation flow doctor on `master`, probes presence and raw `--version`, but no simulation runs or repair/install logic.
UNVERIFIED: `kicad-cli` output; Ubuntu 25.04/26.04 package names; Windows tool behavior; eSim minimum tool version requirements.

## Status (tick as done)
- [x] Phase 0 scaffold + research  - [x] P1 domain/runner/parser  - [ ] P2 scanner/scan  - [ ] P3 compat/capabilities
- [ ] P4 smoke/doctor/reports  - [ ] P5 config  - [ ] P6 install/upgrade/updates  - [ ] P7 hardening/CI/diff
- [ ] P8 GUI (optional)  - [ ] P9 docs  - [ ] Docker demo run by owner  - [ ] Video  - [ ] Email sent  - [ ] Form submitted

## Tests: 18 passed, 0 failures (version parser, command runner, catalog); ruff clean.
## Environment: Docker on host (Ubuntu 24.04 container for Linux integration tests & demos).
## Blockers: None.
## NEXT TASK: Phase 2 — Scanner + scan (docs/ANTIGRAVITY_PHASE_PROMPTS.md)
