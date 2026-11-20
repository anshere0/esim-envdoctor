# SECURITY_MODEL
EnvDoctor can run `apt-get` as root. Treat it as security-sensitive.

| Threat | Mitigation (implement + test) |
|---|---|
| Command injection | `shell=False` always; commands are `list[str]`; no string interpolation of user input into commands; tool ids and package names validated against the catalogue allowlist (regex `^[a-z0-9][a-z0-9+.-]*$` too) |
| Arbitrary package install | Only `apt_package` values present in `tool_catalog.json`; `auto_install_allowed:false` tools (KiCad, OpenModelica) are plan-only/refused |
| Privilege escalation | Never store/prompt/handle passwords in Python. If not root, prefix `sudo` (inherits the user's TTY and prompt). Refuse non-interactive install without root unless `--yes` and sudo works non-interactively (`sudo -n true`) |
| Silent system change | Two-phase: `plan` (no change) then approval. `--yes` is explicit; default asks `[y/N]`. Plans print exact argv |
| Remote scripts | **Never** `curl | bash`, never download-and-exec. MVP uses distro packages only |
| Untrusted package metadata | Validate `apt-cache policy` output shape; "Candidate: (none)" ⇒ REFUSED |
| PATH hijacking / unexpected executable | Report the resolved absolute path in every detection; warn when the resolved path is in a world-writable dir or the current directory; user override must be an absolute existing file; never resolve from CWD |
| Config corruption | Atomic write (temp file same dir + `os.replace`), validation before write, timestamped backup (keep 5), schema_version |
| Env leakage | Child env is a copy; log only a redacted allowlist of env keys (`PATH`, `LANG`); never log full environment |
| Log/report leakage | `redact()`: home dir → `~`, username removed; reports default to redacted; `--no-redact` explicit |
| Process deadlock | read stdout/stderr concurrently (merge stderr→stdout or two reader threads); keep only a bounded tail in memory (e.g. last 2000 lines), stream full output to the action log file; always a timeout |
| Hanging child | per-command timeout; on timeout `terminate()` then `kill()` after grace; result `timed_out=True` |
| Duplicate installs | idempotency preflight (present + parsed + smoke OK ⇒ NO_OP unless `--force`) |
| False success | SUCCEEDED only after verification pass (rescan + smoke) |
| Concurrent runs | lock file in data dir; second `install`/`upgrade` refuses while lock is held |
| Supply chain (dev) | pin nothing exotic; deps: packaging, platformdirs; dev: pytest, ruff |

## Verified behaviours that motivate controls
- ngspice-42 exits 0 on a malformed netlist (no `v(out)` printed) → parse output.
- Real Debian version `42+ds-3build1` is not PEP 440 → normalise before comparing.
- Missing executable raises `FileNotFoundError` → map to MISSING, not crash.
