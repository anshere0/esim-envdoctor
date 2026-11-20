"""Environment snapshot persistence with atomic writes and path redaction."""

from __future__ import annotations

import contextlib
import getpass
import json
import os
import shutil
import tempfile
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import platformdirs

from esim_envdoctor.domain.enums import (
    Compat,
    EvidenceLevel,
    Presence,
    Readiness,
    Severity,
)
from esim_envdoctor.domain.models import (
    CapabilityAssessment,
    DiagnosticFinding,
    EnvironmentSnapshot,
    SmokeResult,
    ToolDetection,
    VersionAssessment,
)


def redact(text: str) -> str:
    """Redact user's home directory and username from text for sharing."""
    if not text:
        return text

    home = str(Path.home())
    redacted = text.replace(home, "~")
    home_forward = home.replace("\\", "/")
    redacted = redacted.replace(home_forward, "~")

    try:
        user = getpass.getuser()
        if user and len(user) > 2 and user in redacted:
            redacted = redacted.replace(f"Users/{user}", "Users/~")
            redacted = redacted.replace(f"Users\\{user}", "Users\\~")
            redacted = redacted.replace(f"home/{user}", "home/~")
    except (KeyError, OSError):
        pass

    return redacted


def redact_data(obj: Any) -> Any:
    """Recursively redact paths and usernames from nested collections."""
    if isinstance(obj, str):
        return redact(obj)
    if isinstance(obj, dict):
        return {k: redact_data(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [redact_data(v) for v in obj]
    return obj


def get_snapshots_dir() -> Path:
    """Resolve snapshots directory honoring ENVDOCTOR_HOME override."""
    env_home = os.environ.get("ENVDOCTOR_HOME")
    base = Path(env_home) if env_home else Path(platformdirs.user_data_dir("esim-envdoctor"))
    snaps = base / "snapshots"
    snaps.mkdir(parents=True, exist_ok=True)
    return snaps


def snapshot_to_dict(snapshot: EnvironmentSnapshot, should_redact: bool = False) -> dict[str, Any]:
    """Serialize EnvironmentSnapshot into dict matching DATA_MODELS schema."""
    data = asdict(snapshot)
    if should_redact:
        return redact_data(data)
    return data


def _parse_detections(data: dict[str, Any]) -> tuple[ToolDetection, ...]:
    return tuple(
        ToolDetection(
            tool_id=d["tool_id"],
            presence=Presence(d["presence"]),
            executable_path=d.get("executable_path"),
            candidates=tuple(d.get("candidates", ())),
            raw_version_output=d.get("raw_version_output"),
            parsed_version=d.get("parsed_version"),
            source=d.get("source", "path"),
            error=d.get("error"),
            checked_at=d.get("checked_at", ""),
        )
        for d in data.get("detections", [])
    )


def _parse_assessments(data: dict[str, Any]) -> tuple[VersionAssessment, ...]:
    return tuple(
        VersionAssessment(
            tool_id=a["tool_id"],
            compat=Compat(a["compat"]),
            evidence_level=EvidenceLevel(a["evidence_level"]),
            rule_id=a.get("rule_id"),
            reason=a.get("reason", ""),
            source_url=a.get("source_url"),
        )
        for a in data.get("assessments", [])
    )


def _parse_smokes(data: dict[str, Any]) -> tuple[SmokeResult, ...]:
    return tuple(
        SmokeResult(
            tool_id=s["tool_id"],
            test_id=s["test_id"],
            passed=s["passed"],
            measured=s.get("measured"),
            expected=s.get("expected"),
            tolerance=s.get("tolerance"),
            duration_s=s.get("duration_s", 0.0),
            evidence=tuple(s.get("evidence", ())),
            error=s.get("error"),
        )
        for s in data.get("smoke_results", [])
    )


def _parse_capabilities(data: dict[str, Any]) -> tuple[CapabilityAssessment, ...]:
    return tuple(
        CapabilityAssessment(
            profile_id=c["profile_id"],
            readiness=Readiness(c["readiness"]),
            satisfied=tuple(c.get("satisfied", ())),
            missing=tuple(c.get("missing", ())),
            failed_checks=tuple(c.get("failed_checks", ())),
            reasons=tuple(c.get("reasons", ())),
        )
        for c in data.get("capabilities", [])
    )


def _parse_findings(data: dict[str, Any]) -> tuple[DiagnosticFinding, ...]:
    return tuple(
        DiagnosticFinding(
            id=f["id"],
            severity=Severity(f["severity"]),
            title=f["title"],
            description=f["description"],
            tool_id=f.get("tool_id"),
            profile_id=f.get("profile_id"),
            evidence=tuple(f.get("evidence", ())),
            probable_cause=f.get("probable_cause", ""),
            recommended_action=f.get("recommended_action", ""),
            auto_repair_available=f.get("auto_repair_available", False),
            verification_method=f.get("verification_method", ""),
        )
        for f in data.get("findings", [])
    )


def dict_to_snapshot(data: dict[str, Any]) -> EnvironmentSnapshot:
    """Deserialize dictionary into an EnvironmentSnapshot domain instance."""
    return EnvironmentSnapshot(
        snapshot_version=data.get("snapshot_version", 1),
        generated_at=data.get("generated_at", ""),
        tool_version=data.get("tool_version", "envdoctor 0.1.0"),
        host=dict(data.get("host", {})),
        esim_target_release=data.get("esim_target_release", "2.6"),
        detections=_parse_detections(data),
        assessments=_parse_assessments(data),
        smoke_results=_parse_smokes(data),
        capabilities=_parse_capabilities(data),
        findings=_parse_findings(data),
    )


def save_snapshot(
    snapshot: EnvironmentSnapshot,
    snapshots_dir: Path | None = None,
    should_redact: bool = False,
) -> Path:
    """Atomically save an EnvironmentSnapshot to disk."""
    dir_path = snapshots_dir or get_snapshots_dir()
    dir_path.mkdir(parents=True, exist_ok=True)

    ts_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    target_path = dir_path / f"{ts_str}.json"
    data = snapshot_to_dict(snapshot, should_redact=should_redact)
    payload = json.dumps(data, indent=2)

    with tempfile.NamedTemporaryFile("w", dir=dir_path, delete=False, encoding="utf-8") as tf:
        tf.write(payload)
        tf.flush()
        os.fsync(tf.fileno())
        temp_name = tf.name

    try:
        os.replace(temp_name, target_path)
    except OSError:
        shutil.copyfile(temp_name, target_path)
        with contextlib.suppress(OSError):
            os.remove(temp_name)
    return target_path


def load_snapshot(path: Path | str) -> EnvironmentSnapshot:
    """Load an EnvironmentSnapshot from a JSON file."""
    p = Path(path)
    data = json.loads(p.read_text(encoding="utf-8"))
    return dict_to_snapshot(data)


def list_snapshots(snapshots_dir: Path | None = None) -> list[Path]:
    """List snapshot files sorted chronologically."""
    dir_path = snapshots_dir or get_snapshots_dir()
    if not dir_path.is_dir():
        return []
    return sorted(dir_path.glob("*.json"))


def get_latest_snapshot(snapshots_dir: Path | None = None) -> EnvironmentSnapshot | None:
    """Load the most recent environment snapshot."""
    snaps = list_snapshots(snapshots_dir)
    if not snaps:
        return None
    return load_snapshot(snaps[-1])


def _diff_detections(
    snap_a: EnvironmentSnapshot, snap_b: EnvironmentSnapshot
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str], list[dict[str, Any]]]:
    """Compute detection changes between snapshots."""
    da_map = {d.tool_id: d for d in snap_a.detections}
    db_map = {d.tool_id: d for d in snap_b.detections}
    ver_chg, path_chg, missing, installed = [], [], [], []

    for t in sorted(set(da_map.keys()) | set(db_map.keys())):
        da, db = da_map.get(t), db_map.get(t)
        was_pres = da is not None and da.presence != Presence.MISSING
        is_pres = db is not None and db.presence != Presence.MISSING

        if was_pres and not is_pres:
            missing.append(t)
        elif not was_pres and is_pres:
            installed.append({
                "tool_id": t,
                "version": db.parsed_version if db else None,
                "path": db.executable_path if db else None,
            })
        elif was_pres and is_pres and da is not None and db is not None:
            if da.parsed_version != db.parsed_version:
                ver_chg.append({
                    "tool_id": t, "old": da.parsed_version, "new": db.parsed_version
                })
            if da.executable_path != db.executable_path:
                path_chg.append({
                    "tool_id": t, "old": da.executable_path, "new": db.executable_path
                })
    return ver_chg, path_chg, missing, installed


def _diff_capabilities(
    snap_a: EnvironmentSnapshot, snap_b: EnvironmentSnapshot
) -> list[dict[str, Any]]:
    """Compute capability readiness changes between snapshots."""
    ca_map = {c.profile_id: c for c in snap_a.capabilities}
    cb_map = {c.profile_id: c for c in snap_b.capabilities}
    changes: list[dict[str, Any]] = []
    for p in sorted(set(ca_map.keys()) | set(cb_map.keys())):
        ra = ca_map[p].readiness.value if p in ca_map else "UNKNOWN"
        rb = cb_map[p].readiness.value if p in cb_map else "UNKNOWN"
        if ra != rb:
            changes.append({"profile_id": p, "old": ra, "new": rb})
    return changes


def compute_snapshot_diff(
    snap_a: EnvironmentSnapshot,
    snap_b: EnvironmentSnapshot,
) -> dict[str, Any]:
    """Compute structural drift between two EnvironmentSnapshots."""
    ver_chg, path_chg, missing, installed = _diff_detections(snap_a, snap_b)
    readiness_changes = _diff_capabilities(snap_a, snap_b)

    f_ids_a = {f.id for f in snap_a.findings}
    f_ids_b = {f.id for f in snap_b.findings}

    has_changes = bool(
        ver_chg
        or path_chg
        or missing
        or installed
        or readiness_changes
        or (f_ids_b - f_ids_a)
        or (f_ids_a - f_ids_b)
    )

    return {
        "has_changes": has_changes,
        "changed_versions": ver_chg,
        "changed_paths": path_chg,
        "newly_missing": missing,
        "newly_installed": installed,
        "readiness_changes": readiness_changes,
        "findings_diff": {
            "new": sorted(f_ids_b - f_ids_a),
            "resolved": sorted(f_ids_a - f_ids_b),
        },
    }
