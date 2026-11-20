# EXISTING_FOSSEE_RESEARCH (verified 20 Nov 2026; labels: [V] verified by me, [R] reported by a source I only skimmed, [U] unverified)

## Official eSim repo (https://github.com/FOSSEE/eSim, master)
- [V] VERSION file says 2.6. Supported: Ubuntu 24.04 LTS/25.04/26.04 LTS (native installer), Windows 10/11, Docker, Flatpak (recommended for all Linux). Flatpak excludes NGHDL, Makerchip, SKY130 PDK.
- [V] Ubuntu 2.6 install: `Ubuntu/bootstrap.sh` (curl | bash, `ESIM_BRANCH=v2.6`) or `install-eSim.sh --install`; the README itself notes the `v2.6` tag availability depends on FOSSEE tagging.
- [V] `src/projManagement/Validation.py`: Checked in Phase 0. Validates project/subcircuit files (`.proj`, `.cir`, `.sub`, `.cir.out`). For tools, only implements `validateTool(toolName)` which checks `shutil.which(toolName) is not None`. No version checking or smoke testing.
- [V] README `src/` tree has no `toolManager` directory on `master`.
- [V] `nghdl/install-nghdl.sh` installs GHDL, Verilator, ngspice (nghdl-simulator 45.2), Icarus Verilog; `ihp/install-ngspice-latest.sh` builds latest ngspice with OSDI for the IHP PDK.
- [V] Tools named in README: KiCad, Ngspice, GHDL, Verilator, Makerchip, OpenModelica, NGHDL, SKY130, IHP PDK. Python deps in requirements.txt incl. PyQt6 >= 6.5.0.
- [V] Lead maintainer: Sumanto Kar (Eyantra698Sumanto). The two collaborator IDs you must add are the evaluators.
- [V] Discovered in `src/maker/ToolchainCheck.py`: A doctor module in eSim for simulation flows that checks existence of binaries and code models via `shutil.which` and `--version` string probing.

## Tool Manager pull requests
| PR | Title (as fetched) | What it contains | Merge status |
|---|---|---|---|
| #534 | feat(ui): Integrate Tool Manager into Top Toolbar & Polish UX | toolbar integration of the Tool Manager in eSim | [V] Merged into `feature/tool-manager-integration` by Sumanto Kar |
| #575 | refactor(ui): restore native layout and embed individual tool manager | embeds `ToolManagerGUI` (`gui_fixed.py`) into main `QTabWidget`; tabs "Quick Setup (Modes)", "Individual Tools", "Bulk Uninstall"; removes subprocess popup design | [V] Merged into `feature/tool-manager-integration` by Sumanto Kar |
| #588 | Refactoring and introducing tool manager for linux | Linux backend: check/install/update/uninstall; APT/DNF/Zypper/Pacman; `PACKAGE_MAP` | [V] Merged into `feature/tool-manager-integration` by Sumanto Kar on 2026-09-15 |

## Previous reports (static.fossee.in)
- [R] Tool Manager lifecycle covers installing, updating, verifying, removing KiCad, Ngspice, GHDL, Verilator, LLVM, Chocolatey on Windows/Linux (George S Thuruthippillil report).
- [R] Bhavya Bhardwaj (VIT Bhopal, Summer Fellowship 2026): PyQt6 migration, MSYS2-vs-WSL notes, native GUI integration.
- [R] Earlier: Tool Manager Reports 2025 (Pyae Sone Khant Aung; Nu Htoo Wai — PyQt5 GUI, Windows/Ubuntu standalone + integrated phases; Autumn-21/eSim-Tool-Manager repo with NSIS/Chocolatey/APT variants).
- [R] Bugs those reports document (use as regression-test ideas, not as verified facts): GHDL two-component version parse failure; MSYS2 runtime DLL path issues; large-output subprocess deadlock; false success indicators; repeated downloads.
- [U] Sparsh Khatwani, Eashan Hasija, Adarsh Satyam reports — not opened.

