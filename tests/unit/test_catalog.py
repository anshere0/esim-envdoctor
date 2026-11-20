"""Unit tests for tool catalog loader and validation."""

import pytest

from esim_envdoctor.discovery.catalog import (
    get_tool_by_id,
    load_catalog,
    parse_tool_spec,
)
from esim_envdoctor.domain.enums import Tier
from esim_envdoctor.domain.exceptions import (
    CatalogNotFoundError,
    CatalogValidationError,
    ToolNotFoundError,
)


def test_load_default_catalog():
    """Verify tool_catalog.json loads and parses all 7 tools."""
    tools = load_catalog()
    assert len(tools) == 7

    ids = [t.id for t in tools]
    assert ids == ["ngspice", "kicad", "ghdl", "verilator", "openmodelica", "python", "git"]

    ngspice = get_tool_by_id(tools, "ngspice")
    assert ngspice.tier == Tier.CRITICAL
    assert ngspice.auto_install_allowed is True
    assert ngspice.apt_package == "ngspice"

    kicad = get_tool_by_id(tools, "kicad")
    assert kicad.tier == Tier.CRITICAL
    assert kicad.auto_install_allowed is False

    openmodelica = get_tool_by_id(tools, "openmodelica")
    assert openmodelica.auto_install_allowed is False
    assert openmodelica.apt_package is None


def test_get_tool_by_id_missing():
    """Verify ToolNotFoundError is raised for unknown tool id."""
    tools = load_catalog()
    with pytest.raises(ToolNotFoundError):
        get_tool_by_id(tools, "non_existent_tool_xyz")


def test_catalog_not_found(tmp_path):
    """Verify CatalogNotFoundError is raised when file does not exist."""
    missing_file = tmp_path / "does_not_exist.json"
    with pytest.raises(CatalogNotFoundError):
        load_catalog(missing_file)


def test_catalog_validation_errors():
    """Verify schema validation errors for malformed entries."""
    # Missing id
    with pytest.raises(CatalogValidationError):
        parse_tool_spec({})

    # Invalid tier
    bad_tier = {
        "id": "tool1",
        "name": "Tool 1",
        "tier": "super_critical",
        "role": "testing",
        "executables": {},
        "version_args": [],
        "version_regex": ".*",
    }
    with pytest.raises(CatalogValidationError):
        parse_tool_spec(bad_tier)


def test_load_default_catalog_from_other_cwd(tmp_path, monkeypatch):
    """Verify tool_catalog.json loads even when current working directory is elsewhere."""
    monkeypatch.chdir(tmp_path)
    tools = load_catalog()
    assert len(tools) == 7

