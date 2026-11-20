# COMPATIBILITY_MATRIX (evidence-based; generated from `config/compatibility_rules.json`)
Legend: ✅ documented · 👁 observed (I ran it) · 🟡 reported only · ❓ unverified · ➖ not applicable

## Platform support for eSim 2.6 (source: FOSSEE/eSim README, 19 Nov 2026)
| Host | Status | Notes |
|---|---|---|
| Ubuntu 24.04 LTS | ✅ | native installer; EnvDoctor smoke tests 👁 here |
| Ubuntu 25.04 | ✅ | package names ❓ |
| Ubuntu 26.04 LTS | ✅ | package names ❓ |
| Windows 10/11 | ✅ | EnvDoctor: detection/smoke only, untested ❓ |
| Any Linux via Flatpak | ✅ | NGHDL, Makerchip, SKY130 PDK not included ⇒ `mixed_signal` is "not applicable" |
| Docker | ✅ | README; EnvDoctor demo image uses ubuntu:24.04 |

## Tool facts
| Tool | Version command | Regex status | Ubuntu 24.04 package | Real version seen | Smoke test |
|---|---|---|---|---|---|
| Ngspice | `ngspice --version` | 👁 | `ngspice` 42+ds-3build1 | ngspice-42 | 👁 voltage divider = 5.0 V |
| GHDL | `ghdl --version` | 👁 | `ghdl` 4.1.0+dfsg-0ubuntu2.1 | GHDL 4.1.0 | 👁 compile+run, marker ENVDOCTOR_OK |
| Verilator | `verilator --version` | 👁 | `verilator` 5.020-1 | Verilator 5.020 | 👁 lint ok + lint bad fails |
| Git | `git --version` | 👁 | `git` | 2.43.0 | none |
| Python | `python3 --version` | 👁 | — | 3.12.3 | none |
| KiCad | `kicad-cli version` | ❓ | `kicad` ❓ (may not be what eSim expects) | not run | version-only ❓ |
| OpenModelica | `omc --version` | ❓ | needs upstream repo | not run | none |

## Version bounds
**None recorded.** No official minimum/maximum for any tool was verified. The README only says (a) IHP PDK users should build the *latest* ngspice with OSDI via `ihp/install-ngspice-latest.sh`, and (b) the Tool Manager reports mention version selection. Phase-0 task: read `Ubuntu/install-eSim.sh` and `nghdl/install-nghdl.sh` in the 2.6 tag and record exact tool versions the installer installs, with line references, into `compatibility_rules.json` as `evidence_level: documented`.

## Known observations that affect design (👁, Ubuntu 24.04)
- ngspice exit code 0 on malformed netlist.
- apt version strings are not PEP 440 (`42+ds-3build1`).
- Distro ngspice is 42; eSim 2.6 release notes reportedly mention a newer ngspice (🟡 not verified) ⇒ potential mismatch ⇒ EnvDoctor reports `COMPAT_UNVERIFIED:ngspice` + `IHP_NGSPICE_NOTE`, never a guessed verdict.