## Conclusion
Tool Manager = **install / uninstall / update UX, package maps, PyQt GUI**. Nothing in eSim `master` or PR #588 shows (a) functional smoke tests of simulators with output verification, (b) evidence-labelled compatibility reasoning, (c) capability-level Ready/Degraded/Blocked verdicts, (d) environment drift reports.

---

## Phase 0 findings (verified 20 Nov 2026 against eSim master and PRs)

### 1. What `src/projManagement/Validation.py` checks
- **Project & File Validation:**
  - `validateOpenproj(projDir)`: Checks for `.proj` anchor file (`len(find_anchors(..., 'proj')) >= 1`).
  - `validateNewproj(projDir)`: Checks whether `projDir` exists (`CHECKEXIST`) and checks for spaces in name via regex `r"\s"` (`CHECKNAME`), else `VALID`.
  - `validateKicad(projDir)`: Trivial check returning `projDir is not None`.
  - `validateCir(projDir, stem=None)`: Checks existence of `<stem>.cir` netlist file.
  - `validateSub(subDir, givenNum)`: Checks existence of `.sub` file and parses `.subckt` line to check port count against `givenNum`.
  - `validateCirOut(projDir, stem=None)`: Checks existence of `<stem>.cir.out` simulation output file.
  - `validateSubcir(projDir, fileName)`: Validates format of subcircuit files (starts with `.subckt <fileName>`, ends with `.ends <fileName>`).
- **Tool Validation:**
  - `validateTool(toolName)` (lines 187–190): Literally only does `return shutil.which(toolName) is not None`.
  - [V] **Confirmed:** `Validation.py` does NOT check tool versions, does NOT parse CLI outputs, does NOT execute tools, and does NOT perform any smoke or simulation tests.

### 2. Tool versions installed by `Ubuntu/install-eSim.sh` and `nghdl/install-nghdl.sh`
- **`Ubuntu/install-eSim.sh`**:
  - **KiCad:**
    - Line 720 (Ubuntu 23.04): `KICAD_SOURCE="ppa"; KICAD_PPA="kicad/kicad-9.0-releases"; KICAD_MIN_MAJOR=7`
    - Line 724 (Ubuntu 24.04): `KICAD_SOURCE="ppa"; KICAD_PPA="kicad/kicad-9.0-releases"; KICAD_MIN_MAJOR=9`
    - Line 728 (Ubuntu 25.04): `KICAD_SOURCE="universe"; KICAD_MIN_MAJOR=8`
    - Line 731 (Ubuntu 26.04): `KICAD_SOURCE="universe"; KICAD_MIN_MAJOR=9`
    - Lines 734–737: Ubuntu 22.04 rejected because apt ships "Verilator 4 and KiCad 6, but this eSim needs Verilator 5 and KiCad >= 7".
    - Lines 922–923: `sudo apt-get install -y --no-install-recommends kicad kicad-footprints kicad-libraries kicad-symbols kicad-templates`
    - Lines 926–928: Probes `dpkg-query -W -f='${Version}' kicad` for major version >= `KICAD_MIN_MAJOR`.
  - **NGHDL & ngspice:**
    - Lines 1006–1049: `installNghdl()` delegates directly to `nghdl/install-nghdl.sh --install` (line 1036). Line 1014 notes: *"NGHDL is NOT optional: it is the only step that provides ngspice (no apt line in this script installs a simulator)..."*.
  - **Python & Qt:**
    - Lines 837–841: Base system packages: `python3-full`, `python3-venv`, `python3-virtualenv`, `python3-pip`, `python3-psutil`, `python3-setuptools`, `python3-matplotlib`, `python3-numpy`, `python3-scipy`.
    - Lines 870–873: `PyQt6` and `QScintilla` via apt.
