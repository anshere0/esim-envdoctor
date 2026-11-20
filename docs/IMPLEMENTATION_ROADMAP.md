# IMPLEMENTATION_ROADMAP — 19 → 23 Nov 2026 (brutally realistic)
Budget ≈ 10–12 productive hours/day. Each day ends with a git tag and an updated `CLAUDE_HANDOFF.md`. **Hard rule: no new feature until the previous gate passes.**

## Day 1 — Thu 19 Nov: foundation + discovery (Gate G1, G2)
- [ ] Repo, `pyproject.toml`, CI skeleton, copy pack, `AGENTS.md` in root (45 min)
- [ ] Phase 0: clone FOSSEE/eSim read-only; read `src/projManagement/Validation.py`, `Ubuntu/install-eSim.sh`, `nghdl/install-nghdl.sh`; check PR #588 status/branch; fill gap-analysis last column; record installer tool versions as rules (≈ 2 h)
- [ ] domain models/enums, `CommandRunner`, catalogue loader, version parser + all fixtures, scanner, `scan` command
Deliverable: `envdoctor scan --json` correct on your machine; parser tests green.

## Day 2 — Fri 20 Nov: compatibility, capabilities, smoke tests (Gate G3)
- [ ] rules engine (default UNVERIFIED), profiles, capability verdicts, findings
- [ ] smoke tests: ngspice (+negative), ghdl, verilator, kicad version-only
- [ ] `doctor`, `smoke`, snapshot save, JSON + Markdown report, redaction
Deliverable: `envdoctor doctor` gives Ready/Degraded/Blocked with evidence.

## Day 3 — Sat 21 Nov: install, update, config (Gates G4, G5) — the day that decides the submission
- [ ] planner (apt policy parse, allowlist, idempotency), executor (streaming, timeout, cancel), verifier, state machine, action log, lock file
- [ ] `plan`, `install`, `check-updates`, `upgrade`, `history`
- [ ] config store/validator/backup/atomic write, `config` commands, env overlay
- [ ] Docker demo script: BLOCKED → install ngspice → verified
Deliverable: end-to-end install + verify in a clean Ubuntu 24.04 container.

## Day 4 — Sun 22 Nov: polish, optional GUI, CI, docs (Gates G6, G7)
- Morning: stress tests (200k lines), config crash test, `diff`, lint, CI green on both OS.
- Midday decision: if all gates green ⇒ thin GUI (≤ 3 h, hard stop); else skip.
- Afternoon: README from clean environment, `docs/DESIGN.md`, screenshots, record video (5–10 min).
Deliverable: repo complete; demo video uploaded.

## Day 5 — Mon 23 Nov: submit (deadline day)
- [ ] 08:00 fix only critical bugs; re-read both FOSSEE pages for changes
- [ ] Verify private repo + both collaborators; fresh-clone test
- [ ] Send email by **noon** (deadline time unspecified) using the template in file 01
- [ ] Fill the registration form if not done (do it on Day 1!)

## Cut ladder (drop in this order when behind)
1. Thin GUI → 2. `diff`/snapshot compare → 3. Markdown report (keep JSON) → 4. `upgrade` execution (keep `check-updates`) → 5. Windows CI job → 6. `kicad` smoke. **Never cut:** scanner, version parser, ngspice smoke test, apt install + verify, config, README, design doc, tests, video.

## MVP vs advanced
MVP: everything in Days 1–3 + README + design doc + video. Advanced: GUI, diff, Markdown report, Windows CI, Docker image.

## Risks and mitigations
| Risk | Mitigation |
|---|---|
| No Linux environment | Decide on Day-0: WSL2 / VM / Docker. Without it G3–G4 are impossible |
| Antigravity produces a monolith | AGENTS.md rules + phase prompts; review diffs; refuse files > 400 lines |
| KiCad apt version mismatch | `auto_install_allowed:false`; plan-only |
| Existing Tool Manager already smoke-tests | Phase 0 reading; adjust README claim |
| Run out of time | cut ladder |
| Can't explain code in interview | read `docs/INTERVIEW_PREP.md`; write the design doc yourself |
