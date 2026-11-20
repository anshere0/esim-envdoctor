"""CLI presentation layer for eSim EnvDoctor."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

from esim_envdoctor import __version__
from esim_envdoctor.configuration.store import config_to_dict
from esim_envdoctor.diagnostics.smoke_tests import SmokeTestRunner
from esim_envdoctor.discovery.catalog import load_catalog
from esim_envdoctor.domain.enums import Presence
from esim_envdoctor.domain.models import ToolDetection
from esim_envdoctor.persistence.snapshots import get_latest_snapshot
from esim_envdoctor.services.config_service import ConfigService
from esim_envdoctor.services.doctor_service import DoctorService
from esim_envdoctor.services.report_service import ReportService
from esim_envdoctor.services.scan_service import ScanService


def format_scan_table(detections: list[ToolDetection]) -> str:
    """Format tool detections into a human-readable table."""
    lines: list[str] = [
        f"{'TOOL':<14} {'STATUS':<13} {'VERSION':<10} {'PATH':<45} {'SOURCE'}",
        "-" * 90,
    ]
    for d in detections:
        ver_str = d.parsed_version or "-"
        path_str = d.executable_path or "-"
        if len(path_str) > 43:
            path_str = f"...{path_str[-40:]}"
        lines.append(
            f"{d.tool_id:<14} {d.presence.value:<13} {ver_str:<10} {path_str:<45} {d.source}"
        )
    return "\n".join(lines)


def run_scan_command(as_json: bool = False) -> int:
    """Execute scan service and render output."""
    service = ScanService()
    detections = service.scan_all()
    host = service.host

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
    profile_id: str | None = None,
    install_source: str | None = None,
    out_format: str = "terminal",
    out_file: str | None = None,
    redact_exports: bool = True,
) -> int:
    """Execute doctor diagnostics and print or export report with proper exit code."""
    service = DoctorService()
    snapshot, exit_code = service.run_doctor(
        profile_id=profile_id,
        install_source_override=install_source,
        run_smoke=True,
    )

    if out_format == "json":
        content = ReportService.format_json(snapshot, redact_exports=redact_exports)
    elif out_format == "md":
        content = ReportService.format_markdown(snapshot, redact_exports=redact_exports)
    else:
        content = ReportService.format_terminal(snapshot)

    if out_file:
        ReportService.write_report(content, out_file)
        print(f"Report written to {out_file}")
    else:
        print(content)

    return exit_code


def run_smoke_command(tool_id: str | None = None) -> int:
    """Run functional smoke test for a specific tool or all available tools."""
    scan_svc = ScanService()
    detections = scan_svc.scan_all()
    smoke_runner = SmokeTestRunner()
    catalog_tools = load_catalog()
    tools_map = {t.id: t for t in catalog_tools}

    targets = (
        [d for d in detections if d.tool_id == tool_id]
        if tool_id
        else [d for d in detections if d.presence == Presence.FOUND]
    )

    if tool_id and not targets:
        print(f"Tool '{tool_id}' not recognized or not found.")
        return 2

    any_failed = False
    print(f"{'TOOL':<14} {'TEST ID':<28} {'STATUS':<10} {'DETAILS'}")
    print("-" * 75)
    for d in targets:
        spec = tools_map.get(d.tool_id)
        if not spec or not spec.smoke_test:
            continue
        if d.presence != Presence.FOUND or not d.executable_path:
            print(f"{d.tool_id:<14} {spec.smoke_test:<28} {'SKIPPED':<10} (not installed)")
            continue

        res = smoke_runner.run_smoke_test(d.tool_id, d.executable_path, spec.smoke_test)
        status = "PASSED" if res.passed else "FAILED"
        if not res.passed:
            any_failed = True
        detail = f"{res.duration_s}s" if res.passed else (res.error or "failed")
        print(f"{d.tool_id:<14} {res.test_id:<28} {status:<10} {detail}")

    return 20 if any_failed else 0


def run_report_command(
    out_format: str = "json",
    out_file: str | None = None,
    redact_exports: bool = True,
) -> int:
    """Display or write report from latest environment snapshot."""
    snapshot = get_latest_snapshot()
    if not snapshot:
        doc_svc = DoctorService()
        snapshot, _ = doc_svc.run_doctor(save_to_disk=True)

    if out_format == "md":
        content = ReportService.format_markdown(snapshot, redact_exports=redact_exports)
    else:
        content = ReportService.format_json(snapshot, redact_exports=redact_exports)

    if out_file:
        ReportService.write_report(content, out_file)
        print(f"Report written to {out_file}")
    else:
        print(content)
    return 0


def run_config_command(
    action: str,
    tool: str | None = None,
    path: str | None = None,
    as_json: bool = False,
) -> int:
    """Execute config management actions."""
    service = ConfigService()
    if action == "show":
        cfg = service.show()
        if as_json:
            print(json.dumps(config_to_dict(cfg), indent=2))
        else:
            print(f"eSim EnvDoctor Configuration (v{cfg.schema_version}):")
            print(f"  eSim Install Source: {cfg.esim.get('install_source', 'unknown')}")
            print(f"  eSim Target Release: {cfg.esim.get('target_release', 'unknown')}")
            print("  Configured Tools:")
            if not cfg.tools:
                print("    (none)")
            else:
                for t_id, entry in cfg.tools.items():
                    p = entry.get("executable_path", "-")
                    st = "enabled" if entry.get("enabled", True) else "disabled"
                    print(f"    - {t_id}: {p} ({st})")
        return 0

    if action == "set-path":
        if not tool or not path:
            print("Error: tool and path are required for set-path", file=sys.stderr)
            return 1
        ok, msg = service.set_path(tool, path)
        print(msg if ok else f"Error: {msg}", file=sys.stdout if ok else sys.stderr)
        return 0 if ok else 1

    if action == "unset-path":
        if not tool:
            print("Error: tool is required for unset-path", file=sys.stderr)
            return 1
        ok, msg = service.unset_path(tool)
        print(msg)
        return 0

    if action == "validate":
        valid, errors = service.validate()
        if as_json:
            print(json.dumps({"valid": valid, "errors": errors}, indent=2))
        else:
            if valid:
                print("Configuration is valid.")
            else:
                print("Configuration errors found:")
                for err in errors:
                    print(f"  - {err}")
        return 0 if valid else 1

    return 0


def _build_parser() -> argparse.ArgumentParser:
    """Build and configure argument parser for CLI."""
    parser = argparse.ArgumentParser(
        prog="envdoctor",
        description="eSim EnvDoctor: Verification-first environment doctor for eSim",
    )
    parser.add_argument("-v", "--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="subcommand")

    # scan
    p_scan = subparsers.add_parser("scan", help="Scan host environment for catalog tools")
    p_scan.add_argument("--json", action="store_true", help="Output results as JSON")

    # doctor
    p_doc = subparsers.add_parser(
        "doctor", help="Run comprehensive diagnostics and readiness checks"
    )
    p_doc.add_argument("--profile", help="Limit check to a specific workflow profile ID")
    p_doc.add_argument(
        "--install-source",
        choices=["native", "flatpak", "docker", "unknown"],
        help="Simulate or specify install source",
    )
    p_doc.add_argument("--json", action="store_true", help="Format output as JSON")
    p_doc.add_argument("--md", action="store_true", help="Format output as Markdown")
    p_doc.add_argument("--out", help="Write report to output file")
    p_doc.add_argument("--no-redact", action="store_true", help="Disable path/username redaction")

    # smoke
    p_smoke = subparsers.add_parser("smoke", help="Run simulator smoke tests")
    p_smoke.add_argument("--tool", help="Run smoke test for specific tool ID")

    # report
    p_rep = subparsers.add_parser("report", help="Export latest diagnostic report")
    p_rep.add_argument("--format", choices=["json", "md"], default="json", help="Report format")
    p_rep.add_argument("--out", help="Write report to output file")
    p_rep.add_argument("--no-redact", action="store_true", help="Disable path/username redaction")

    # config
    p_cfg = subparsers.add_parser("config", help="Manage configuration and path overrides")
    cfg_sub = p_cfg.add_subparsers(dest="config_action")

    p_cfg_show = cfg_sub.add_parser("show", help="Show active configuration")
    p_cfg_show.add_argument("--json", action="store_true", help="Output as JSON")

    p_cfg_set = cfg_sub.add_parser("set-path", help="Set path override for a tool")
    p_cfg_set.add_argument("tool", help="Tool ID (e.g. ngspice)")
    p_cfg_set.add_argument("path", help="Absolute path to executable")

    p_cfg_unset = cfg_sub.add_parser("unset-path", help="Unset path override for a tool")
    p_cfg_unset.add_argument("tool", help="Tool ID (e.g. ngspice)")

    p_cfg_val = cfg_sub.add_parser("validate", help="Validate configuration and tool paths")
    p_cfg_val.add_argument("--json", action="store_true", help="Output as JSON")

    return parser


def main(argv: list[str] | None = None) -> int:
    """Parse CLI arguments and dispatch commands."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.subcommand == "scan":
        return run_scan_command(as_json=args.json)

    if args.subcommand == "doctor":
        fmt = "json" if args.json else ("md" if args.md else "terminal")
        return run_doctor_command(
            profile_id=args.profile,
            install_source=args.install_source,
            out_format=fmt,
            out_file=args.out,
            redact_exports=not args.no_redact,
        )

    if args.subcommand == "smoke":
        return run_smoke_command(tool_id=args.tool)

    if args.subcommand == "report":
        return run_report_command(
            out_format=args.format,
            out_file=args.out,
            redact_exports=not args.no_redact,
        )

    if args.subcommand == "config":
        if not args.config_action:
            parser.parse_args(["config", "--help"])
            return 0
        return run_config_command(
            action=args.config_action,
            tool=getattr(args, "tool", None),
            path=getattr(args, "path", None),
            as_json=getattr(args, "json", False),
        )

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
