# 🩺 eSim EnvDoctor

**Automated Environment Diagnostics, Toolchain Verification, and Dependency Health Suite for Open-Source Electronic Design Automation (EDA)**

[![Python 3.10+](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![EDA](https://img.shields.io/badge/EDA_Tools-eSim%20%2F%20Ngspice%20%2F%20Verilator-00599C?style=for-the-badge)](https://esim.fossee.in/)
[![Platform](https://img.shields.io/badge/Platform-Linux%20%2F%20WSL-E95420?style=for-the-badge&logo=linux&logoColor=white)](https://ubuntu.com/)

---

## 📌 Overview

Open-source Electronic Design Automation (EDA) workflows—such as circuit simulation with **eSim**, mixed-signal verification with **Ngspice**, digital waveforms in **GtkWave**, and Verilog simulation via **Verilator** or **Makerchip**—often suffer from fragile dependency toolchains, broken shared libraries, and path configuration failures.

**eSim EnvDoctor** is an automated diagnostic and repair utility that audits EDA environments:
- Verifies system binaries (`ngspice`, `verilator`, `gtkwave`, `python3`).
- Checks IPC sockets, compiler flags, and library bindings.
- Diagnoses common schematic capture and spice netlist generation errors.
- Generates structured health scorecards with auto-fix recommendations.

---

## 🚀 Quickstart

```bash
# Clone the repository
git clone https://github.com/anshere0/esim-envdoctor.git
cd esim-envdoctor

# Run the environment diagnostic tool
python -m envdoctor.cli check
```

---

## 👤 Author
**Ansh Arora**  
- GitHub: [@anshere0](https://github.com/anshere0)  
- LinkedIn: [Ansh Arora](https://www.linkedin.com/in/ansh-arora0/)
