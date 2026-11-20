"""CLI presentation layer for eSim EnvDoctor."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from esim_envdoctor import __version__
from esim_envdoctor.configuration.store import config_to_dict
from esim_envdoctor.diagnostics.smoke_tests import SmokeTestRunner
from esim_envdoctor.discovery.catalog import load_catalog
from esim_envdoctor.domain.enums import OpState, Presence
from esim_envdoctor.domain.models import ToolDetection
from esim_envdoctor.persistence.snapshots import (
    compute_snapshot_diff,
    get_latest_snapshot,
    list_snapshots,
    load_snapshot,
)
from esim_envdoctor.services.config_service import ConfigService
from esim_envdoctor.services.doctor_service import DoctorService
from esim_envdoctor.services.install_service import InstallService
from esim_envdoctor.services.report_service import ReportService
from esim_envdoctor.services.scan_service import ScanService


def format_scan_table(detections: list[ToolDetection]) -> str:
    """Format tool detections into a human-readable table."""
    lines = [f"{'TOOL':<14} {'STATUS':<13} {'VERSION':<10} {'PATH':<45} {'SOURCE'}", "-" * 90]
    for d in detections:
        ver, path = d.parsed_version or "-", d.executable_path or "-"
        if len(path) > 43:
            path = f"...{path[-40:]}"
        lines.append(f"{d.tool_id:<14} {d.presence.value:<13} {ver:<10} {path:<45} {d.source}")
    return "\n".join(lines)


def run_scan_command(as_json: bool = False) -> int:
    """Execute scan service and render output."""
    service = ScanService()
    detections, host = service.scan_all(), service.host
    if as_json:
        data = [asdict(d) for d in detections]
        for item in data:
            item["presence"] = item["presence"].value
        print(json.dumps(data, indent=2))
    else:
        print(f"eSim EnvDoctor v{__version__} — Host: {host.os_release} ({host.arch})\n")
        print(format_scan_table(detections))
    return 0


def run_doctor_command(
    profile: str | None, src: str | None, fmt: str, out: str | None, redact: bool
) -> int:
    """Execute doctor diagnostics and print or export report with proper exit code."""
    service = DoctorService()
    snapshot, exit_code = service.run_doctor(
        profile_id=profile, install_source_override=src, run_smoke=True
    )
    if fmt == "json":
        content = ReportService.format_json(snapshot, redact_exports=redact)
    elif fmt == "md":
        content = ReportService.format_markdown(snapshot, redact_exports=redact)
    else:
        content = ReportService.format_terminal(snapshot)
    if out:
        ReportService.write_report(content, out)
        print(f"Report written to {out}")
    else:
        print(content)
    return exit_code


def run_smoke_command(tool_id: str | None = None) -> int:
    """Run functional smoke test for a specific tool or all available tools."""
    detections = ScanService().scan_all()
    smoke_runner = SmokeTestRunner()
    tools_map = {t.id: t for t in load_catalog()}
    targets = [d for d in detections if d.tool_id == tool_id] if tool_id else [
        d for d in detections if d.presence == Presence.FOUND
    ]
    if tool_id and not targets:
        print(f"Tool '{tool_id}' not recognized or not found.")
        return 2

    any_failed = False
    print(f"{'TOOL':<14} {'TEST ID':<28} {'STATUS':<10} {'DETAILS'}\n" + "-" * 75)
    for d in targets:
        spec = tools_map.get(d.tool_id)
        if not spec or not spec.smoke_test:
            continue
        if d.presence != Presence.FOUND or not d.executable_path:
            print(f"{d.tool_id:<14} {spec.smoke_test:<28} {'SKIPPED':<10} (not installed)")
            continue
        res = smoke_runner.run_smoke_test(d.tool_id, d.executable_path, spec.smoke_test)
        if not res.passed:
            any_failed = True
        st = "PASSED" if res.passed else "FAILED"
        det = f"{res.duration_s}s" if res.passed else (res.error or "failed")
        print(f"{d.tool_id:<14} {res.test_id:<28} {st:<10} {det}")
    return 20 if any_failed else 0


def run_report_command(
    out_format: str = "json", out_file: str | None = None, redact: bool = True
) -> int:
    """Display or write report from latest environment snapshot."""
    snapshot = get_latest_snapshot() or DoctorService().run_doctor(save_to_disk=True)[0]
    content = (
        ReportService.format_markdown(snapshot, redact_exports=redact)
        if out_format == "md"
        else ReportService.format_json(snapshot, redact_exports=redact)
    )
    if out_file:
        ReportService.write_report(content, out_file)
        print(f"Report written to {out_file}")
    else:
        print(content)
    return 0


def run_config_command(action: str, tool: str | None, path: str | None, as_json: bool) -> int:
    """Execute config management actions."""
    svc = ConfigService()
    if action == "show":
        cfg = svc.show()
        if as_json:
            print(json.dumps(config_to_dict(cfg), indent=2))
        else:
            print(f"eSim EnvDoctor Configuration (v{cfg.schema_version}):")
            print(f"  eSim Install Source: {cfg.esim.get('install_source', 'unknown')}")
            for t_id, entry in cfg.tools.items():
                st = "enabled" if entry.get("enabled", True) else "disabled"
                print(f"    - {t_id}: {entry.get('executable_path', '-')} ({st})")
        return 0
    if action == "set-path":
        ok, msg = svc.set_path(tool, path) if tool and path else (False, "tool and path required")
        print(msg if ok else f"Error: {msg}", file=sys.stdout if ok else sys.stderr)
        return 0 if ok else 1
    if action == "unset-path":
        ok, msg = svc.unset_path(tool) if tool else (False, "tool required")
        print(msg)
        return 0 if ok else 1
    if action == "validate":
        valid, errors = svc.validate()
        if as_json:
            print(json.dumps({"valid": valid, "errors": errors}, indent=2))
        else:
            print("Configuration is valid." if valid else "Configuration errors found:")
            for err in errors:
                print(f"  - {err}")
        return 0 if valid else 1
    return 0


def run_check_updates_command(as_json: bool = False) -> int:
    """Check for package updates against system repositories."""
    updates = InstallService().check_updates()
    if as_json:
        print(json.dumps(updates, indent=2))
        return 0
    lines = [
        f"{'TOOL':<14} {'PACKAGE':<16} {'INSTALLED':<12} {'CANDIDATE':<12} {'UPDATE'}",
        "-" * 65,
    ]
    for u in updates:
        inst, cand = u["installed_version"] or "-", u["candidate_version"] or "-"
        avail = "YES" if u["update_available"] else "no"
        lines.append(f"{u['tool_id']:<14} {u['package']:<16} {inst:<12} {cand:<12} {avail}")
    print("\n".join(lines))
    return 0


def run_plan_command(action: str, tool_id: str, as_json: bool = False) -> int:
    """Generate and display installation or upgrade mutation plan."""
    plan = InstallService().create_plan(action, tool_id)
    if as_json:
        print(json.dumps(asdict(plan), indent=2))
        return 0
    print(f"Mutation Plan: {plan.action.upper()} '{plan.tool_id}'")
    print(f"  Status:             {plan.status}")
    if plan.refusal_reason:
        print(f"  Refusal Reason:     {plan.refusal_reason}")
    print(f"  Package:            {plan.package or '-'}")
    print(f"  Current Version:    {plan.current_version or '-'}")
    print(f"  Candidate Version:  {plan.candidate_version or '-'}")
    print(f"  Requires Elevation: {plan.requires_elevation}")
    for w in plan.warnings:
        print(f"  Warning:            {w}")
    for cmd in plan.commands:
        print(f"  Command:            $ {' '.join(cmd)}")
    return 0 if plan.status in ("READY", "NO_OP") else 3


def run_mutate_command(action: str, tool_id: str, yes: bool, force: bool) -> int:
    """Execute installation or upgrade with confirmation, execution, and verification."""
    svc = InstallService()
    plan = svc.create_plan(action, tool_id, force=force)
    if plan.status == "REFUSED":
        print(f"Operation REFUSED: {plan.refusal_reason}", file=sys.stderr)
        return 3
    if plan.status == "NO_OP":
        print(f"Operation NO_OP: {plan.warnings[0] if plan.warnings else 'Already satisfied.'}")
        return 0

    print(f"Plan for {action}ing '{tool_id}' (Package: {plan.package}):")
    for cmd in plan.commands:
        print(f"  $ {' '.join(cmd)}")

    if not yes:
        try:
            if input("Proceed with operation? [y/N]: ").strip().lower() not in ("y", "yes"):
                print("Operation cancelled by user.")
                return 4
        except (KeyboardInterrupt, EOFError):
            print("\nOperation cancelled by user.")
            return 4

    res = svc.execute_plan(plan, on_output_line=lambda line: print(f"  | {line}"))
    print(f"Result: {res.final_state.value} — {res.summary}")
    if res.final_state == OpState.SUCCEEDED:
        return 0
    return 4 if res.final_state == OpState.CANCELLED else 3


def run_history_command(limit: int | None = None) -> int:
    """Display recent audit action log records."""
    history = InstallService().get_history(limit=limit)
    if not history:
        print("No action history recorded.")
        return 0
    print(f"{'TIMESTAMP':<25} {'EVENT':<18} {'DETAILS'}\n" + "-" * 75)
    for h in history:
        ts, ev = h.get("timestamp", "-")[:19], h.get("event", "-")
        detail = ""
        if ev == "state_transition":
            detail = f"{h.get('plan_id', '')[:8]} : {h.get('from_state')} -> {h.get('to_state')}"
        elif ev == "plan_created":
            p = h.get("plan", {})
            detail = f"{p.get('action')} {p.get('tool_id')} ({p.get('status')})"
        elif ev == "operation_result":
            r = h.get("result", {})
            detail = f"{r.get('final_state')} : {r.get('summary')}"
        print(f"{ts:<25} {ev:<18} {detail}")
    return 0


def run_diff_command(
    snap_a_path: str | None, snap_b_path: str | None, as_json: bool = False
) -> int:
    """Compare two environment snapshots and report drift."""
    if snap_a_path and snap_b_path:
        path_a, path_b = Path(snap_a_path), Path(snap_b_path)
    else:
        snaps = list_snapshots()
        if len(snaps) < 2:
            print(
                f"Error: Need at least 2 saved snapshots to compute diff (found {len(snaps)}). "
                "Run 'envdoctor doctor' to capture snapshots, or pass --a and --b.",
                file=sys.stderr,
            )
            return 1
        path_a = Path(snap_a_path) if snap_a_path else snaps[-2]
        path_b = Path(snap_b_path) if snap_b_path else snaps[-1]

    if not path_a.is_file():
        print(f"Error: Snapshot file not found: {path_a}", file=sys.stderr)
        return 1
    if not path_b.is_file():
        print(f"Error: Snapshot file not found: {path_b}", file=sys.stderr)
        return 1

    snap_a, snap_b = load_snapshot(path_a), load_snapshot(path_b)
    diff = compute_snapshot_diff(snap_a, snap_b)
    if as_json:
        print(json.dumps(diff, indent=2))
    else:
        print(ReportService.format_diff(diff, label_a=path_a.name, label_b=path_b.name))
    return 0


def _add_diagnostic_parsers(sub: argparse._SubParsersAction) -> None:
    """Register scan, doctor, smoke, and report parsers."""
    p_scan = sub.add_parser("scan")
    p_scan.add_argument("--json", action="store_true")

    p_doc = sub.add_parser("doctor")
    p_doc.add_argument("--profile")
    p_doc.add_argument("--install-source")
    p_doc.add_argument("--json", action="store_true")
    p_doc.add_argument("--md", action="store_true")
    p_doc.add_argument("--out")
    p_doc.add_argument("--no-redact", action="store_true")

    sub.add_parser("smoke").add_argument("--tool")

    p_rep = sub.add_parser("report")
    p_rep.add_argument("--format", choices=["json", "md"], default="json")
    p_rep.add_argument("--out")
    p_rep.add_argument("--no-redact", action="store_true")


def _add_config_parsers(sub: argparse._SubParsersAction) -> None:
    """Register config management parsers."""
    cfg_sub = sub.add_parser("config").add_subparsers(dest="config_action")
    cfg_sub.add_parser("show").add_argument("--json", action="store_true")
    p_set = cfg_sub.add_parser("set-path")
    p_set.add_argument("tool")
    p_set.add_argument("path")
    cfg_sub.add_parser("unset-path").add_argument("tool")
    cfg_sub.add_parser("validate").add_argument("--json", action="store_true")


def _add_mutation_parsers(sub: argparse._SubParsersAction) -> None:
    """Register mutation and audit parsers."""
    sub.add_parser("check-updates").add_argument("--json", action="store_true")
    p_pl = sub.add_parser("plan")
    p_pl.add_argument("action", choices=["install", "upgrade"])
    p_pl.add_argument("tool")
    p_pl.add_argument("--json", action="store_true")

    p_in = sub.add_parser("install")
    p_in.add_argument("tool")
    p_in.add_argument("-y", "--yes", action="store_true")
    p_in.add_argument("--force", action="store_true")

    p_up = sub.add_parser("upgrade")
    p_up.add_argument("tool")
    p_up.add_argument("-y", "--yes", action="store_true")

    sub.add_parser("history").add_argument("--last", type=int, default=None)

    p_diff = sub.add_parser("diff")
    p_diff.add_argument("--a", dest="snap_a", help="Path to first snapshot")
    p_diff.add_argument("--b", dest="snap_b", help="Path to second snapshot")
    p_diff.add_argument("--json", action="store_true", help="Output diff as JSON")


def _build_parser() -> argparse.ArgumentParser:
    """Build argument parser for CLI commands."""
    p = argparse.ArgumentParser(prog="envdoctor", description="eSim EnvDoctor CLI")
    p.add_argument("-v", "--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="subcommand")
    _add_diagnostic_parsers(sub)
    _add_config_parsers(sub)
    _add_mutation_parsers(sub)
    return p


def main(argv: list[str] | None = None) -> int:
    """Parse CLI arguments and dispatch commands."""
    args = _build_parser().parse_args(argv)
    if args.subcommand == "scan":
        return run_scan_command(as_json=args.json)
    if args.subcommand == "doctor":
        fmt = "json" if args.json else ("md" if args.md else "terminal")
        return run_doctor_command(
            args.profile, args.install_source, fmt, args.out, not args.no_redact
        )
    if args.subcommand == "smoke":
        return run_smoke_command(tool_id=args.tool)
    if args.subcommand == "report":
        return run_report_command(
            out_format=args.format, out_file=args.out, redact=not args.no_redact
        )
    if args.subcommand == "config":
        if not args.config_action:
            _build_parser().parse_args(["config", "--help"])
            return 0
        return run_config_command(
            args.config_action,
            getattr(args, "tool", None),
            getattr(args, "path", None),
            getattr(args, "json", False),
        )
    if args.subcommand == "check-updates":
        return run_check_updates_command(as_json=args.json)
    if args.subcommand == "plan":
        return run_plan_command(action=args.action, tool_id=args.tool, as_json=args.json)
    if args.subcommand == "install":
        return run_mutate_command("install", args.tool, yes=args.yes, force=args.force)
    if args.subcommand == "upgrade":
        return run_mutate_command("upgrade", args.tool, yes=args.yes, force=False)
    if args.subcommand == "history":
        return run_history_command(limit=args.last)
    if args.subcommand == "diff":
        return run_diff_command(args.snap_a, args.snap_b, as_json=args.json)
    _build_parser().print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
