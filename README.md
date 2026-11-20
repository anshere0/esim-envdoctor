# eSim EnvDoctor
*Verification-first environment doctor for eSim's external toolchain.* FOSSEE Winter Internship 2026 — Screening Task 5 (Tool Manager).

> Status: skeleton README. Replace every `<FILL>` with **real** results you produced. Do not claim anything you did not run.

## What it is
EnvDoctor detects eSim's external tools (Ngspice, KiCad, GHDL, Verilator, OpenModelica, Python), checks they **actually work** with real smoke tests, explains problems with evidence, and can safely install/upgrade tools (Ubuntu/apt) with plan → approval → execution → verification. It complements eSim's existing Tool Manager (FOSSEE/eSim PRs #534, #575, #588); it does not replace it.

## FOSSEE Task 5 coverage
| Requirement | Implemented as |
|---|---|
| 1 Installation | `envdoctor plan/install` (apt, Ubuntu) with post-install verification, idempotent |
| 2 Updates | `envdoctor check-updates`, `envdoctor upgrade` |
| 3 Configuration | `envdoctor config …` (validated paths, atomic writes, backups, child-env overlay) |
| 4 Dependency checker | `envdoctor doctor` capability profiles → Ready/Degraded/Blocked + findings |
| 5 UI + log | CLI + `envdoctor history` (JSONL action log) |

## Quick start (Ubuntu 24.04 / WSL2)
```bash
git clone <this repo> && cd esim-envdoctor
python3 -m venv .venv && source .venv/bin/activate
pip install -e .[dev]
envdoctor scan
envdoctor doctor --profile spice_engine
envdoctor plan install ngspice          # shows what WOULD happen, changes nothing
sudo -v && envdoctor install ngspice     # asks for approval, installs, verifies (5.0 V divider test)
```
### Clean-environment demo (Docker)
```bash
docker build -f templates/Dockerfile.demo -t envdoctor-demo .
docker run --rm -it envdoctor-demo
# inside:  envdoctor doctor --profile spice_engine   → BLOCKED
#          envdoctor install ngspice --yes           → SUCCEEDED (verified)
#          envdoctor install ngspice --yes           → NO_OP (idempotent)
```

## Commands
`scan · doctor · smoke · check-updates · plan · install · upgrade · config · history · diff · report` — see `docs/ARCHITECTURE.md` §7. Exit codes: 0 ready, 10 degraded, 20 blocked, 2 usage, 3 operation failed, 4 cancelled.

## Design in 6 lines
Declarative catalogue (`config/tool_catalog.json`) → scanner → compatibility rules (default **unverified**, evidence-backed only) → capability verdicts → findings → reports. Mutations: plan → approve → execute → verify. Details: `docs/DESIGN.md`, `docs/ARCHITECTURE.md`, `docs/SECURITY_MODEL.md`.

## Testing
```bash
pytest -m "not integration and not stress"     # unit
pytest -m integration                           # needs ngspice, ghdl, verilator installed
pytest -m stress
ruff check
```
### Verification evidence  <FILL>
| Date | Environment | Command | Result |
|---|---|---|---|
| <FILL> | <FILL: lsb_release -a, tool versions> | `pytest …` | <FILL: counts> |

## Limitations (honest)
- Installation/upgrade implemented for Ubuntu **apt only**; Windows/macOS: detection and smoke tests only (Windows untested).
- KiCad and OpenModelica are **not** auto-installed (version eSim requires is unverified / needs upstream repo).
- No tool-version bounds are enforced: none were verified from official sources (`config/compatibility_rules.json`); results show `unverified`.
- `kicad-cli` smoke test checks only version output.
- NGHDL/Makerchip/SKY130/IHP detection is out of scope.
<FILL: add anything you discover>

## Relationship to the existing Tool Manager
See `docs/EXISTING_FOSSEE_RESEARCH.md` and `docs/DIFFERENTIATION_AND_GAP_ANALYSIS.md`.

## License
GPL-3.0-or-later (same family as eSim).
