# DIFFERENTIATION_AND_GAP_ANALYSIS
Rule: never claim a gap you haven't checked. Column "Existing" is from `EXISTING_FOSSEE_RESEARCH.md`. Fill the last column during Phase 0 by reading the source.

| Capability | Existing (evidence) | EnvDoctor | Gap confirmed? |
|---|---|---|---|
| Tool detection | Tool Manager `_which_native` + `dpkg -s` [V]; `Validation.py` `shutil.which` [V] | declarative catalogue, multi-source discovery, multiple candidates | **Confirmed gap** (declarative multi-source detection, candidate resolution vs single `which`) |
| Version detection | `ToolchainCheck.py` grabs raw `--version` string [V]; PR #588 `check_tool` ignores version parameter [V] | tool-specific regex, Debian version normalisation, `UNPARSEABLE` ≠ `MISSING` | **Confirmed gap** (robust regex normalisation vs raw unparsed string or ignored param) |
| Installation | PR #588 apt/dnf/zypper/pacman [V exists] | apt only, plan→approve→execute→verify, allowlist, idempotent | **Confirmed overlap** — do not claim novelty (focus on safety & verification) |
| Updates | "updating" in PR #588 and reports [V] | read-only `check-updates` + approved `upgrade` | **Confirmed overlap** |
| Runtime validation | `ToolchainCheck.py` checks file presence + code models [V]; PR #588 `check_tool` [V] | executes tool; exit code + functional output parse | **Confirmed gap** (functional execution check vs file existence) |
| **Simulation smoke test** | `ghdl_smoke` tests compiler analyze/elaborate only [V]; no ngspice/verilator simulation tests exist [V] | ngspice voltage divider, GHDL compile/run, Verilator lint + negative controls | **Confirmed gap** (genuine simulation execution with output validation and negative controls) |
| **Compatibility model** | `ToolchainCheck.py` maps tools to flows [V]; no version compatibility engine exists [V] | evidence-labelled rules; `unverified` default | **Confirmed gap** (formal compatibility engine with evidence labels) |
| **Capability profiles** | "Quick Setup modes" Analog/Digital/Mixed [V]; `ToolchainCheck.py` flows [V] | readiness verdicts (READY/DEGRADED/BLOCKED/N-A) per workflow with traceable evidence | **Partial overlap confirmed** (modes exist, but formal readiness states with evidence are novel) |
| **Drift / snapshots** | none found in eSim or PR #588 [V] | snapshot JSON + `diff` | **Confirmed gap** |
| **Shareable diagnostics** | `ToolchainCheck.py` text report and GUI dialog [V]; no export/redaction [V] | redacted JSON/Markdown report | **Partial overlap confirmed** (basic report exists; redacted shareable JSON/MD is novel) |
| Install-source awareness | none found in eSim or PR #588 [V] | Flatpak ⇒ NGHDL/Makerchip/SKY130 "not applicable", not "broken" | **Confirmed gap** |
| Config/path management | `~/.esim/esim.ini` and `~/.nghdl/config.ini` [V] | validated, atomic, backed-up user config, child-env overlay | **Confirmed overlap** (path storage exists; atomic write/backup/overlay differs) |
| GUI | PyQt6 embedded in PR #575/#588 [V] | none in MVP | n/a — deliberately not competing |

## Positioning statement (put in README and design doc)
"EnvDoctor does not replace eSim's Tool Manager. It adds a verification and compatibility-assurance layer: it decides whether an environment is *actually capable* of running eSim workflows, explains failures with evidence, and verifies every install/update it performs."

## Honest risks to the differentiation
1. `src/maker/ToolchainCheck.py` already checks tool presence, code-model existence, and flow gating (`SIMULATION`, `VERIFIER`, `DCOSIM`, `NGVERI`, `NGHDL`). However, it performs NO simulation smoke tests (no ngspice circuit run, no Verilator lint negative controls, no GHDL runtime simulation), has no version comparison engine, and does not install or update tools.
2. PR #588 provides cross-distro package management (apt, dnf, yum, pacman) and GUI embedding, but its `check_tool` ignores version parameters, has no smoke verification, and no drift tracking.
3. Evaluators may value a working install/update more than "assurance". That's why install/update/config are all MVP and must work reliably.
4. Mentors know this code. Do not oversell novelty; demonstrate precise understanding of existing components (`ToolchainCheck.py`, `Validation.py`, `tool_manager_linux.py`).
