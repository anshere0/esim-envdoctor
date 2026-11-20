"""Unit tests for version parsing and normalization rules."""

from pathlib import Path

import pytest

from esim_envdoctor.discovery.catalog import load_catalog
from esim_envdoctor.discovery.version_parser import (
    normalize_debian_version,
    parse_apt_policy,
    parse_tool_version,
)
from esim_envdoctor.domain.enums import Presence

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures" / "version_outputs"


@pytest.fixture(scope="module")
def tool_specs():
    """Load catalog tool specifications for regex testing."""
    specs = load_catalog()
    return {spec.id: spec for spec in specs}


def test_every_fixture_file_is_tested(tool_specs):
    """Verify that every file in version_outputs fixture dir is explicitly exercised."""
    fixture_files = {p.name for p in FIXTURES_DIR.glob("*.txt")}
    assert len(fixture_files) == 10

    # 1. real_ghdl_4.1.0_ubuntu2404.txt
    ghdl_410 = (FIXTURES_DIR / "real_ghdl_4.1.0_ubuntu2404.txt").read_text(encoding="utf-8")
    ver, state = parse_tool_version(ghdl_410, tool_specs["ghdl"].version_regex)
    assert ver == "4.1.0"
    assert state == Presence.FOUND

    # 2. synthetic_ghdl_0.37_two_component.txt
    ghdl_037 = (FIXTURES_DIR / "synthetic_ghdl_0.37_two_component.txt").read_text(encoding="utf-8")
    ver, state = parse_tool_version(ghdl_037, tool_specs["ghdl"].version_regex)
    assert ver == "0.37"
    assert state == Presence.FOUND

    # 3. real_git_2.43.0_ubuntu2404.txt
    git_out = (FIXTURES_DIR / "real_git_2.43.0_ubuntu2404.txt").read_text(encoding="utf-8")
    ver, state = parse_tool_version(git_out, tool_specs["git"].version_regex)
    assert ver == "2.43.0"
    assert state == Presence.FOUND

    # 4. real_ngspice_42_ubuntu2404.txt
    ngspice_42 = (FIXTURES_DIR / "real_ngspice_42_ubuntu2404.txt").read_text(encoding="utf-8")
    ver, state = parse_tool_version(ngspice_42, tool_specs["ngspice"].version_regex)
    assert ver == "42"
    assert state == Presence.FOUND

    # 5. synthetic_ngspice_45.2.txt
    ngspice_45 = (FIXTURES_DIR / "synthetic_ngspice_45.2.txt").read_text(encoding="utf-8")
    ver, state = parse_tool_version(ngspice_45, tool_specs["ngspice"].version_regex)
    assert ver == "45.2"
    assert state == Presence.FOUND

    # 6. real_verilator_5.020_ubuntu2404.txt
    verilator_out = (FIXTURES_DIR / "real_verilator_5.020_ubuntu2404.txt").read_text(
        encoding="utf-8"
    )
    ver, state = parse_tool_version(verilator_out, tool_specs["verilator"].version_regex)
    assert ver == "5.020"
    assert state == Presence.FOUND

    # 7. synthetic_kicad_cli_9.0.2.txt
    kicad_out = (FIXTURES_DIR / "synthetic_kicad_cli_9.0.2.txt").read_text(encoding="utf-8")
    ver, state = parse_tool_version(kicad_out, tool_specs["kicad"].version_regex)
    assert ver == "9.0.2"
    assert state == Presence.FOUND

    # 8. real_dpkg_ngspice_version.txt
    dpkg_out = (FIXTURES_DIR / "real_dpkg_ngspice_version.txt").read_text(encoding="utf-8")
    norm_dpkg = normalize_debian_version(dpkg_out)
    assert norm_dpkg == "42"

    # 9. real_apt_policy_ngspice.txt
    apt_out = (FIXTURES_DIR / "real_apt_policy_ngspice.txt").read_text(encoding="utf-8")
    policy = parse_apt_policy(apt_out)
    assert policy["installed"] == "42"
    assert policy["candidate"] == "42"
    assert policy["raw_installed"] == "42+ds-3build1"
    assert policy["raw_candidate"] == "42+ds-3build1"

    # 10. synthetic_unparseable.txt
    unparseable_out = (FIXTURES_DIR / "synthetic_unparseable.txt").read_text(encoding="utf-8")
    ver, state = parse_tool_version(unparseable_out, tool_specs["ngspice"].version_regex)
    assert ver is None
    assert state == Presence.UNPARSEABLE
    assert state != Presence.MISSING


def test_debian_version_normalization():
    """Verify specific Debian package version edge cases."""
    assert normalize_debian_version("42+ds-3build1") == "42"
    assert normalize_debian_version("1:2.3-1") == "2.3"
    assert normalize_debian_version("4.1.0+dfsg-0ubuntu2.1") == "4.1.0"
    assert normalize_debian_version("2:5.020-1~bpo12+1") == "5.020"
    assert normalize_debian_version("0.37~git2020") == "0.37"


def test_version_component_lengths():
    """Verify 1, 2, 3, and 4 dotted components are accepted and >4 rejected."""
    assert normalize_debian_version("42") == "42"
    assert normalize_debian_version("0.37") == "0.37"
    assert normalize_debian_version("4.1.0") == "4.1.0"
    assert normalize_debian_version("5.020.1.2") == "5.020.1.2"
    assert normalize_debian_version("1.2.3.4.5") is None


def test_unparseable_never_returns_missing():
    """Verify corrupted or empty outputs transition to UNPARSEABLE, never MISSING."""
    ver, state = parse_tool_version("total nonsense", r"version-(\d+)")
    assert ver is None
    assert state == Presence.UNPARSEABLE
    assert state != Presence.MISSING

    ver, state = parse_tool_version("", r"version-(\d+)")
    assert ver is None
    assert state == Presence.UNPARSEABLE
    assert state != Presence.MISSING


def test_apt_policy_when_none_installed():
    """Verify parse_apt_policy handles candidate present but not installed."""
    sample = "ngspice:\n  Installed: (none)\n  Candidate: 42+ds-3build1\n"
    policy = parse_apt_policy(sample)
    assert policy["installed"] is None
    assert policy["candidate"] == "42"
    assert policy["raw_candidate"] == "42+ds-3build1"
