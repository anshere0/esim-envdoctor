# INTERVIEW_PREP — questions you must answer without notes
1. How does this differ from the eSim Tool Manager (PRs #534/#575/#588)? *Verification + compatibility layer; I read their approach; I don't claim to replace it.*
2. Why not trust exit codes? *ngspice-42 returns 0 for a malformed netlist (I demonstrated it).*
3. Walk through a version string `42+ds-3build1` → how is it parsed and why?
4. What happens if `apt-get` returns 0 but ngspice still fails? *PARTIAL; never SUCCEEDED.*
5. How do you prevent command injection / unsafe package installs? *argv lists, allowlist from catalogue, no shell, no remote scripts.*
6. Why is KiCad not auto-installed? *Version eSim needs is unverified; distro KiCad may mismatch.*
7. Why does `UNVERIFIED` not degrade readiness? *No evidence of a problem ≠ a problem.*
8. What is the Flatpak special case? *README: NGHDL/Makerchip/SKY130 absent ⇒ not applicable.*
9. How do you avoid deadlocks on huge process output? *concurrent reads, bounded tail, full log to file, timeouts.*
10. How does config write stay safe on crash? *temp file + `os.replace`, backup, validate first.*
11. What would you do on Windows? *winget/Chocolatey adapters behind `PackageManagerAdapter`; MSYS2 env overlay; not implemented — say so.*
12. What did AI generate vs what did you decide? *Be specific: architecture decisions, rules, tests you reviewed.*
13. What would you build next? *tool-version rules from installer scripts, integration as a Tool Manager backend, GUI embedding.*
14. What are the weaknesses? *Linux-only install, no version bounds, KiCad smoke test shallow.*
