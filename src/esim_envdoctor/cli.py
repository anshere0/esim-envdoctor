"""CLI presentation layer for eSim EnvDoctor."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

from esim_envdoctor import __version__
from esim_envdoctor.domain.models import ToolDetection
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

    if as_json:
        data = [asdict(d) for d in detections]
        # Convert enums to values in serialization
        for item in data:
            item["presence"] = item["presence"].value
        print(json.dumps(data, indent=2))
    else:
        host_desc = f"{service.host.os_release} ({service.host.arch})"
        print(f"eSim EnvDoctor v{__version__} — Host: {host_desc}\n")
        print(format_scan_table(detections))

    return 0


def main(argv: list[str] | None = None) -> int:
    """Parse CLI arguments and dispatch commands."""
    parser = argparse.ArgumentParser(
        prog="envdoctor",
        description="eSim EnvDoctor: Verification-first environment doctor for eSim",
    )
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    subparsers = parser.add_subparsers(dest="subcommand")

    # scan subcommand
    scan_parser = subparsers.add_parser("scan", help="Scan host environment for catalog tools")
    scan_parser.add_argument("--json", action="store_true", help="Output results as JSON")

    args = parser.parse_args(argv)

    if args.subcommand == "scan":
        return run_scan_command(as_json=args.json)

    if args.subcommand is None:
        parser.print_help()
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
