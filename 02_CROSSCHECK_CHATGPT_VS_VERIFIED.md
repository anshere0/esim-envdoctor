# 02 — Cross-check: ChatGPT's plan vs. what I verified (19 Nov 2026)
Status key: ✅ verified by me · 🟡 plausible, not verified · ❌ wrong or unsupported · ✂ scope decision

| # | ChatGPT claim / choice | Status | Evidence / my decision |
|---|---|---|---|
| 1 | Task 5 has six requirement categories; any 2 required; prototype must show install + version check | ✅ | Live esim.fossee.in/internship |
| 2 | Use live subject "eSim Winter Internship - 2026 Submission Task 5" and add collaborator OfficialVarad | ✅ | Live page; ZIP PDF is stale (old Autumn subject, one collaborator) |
| 3 | FOSSEE already has a Tool Manager (PRs #534, #575, #588) | ✅ exists / 🟡 merge status | PR #534 (toolbar integration), #575 (embeds manager in main QTabWidget, `gui_fixed.py`), #588 (Linux backend, APT/DNF/Zypper/Pacman) all fetched. **Merge status NOT verified**; the README `src/` tree (fetched 19 Nov) lists no toolManager module, so it is not clearly on `master` |
| 4 | Five previous intern reports | 🟡 | Bhavya Bhardwaj and George S Thuruthippillil reports confirmed via search; other three not opened. I also found **2025 semester reports** (Pyae Sone Khant Aung, Nu Htoo Wai): Tool Manager has been a repeat task — evaluators have seen many |
| 5 | eSim 2.6 is current; Flatpak excludes NGHDL, Makerchip, SKY130 | ✅ | README: VERSION 2.6; Flatpak Limitations note. (README header still links "v2.5 Release" — inconsistent, ignore) |
| 6 | Native Linux support "Ubuntu 23.04, 24.04, 25.04, 26.04" | ❌ | README lists **24.04 LTS / 25.04 / 26.04 LTS**; 23.04 not listed. (INSTALL file fetch failed, so 🟡 if INSTALL says otherwise) |
| 7 | Git is an "Important" tool | ❌ | No README evidence that eSim needs Git at runtime. Demoted to `developer` tier |
| 8 | LLVM as a Tool Manager tool | 🟡 | Appears in intern reports only; not in README. Excluded from profiles |
| 9 | Ngspice voltage-divider smoke test | ✅ | I ran it: `ngspice -b` prints `v(out) = 5.000000e+00` (ngspice-42, Ubuntu 24.04) |
| 10 | "Check exit code, parse output" | ✅ **stronger** | Verified: a MALFORMED netlist makes ngspice-42 exit **0** with no `v(out)`. Output parsing is mandatory, exit code is insufficient |
| 11 | GHDL compile/elaborate/run test; Verilator `--lint-only` test | ✅ | Both run (GHDL 4.1.0, `--std=08`; Verilator 5.020). Added a Verilator negative control |
| 12 | Version parser must accept two-component GHDL `0.37` | 🟡 | Sensible regression test (reported by earlier interns); kept as a synthetic fixture |
| 13 | Parse versions with `packaging.version` | ✅ + trap | Real apt version is `42+ds-3build1` (not PEP 440). Parser must normalise Debian versions |
| 14 | `kicad-cli version` | 🟡 | Not run (KiCad not installed here). Treated UNVERIFIED |
| 15 | Windows dev environment assumed | 🟡 | Nothing you told me says this. Pack is platform-neutral; real install tests need Linux (WSL2/VM/Docker) |
| 16 | "Implement all six categories" | ✂ | Cut: official ask is any 2. Keep 1–5 lean, skip Req 6 beyond apt |
| 17 | Seven-page PyQt6 GUI, SQLite history, snapshot-compare UI, WinGet adapter | ✂ | Cut for 4-day deadline. CLI + JSON/JSONL. GUI = stretch. Snapshot **diff via CLI** kept (cheap) |
| 18 | "72/100 health score" mockup | ❌ | Contradicts its own rule against arbitrary percentages. Use Ready/Degraded/Blocked only |
| 19 | `ESimToolManagerAdapter` | ✂ | Don't build against code that may still be an unmerged PR. Document as future integration point only |
| 20 | Windows registry (`winreg`) discovery, MSYS2 overlay | ✂ | Windows install workflow is out of scope; keep interface + config overlay, no registry code in MVP |

## Corrections to MY earlier advice
1. I originally treated Task 5 as greenfield. It isn't — differentiation is now the core of the design.
2. I first suggested cutting update execution. **Wrong**: the official criteria say Functionality = "installation, updates, configuration". Update check + approved upgrade are back in the MVP; configuration handling is mandatory MVP too.
3. I said Windows might be your platform — unknown; removed.

## Where ChatGPT's plan is genuinely good (kept)
Capability graph instead of a flat tool list · three states Ready/Degraded/Blocked · `unverified` compatibility state · plan → approve → install → verify · idempotency · atomic config writes · argument lists not shell strings · operation state machine · environment drift report · evidence-backed rules.
