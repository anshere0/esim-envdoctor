"""Unit tests for scan CLI command."""

import json

from esim_envdoctor.cli import format_scan_table, main
from esim_envdoctor.domain.enums import Presence
from esim_envdoctor.domain.models import ToolDetection


def test_format_scan_table():
    """Verify format_scan_table creates headers and formatted rows."""
    detection = ToolDetection(
        tool_id="ngspice",
        presence=Presence.FOUND,
        executable_path="/usr/bin/ngspice",
        candidates=("/usr/bin/ngspice",),
        raw_version_output="ngspice-42",
        parsed_version="42",
        source="path",
        error=None,
        checked_at="2026-11-20T12:00:00Z",
    )
    table = format_scan_table([detection])
    assert "TOOL" in table
    assert "STATUS" in table
    assert "ngspice" in table
    assert "FOUND" in table
    assert "42" in table


def test_cli_scan_human(capsys):
    """Verify 'scan' runs and outputs human table."""
    rc = main(["scan"])
    assert rc == 0
    captured = capsys.readouterr().out
    assert "eSim EnvDoctor" in captured
    assert "STATUS" in captured
    assert "python" in captured


def test_cli_scan_json(capsys):
    """Verify 'scan --json' produces parseable JSON array for all catalog tools."""
    rc = main(["scan", "--json"])
    assert rc == 0
    captured = capsys.readouterr().out
    data = json.loads(captured)
    assert isinstance(data, list)
    assert len(data) == 7

    tool_ids = {item["tool_id"] for item in data}
    assert "ngspice" in tool_ids
    assert "kicad" in tool_ids
    assert "python" in tool_ids
    assert "git" in tool_ids

    # Verify presence field is a string value
    for item in data:
        assert item["presence"] in {"FOUND", "MISSING", "BROKEN", "UNPARSEABLE"}
