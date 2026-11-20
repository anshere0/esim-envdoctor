"""Diagnostic report generation service for terminal, Markdown, and JSON."""

from __future__ import annotations

import json
from pathlib import Path

from esim_envdoctor.domain.enums import Readiness, Severity
from esim_envdoctor.domain.models import EnvironmentSnapshot
from esim_envdoctor.persistence.snapshots import snapshot_to_dict

_SEV_SYMBOLS = {
    Severity.CRITICAL: "[!]",
    Severity.WARNING: "[*]",
    Severity.INFO: "[i]",
}

_READINESS_ICONS = {
    Readiness.READY: "READY",
    Readiness.DEGRADED: "DEGRADED",
    Readiness.BLOCKED: "BLOCKED",
    Readiness.NOT_APPLICABLE: "N/A",
}


class ReportService:
    """Formats environment diagnostics for terminal, files, and exports."""

    @staticmethod
    def format_json(snapshot: EnvironmentSnapshot, redact_exports: bool = True) -> str:
        """Format snapshot as JSON matching DATA_MODELS skeleton."""
        data = snapshot_to_dict(snapshot, should_redact=redact_exports)
        return json.dumps(data, indent=2)

    @staticmethod
    def format_markdown(snapshot: EnvironmentSnapshot, redact_exports: bool = True) -> str:
        """Format snapshot as a clean, structured Markdown report."""
        data = snapshot_to_dict(snapshot, should_redact=redact_exports)
        host = data.get("host", {})
        lines: list[str] = [
            f"# eSim EnvDoctor Diagnostic Report — {snapshot.tool_version}",
            f"**Generated:** {snapshot.generated_at} (Target eSim: {snapshot.esim_target_release})",
            f"**Host:** {host.get('os', 'unknown')} {host.get('os_release', '')} "
            f"({host.get('arch', '')}) · Install Source: `{host.get('install_source', 'unknown')}`",
            "",
            "## Capability Workflows",
            "| Workflow Profile | Readiness | Satisfied Tools | Missing/Issues | Notes |",
            "|---|---|---|---|---|",
        ]

        for c in snapshot.capabilities:
            sat = ", ".join(c.satisfied) if c.satisfied else "-"
            mis = ", ".join(c.missing) if c.missing else "-"
            reasons = "; ".join(c.reasons) if c.reasons else "All checks passed"
            lines.append(
                f"| {c.profile_id} | **{c.readiness.value}** | {sat} | {mis} | {reasons} |"
            )

        lines.extend([
            "",
            "## Toolchain Details",
            "| Tool | Status | Version | Path | Verification |",
            "|---|---|---|---|---|",
        ])

        smokes = {s.tool_id: s for s in snapshot.smoke_results}
        for d in data.get("detections", []):
            t_id = d["tool_id"]
            p_val = d.get("parsed_version") or "-"
            p_path = d.get("executable_path") or "-"
            smoke_stat = "N/A"
            if t_id in smokes:
                smoke_stat = "PASSED" if smokes[t_id].passed else f"FAILED ({smokes[t_id].error})"
            lines.append(f"| {t_id} | {d['presence']} | {p_val} | `{p_path}` | {smoke_stat} |")

        lines.extend(["", "## Diagnostic Findings"])
        if not snapshot.findings:
            lines.append("No diagnostic issues or warnings detected.")
        else:
            for f in snapshot.findings:
                sym = _SEV_SYMBOLS.get(f.severity, "")
                lines.append(f"- **{sym} [{f.severity.value}] {f.id}**: {f.title}")
                lines.append(f"  - *Action:* {f.recommended_action}")

        return "\n".join(lines)

    @staticmethod
    def format_terminal(snapshot: EnvironmentSnapshot) -> str:
        """Format concise human-readable overview for terminal output."""
        host = snapshot.host
        lines: list[str] = [
            f"eSim EnvDoctor — Host: {host.get('os', '')} {host.get('os_release', '')} "
            f"({host.get('arch', '')}) [source: {host.get('install_source', 'unknown')}]",
            "",
            "WORKFLOW CAPABILITIES:",
            f"{'PROFILE':<22} {'STATUS':<15} {'DETAILS'}",
            "-" * 78,
        ]

        for c in snapshot.capabilities:
            status_str = _READINESS_ICONS.get(c.readiness, c.readiness.value)
            reason = "; ".join(c.reasons) if c.reasons else "Ready"
            lines.append(f"{c.profile_id:<22} {status_str:<15} {reason}")

        lines.extend([
            "",
            "DIAGNOSTIC FINDINGS:",
        ])
        if not snapshot.findings:
            lines.append("  All systems operational; no diagnostic findings.")
        else:
            for f in snapshot.findings:
                sym = _SEV_SYMBOLS.get(f.severity, " ")
                lines.append(f"  {sym} [{f.severity.value}] {f.id}: {f.title}")
                if f.severity in (Severity.CRITICAL, Severity.WARNING):
                    lines.append(f"      -> Action: {f.recommended_action}")

        return "\n".join(lines)

    @staticmethod
    def write_report(content: str, out_path: Path | str) -> None:
        """Write report content to target file."""
        target = Path(out_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
