# DATA_MODELS (implement as frozen `@dataclass`es with type hints in `domain/models.py`; enums in `domain/enums.py`)

## Enums
- `Tier`: critical, important, optional, developer
- `Presence`: FOUND, MISSING, BROKEN (found but failed to run/timeout/permission), UNPARSEABLE (ran, version not parseable)
- `Compat`: SUPPORTED, UNSUPPORTED, UNVERIFIED
- `EvidenceLevel`: documented, observed, reported, none
- `Readiness`: READY, DEGRADED, BLOCKED, NOT_APPLICABLE
- `Severity`: CRITICAL, WARNING, INFO
- `InstallSource`: native, flatpak, docker, unknown
- `OpState`: CREATED, PREFLIGHT, AWAITING_APPROVAL, RUNNING, VERIFYING, SUCCEEDED, FAILED, PARTIAL, CANCELLED, REFUSED, NO_OP

## Models
**ToolSpec** (from catalogue): id, name, tier, role, executables{os:[names]}, version_args, version_regex, apt_package|None, auto_install_allowed(bool, default True when apt_package set), smoke_test|None, capabilities[], docs_url.
**CommandResult**: argv[list[str]], returncode|None, stdout, stderr, duration_s, timed_out(bool), error|None (FileNotFoundError/PermissionError text).
**ToolDetection**: tool_id, presence, executable_path|None, candidates[list[str]], raw_version_output|None, parsed_version|None, source("config"|"path"|"known_dir"), error|None, checked_at(ISO-8601 UTC).
**VersionAssessment**: tool_id, compat(Compat), evidence_level, rule_id|None, reason, source_url|None.
**SmokeResult**: tool_id, test_id, passed(bool), measured|None (e.g. 5.0), expected|None, tolerance|None, duration_s, evidence[list[str]] (trimmed output lines), error|None.
**CapabilityProfile** (from JSON): id, name, required[], optional[], applicable_install_sources[], evidence, not_applicable_reason{source:text}.
**CapabilityAssessment**: profile_id, readiness, satisfied[tool_id], missing[tool_id], failed_checks[check_id], reasons[str].
**DiagnosticFinding**: id (stable, e.g. `TOOL_MISSING:ngspice`), tool_id|None, profile_id|None, severity, title, description, evidence[list[str]], probable_cause, recommended_action, auto_repair_available(bool), verification_method.
**InstallPlan**: plan_id(uuid4), action("install"|"upgrade"), tool_id, backend("apt"), package, current_version|None, candidate_version|None, commands[list[list[str]]], requires_elevation(bool), warnings[], expected_changes[], status("READY"|"NO_OP"|"REFUSED"), refusal_reason|None.
**OperationResult**: plan_id, final_state(OpState), transitions[{state, at}], command_results[CommandResult], verification{detection: ToolDetection, smoke: SmokeResult|None}, summary, finished_at.
**EnvironmentSnapshot**: snapshot_version(1), generated_at, tool_version("envdoctor x.y.z"), host{os, os_release, arch, python, install_source}, esim_target_release, detections[], assessments[], smoke_results[], capabilities[], findings[].
**ConfigFile** (JSON): schema_version(1), esim{target_release:"2.6", install_source:"unknown"}, tools{<id>:{executable_path|null, enabled:true}}, preferences{require_confirmation:true, verify_after_install:true, redact_exports:true}.

## JSON report skeleton (`doctor --json`)
Top-level keys exactly: snapshot_version, generated_at, tool_version, host, esim_target_release, detections, assessments, smoke_results, capabilities, findings. Paths redacted when `redact_exports` is true.

## Finding id catalogue (MVP)
`TOOL_MISSING:<id>` · `TOOL_BROKEN:<id>` · `VERSION_UNPARSEABLE:<id>` · `SMOKE_FAILED:<id>` · `COMPAT_UNSUPPORTED:<id>` · `COMPAT_UNVERIFIED:<id>` (INFO) · `UPDATE_AVAILABLE:<id>` (INFO) · `CONFIG_PATH_INVALID:<id>` · `HOST_UNSUPPORTED` (WARNING) · `PROFILE_NOT_APPLICABLE:<profile>` (INFO) · `IHP_NGSPICE_NOTE` (INFO).

## Version normalisation rules (`version_parser.py`)
1. Apply the tool's regex to stdout+stderr (first match). No match → UNPARSEABLE.
2. Debian package versions: strip epoch `^\d+:`; take leading `\d+(\.\d+)*`; drop everything from the first `+`, `~`, `-`. `42+ds-3build1` → `42`.
3. Compare with `packaging.version.Version`; `InvalidVersion` → UNPARSEABLE (never MISSING).
4. Accept 1, 2, 3, 4 components (`42`, `0.37`, `4.1.0`, `5.020`).
