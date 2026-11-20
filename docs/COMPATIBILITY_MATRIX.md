# Compatibility Matrix for eSim Toolchain
*Generated from declarative facts in `config/compatibility_rules.json` and verified on Ubuntu 24.04 LTS.*

Legend:
- ✅ **Documented:** Explicitly specified in official FOSSEE eSim repository documentation or scripts.
- 👁 **Observed:** Directly verified by running the actual tool and validating outputs in our test environment.
- ❓ **Unverified:** Default state; no authoritative upstream SemVer bounds or verification exists.
- ➖ **Not Applicable:** Excluded by host environment or container runtime restrictions.

---

## 1. Host Platform Compatibility (Target eSim 2.6)

| Host Platform | Environment Type | Status | Evidence Level | Notes & Limitations |
|---|---|---|---|---|
| **Ubuntu 24.04 LTS** | Native / VM / WSL2 | Supported | ✅ Documented / 👁 Observed | Primary development target. Full two-phase install and smoke verification validated. |
| **Ubuntu 25.04 / 26.04** | Native | Supported | ✅ Documented / ❓ Unverified | Declared in eSim README; package candidate names unverified on future releases. |
| **Windows 10 / 11** | Native (cmd / PowerShell) | Supported | ✅ Documented / ❓ Unverified | EnvDoctor provides detection and version probing only. System mutations are disabled (`detect-only`). |
| **Linux via Flatpak** | Containerized Runtime | Supported | ✅ Documented / ➖ N/A | Supported for core workflows, but excludes NGHDL, Makerchip, and SKY130 PDK. |
| **Docker Container** | Headless Container | Supported | ✅ Documented / 👁 Observed | Verified using Ubuntu 24.04 minimal demo container (`templates/Dockerfile.demo`). |

---

## 2. Toolchain Inventory & Verification Evidence

| Tool | Role | Tier | Probing Command | Regex Parser Status | Ubuntu 24.04 Package | Verified Banner Output | Smoke Test Verification |
|---|---|---|---|---|---|---|---|
| **Ngspice** | Circuit Simulation | CRITICAL | `ngspice --version` | 👁 Observed | `ngspice` (42+ds-3build1) | `** ngspice-42 : Circuit level simulation program` | 👁 `voltage_divider.cir` yields `v(out) = 5.000000e+00` ($\pm 10^{-6}$) |
| **GHDL** | VHDL Simulation | CRITICAL | `ghdl --version` | 👁 Observed | `ghdl` (4.1.0+dfsg-0ubuntu2.1) | `GHDL 4.1.0 (Ubuntu 4.1.0+dfsg-0ubuntu2.1)` | 👁 `--std=08` compile & run `hello.vhd` emits `ENVDOCTOR_OK` |
| **Verilator** | Verilog Lint / Simulation | CRITICAL | `verilator --version` | 👁 Observed | `verilator` (5.020-1) | `Verilator 5.020 2024-01-01 rev (Debian 5.020-1)` | 👁 `lint_ok.v` passes; negative control `lint_bad.v` exits non-zero |
| **KiCad** | Schematic / PCB | CRITICAL | `kicad-cli version` | ❓ Unverified | `kicad` (Requires PPA) | Output format unverified across minor releases | ❓ Version check only; full canvas verification requires display server |
| **OpenModelica**| Multi-domain Modeling | SECONDARY | `omc --version` | ❓ Unverified | Upstream repository | Custom repo required | ❓ Unverified on stock Ubuntu repositories |
| **Python** | Scripting / Runner | UTILITY | `python3 --version` | 👁 Observed | System (`python3`) | `Python 3.12.3` | 👁 System runtime functional |
| **Git** | Version Control | UTILITY | `git --version` | 👁 Observed | `git` (2.43.0) | `git version 2.43.0` | 👁 Executable discovery and version extraction functional |

---

## 3. Tool Version Rules & Bounds Status

```
"tool_version_rules": []
```

> **Why this list is intentionally empty:**
> FOSSEE and eSim do not publish official machine-readable minimum or maximum SemVer compatibility bounds for external tools. Hardcoding guessed version bounds (e.g., claiming Ngspice must be $\ge 40$ or KiCad must be $== 7$) would violate the core engineering rule: **Never invent facts.**
>
> In EnvDoctor:
> - Every installed tool without an explicit rule reports `COMPAT_UNVERIFIED:<tool>` (an informational finding).
> - This alerts the user and maintainer honestly rather than presenting artificial warnings or false guarantees.
> - An informational PDK advisory note (`IHP_NGSPICE_NOTE`) is surfaced for users targeting the IHP Open Source PDK, which recommends building the latest Ngspice release with OSDI support.

---

## 4. Capability Profiles Mapping

| Profile ID | Target Workflow | Required Tools | Optional Tools | Applicable Install Sources | Behavior Under Flatpak |
|---|---|---|---|---|---|
| `spice_engine` | Standalone Ngspice circuit simulation | `ngspice` | `python` | `native`, `docker`, `unknown` | Supported |
| `analog` | Schematic capture and SPICE simulation | `kicad`, `ngspice` | `python` | `native`, `docker`, `unknown` | Supported |
| `digital` | VHDL & Verilog digital simulation | `ghdl`, `verilator` | `git` | `native`, `docker`, `unknown` | Supported |
| `mixed_signal` | Co-simulation (NGHDL / Makerchip / SKY130) | `ngspice`, `ghdl`, `verilator`, `python` | `kicad` | `native` | **NOT_APPLICABLE** (Documented upstream limitation) |
| `modeling` | Multi-physics equations modeling | `openmodelica`, `python` | `ngspice` | `native`, `docker`, `unknown` | Supported |
