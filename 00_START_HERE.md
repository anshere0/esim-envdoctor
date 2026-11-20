# 00 — START HERE: eSim EnvDoctor build pack
Analysis date: 19 Nov 2026. Deadline: **23 Nov 2026** (registration AND submission close). Task: eSim **Screening Task 5 – Tool Manager**.

## The verdict in 8 lines
1. Build **eSim EnvDoctor**: a CLI-first, verification-focused companion to FOSSEE's existing Tool Manager.
2. FOSSEE already has Tool Manager work (PRs #534, #575, #588 in FOSSEE/eSim; several previous intern reports, 2025 and 2026). A generic "installer GUI" will look like a copy. Your differentiator is **proof that tools actually work** (real smoke tests), **evidence-labelled compatibility**, and **safe plan → approve → install → verify**.
3. It still satisfies the official task: Requirements 1 (install), 2 (update), 3 (configuration), 4 (dependency checker), 5 (CLI + action log). The task only demands any 2, and the prototype must show install + version check.
4. Evaluation criteria are Functionality (installation, updates, configuration), Design, Documentation, Creativity, Code Quality. This pack is built to score on all five.
5. Real install backend = **apt on Ubuntu only**. Windows = detection and smoke tests, no installer (say so honestly).
6. GUI is **optional stretch** (task allows "command-line or graphical"). Do not start it before the CLI passes every gate.
7. Everything uncertain is labelled UNVERIFIED. The compatibility rules file is deliberately empty of version bounds.
8. Four days is tight. The cut ladder in `docs/IMPLEMENTATION_ROADMAP.md` tells you exactly what to drop.

## What I verified myself (19 Nov 2026) vs. what I did not
VERIFIED: live FOSSEE + eSim internship pages (full Task 5 text, dates, subject line, collaborators); FOSSEE/eSim README (platforms, Flatpak limits, tool list, version 2.6); PRs #534, #575, #588 exist and describe a Tool Manager; **ngspice, GHDL, Verilator smoke tests actually run on Ubuntu 24.04** (outputs saved in `tests/fixtures/`).
NOT VERIFIED: whether PRs #534/#575/#588 are merged (the README's `src/` tree does not list a toolManager module); contents of `src/projManagement/Validation.py`; the eSim INSTALL file (fetch failed); the 5 intern reports in full; KiCad's real CLI output; Ubuntu 25.04/26.04 package names; Windows anything.

## Read / use in this order
| # | File | Why |
|---|---|---|
| 1 | `01_FOSSEE_REQUIREMENTS_CHECKLIST.md` | Every FOSSEE rule, date, deliverable, email template |
| 2 | `02_CROSSCHECK_CHATGPT_VS_VERIFIED.md` | What ChatGPT got right/wrong |
| 3 | `docs/PROJECT_BRIEF.md` | What you are building and why |
| 4 | `docs/EXISTING_FOSSEE_RESEARCH.md` + `docs/DIFFERENTIATION_AND_GAP_ANALYSIS.md` | Honest overlap analysis |
| 5 | `docs/ARCHITECTURE.md`, `docs/DATA_MODELS.md` | The design Antigravity must follow |
| 6 | `config/*.json` | Declarative catalogue, profiles, compatibility rules |
| 7 | `docs/SECURITY_MODEL.md`, `docs/TESTING_STRATEGY.md`, `docs/COMPATIBILITY_MATRIX.md` | Rules and acceptance tests |
| 8 | **`AGENTS.md`** | THE master prompt for Antigravity (put in repo root) |
| 9 | `docs/ANTIGRAVITY_PHASE_PROMPTS.md` | Copy-paste prompts, one per phase |
| 10 | `docs/IMPLEMENTATION_ROADMAP.md` | Hour-level plan, gates, cut ladder |
| 11 | `docs/DEMO_SCRIPT.md`, `docs/INTERVIEW_PREP.md` | Video and interview |
| 12 | `CLAUDE_HANDOFF.md` | Keep updated; paste into any fresh Claude/Antigravity session |
| 13 | `README.md`, `templates/` | Repo README skeleton, pyproject, CI, Dockerfile |
| 14 | `examples/smoke/`, `tests/fixtures/` | Real captured outputs and smoke-test sources |

## Decisions locked (do not reopen without a reason)
D1 Name `eSim EnvDoctor`, CLI `envdoctor`, package `esim_envdoctor`.
D2 CLI-first; PyQt6 GUI is stretch (thin, 3 pages, optional extra).
D3 Only real installer: apt (Ubuntu). `auto_install_allowed:false` for KiCad (version unverified) and OpenModelica.
D4 Python >= 3.10. Runtime deps: `packaging`, `platformdirs`. Everything else stdlib.
D5 JSON files for config/snapshots/history, JSONL for the action log. **No SQLite, no web server, no cloud, no AI features.**
D6 Compatibility defaults to `unverified`. Only evidence-backed rules.
D7 Never trust exit codes alone (ngspice returns 0 on a malformed netlist — verified).
D8 License GPL-3.0-or-later (matches eSim's GPL-3.0; easy to upstream).
D9 All commands are argument lists, `shell=False`, allowlisted tools/packages.
D10 Private repo; add BOTH collaborators: `Eyantra698Sumanto` and `OfficialVarad`.

## Day-0 checklist (do now, 30 minutes)
- [ ] Decide your Linux test environment: WSL2 Ubuntu 24.04, a VM, or Docker. Tell Antigravity which. (You didn't say; I do not assume Windows.)
- [ ] `python3 --version` >= 3.10.
- [ ] Create the private GitHub repo `esim-envdoctor`; add both collaborators now.
- [ ] Copy this pack's contents into the repo root (keep `AGENTS.md` at the root).
- [ ] Open Antigravity, point it at the repo, paste Phase 0 prompt.
- [ ] Register on the FOSSEE Google Form (link in the checklist). Registration closes 23 Nov.