- **`nghdl/install-nghdl.sh`**:
  - **ngspice (custom nghdl-simulator build):**
    - Lines 111, 294: Shipped as `nghdl-simulator-source.tar.xz`, based on **ngspice-45.2** with baked-in patches (`patches/ngspice`), configured with `--prefix="$HOME/$nghdl/install_dir/"` (line 343) and symlinked to `/usr/bin/ngspice` (line 356) after purging system `ngspice` (line 353).
  - **GHDL:**
    - Lines 216–224: Installs via apt: tries `sudo apt-get install -y ghdl-llvm` (line 222), fallback to `sudo apt-get install -y ghdl-gcc` (line 224).
    - Line 229: Explicitly purges `ghdl-mcode` (`sudo apt-get purge -y ghdl-mcode`) because the mcode backend rejects `-Wl` flags needed to link the NGHDL socket server.
  - **Verilator:**
    - Line 189: `sudo apt-get install -y verilator` (apt package; line 11 notes Verilator >= 5 is required).
  - **Icarus Verilog:**
    - Lines 360–400: Compiles from `iverilog-source.tar.xz` or clones `https://github.com/steveicarus/iverilog.git` pinned post-v12 commit (line 94), configured with `--enable-libvvp` for `d_cosim` (ngspice ivlng adapter dlopens libvvp). Fallback: `sudo apt-get install -y iverilog` (line 428).

### 3. Tool Manager directory presence on master and PR branches
- **On `master`:**
  - [V] **Confirmed:** No `toolManager` directory exists in the `src/` tree or anywhere in the repository on `master`.
- **On pull requests / branches:**
  - [V] **Confirmed:** Pull Request #588 (*"Refactoring and introducing tool manager for linux"*) was merged by Sumanto Kar (`Eyantra698Sumanto`) on **2026-09-15T05:24:10Z** into branch `feature/tool-manager-integration` (head branch `tool_manager_linux`).
  - [V] **Confirmed:** PR #534 and PR #575 were also merged into `feature/tool-manager-integration`.
  - [V] **Confirmed:** On branch `feature/tool-manager-integration`, `src/toolManager/` exists and contains: `config.py`, `constants.py`, `gui_fixed.py`, `main.py`, `paths.py`, `platform_utils.py`, `registry.py`, `tool_manager_linux.py`, `tool_manager_windows.py`, `updater_gui.py`, `utils.py`.

### 4. Existing smoke / verification logic in eSim and PR #588
- **`Validation.py`**:
  - Contains zero smoke tests. `validateTool()` is only `shutil.which()`.
- **`Ubuntu/install-eSim.sh`**:
  - Verifies Python GUI imports inside venv: `import PyQt6.QtWidgets`, `import PyQt6.QtSvg`, `import PyQt6.Qsci` (lines 878–883).
  - Checks KiCad major version via `dpkg-query` (lines 891–894, 926–928).
  - Contains no simulator simulation execution tests.
- **`nghdl/install-nghdl.sh`**:
  - `ghdl_smoke()` (lines 204–211): Analyzes and elaborates a trivial entity `entity t is end entity; architecture a of t is begin end architecture;` via `ghdl -a t.vhdl && ghdl -e t`. Verifies only that the compiler backend runs without linker/compiler crashes. It does NOT run simulation (`ghdl -r`), does NOT parse simulation markers or output, and has no negative controls.
  - Post-install checks (lines 464–492): Verifies existence of binary `ngspice` (`[ -x ... ]`), presence of `ghdl.cm`, absence of `mcode` string in `ghdl --version`, and runs `ghdl_smoke()`.
- **`src/maker/ToolchainCheck.py`** (Discovered in `master` eSim repo):
  - Pre-flight diagnostic helper for simulation flows (SIMULATION, VERIFIER, DCOSIM, NGVERI, NGHDL).
  - Probes tool paths and runs `--version` / `-V` strings (e.g. `_run_version([binary, '--version'])`).
  - Checks for presence of code models (`ghdl.cm`, `ivlng*`) and `libvvp`.
  - [V] **Confirmed:** It does NOT run simulation smoke tests (no netlist simulation, no VHDL simulation, no Verilog lint/simulation). It only checks file existence and captures version strings.
- **PR #588 (`src/toolManager/tool_manager_linux.py`)**:
  - `check_tool(tool, version)`: Runs `_which_native(binary)` or `dpkg -s <tool>`. The `version` parameter is completely ignored.
  - No exit code or output verification, no simulation smoke tests, no capability readiness calculation.
