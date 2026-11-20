# DEMO_SCRIPT (target 8 minutes; 5–10 allowed). Do not use FOSSEE/IITB logos.
Environment: clean `ubuntu:24.04` container (`templates/Dockerfile.demo`) or fresh WSL distro.

| Min | Show | Say |
|---|---|---|
| 0:00 | Title, name, task 5, goal | "EnvDoctor verifies that eSim's toolchain actually works; it complements the existing Tool Manager" |
| 0:30 | 30-second slide: problem + existing Tool Manager + your differentiation | be honest about overlap |
| 1:30 | `envdoctor scan` on clean container | all MISSING |
| 2:00 | `envdoctor doctor --profile spice_engine` ⇒ BLOCKED with evidence | traceable finding |
| 2:45 | `envdoctor plan install ngspice` | exact argv, no change made |
| 3:15 | `envdoctor install ngspice` ⇒ approve ⇒ streamed output ⇒ version ⇒ smoke test 5.0 V ⇒ SUCCEEDED | "success only after verification" |
| 4:15 | run it again ⇒ NO_OP | idempotency |
| 4:45 | show the malformed netlist: rc=0 but smoke test FAIL | "why exit codes aren't enough" |
| 5:30 | `check-updates`, `config set-path`, `history` | requirements 2, 3, 5 |
| 6:30 | `doctor --md --redact`, `diff` | shareable report, drift |
| 7:15 | architecture diagram, module list, tests/CI badge, honest limitations (Windows detect-only, KiCad not auto-installed, no version bounds without evidence) | |
| 8:00 | close | |
Record at 1080p, terminal font ≥ 18 pt, zoom the transcript. Test the link in a private window.
