"""Tool catalog loader and validator."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from esim_envdoctor.domain.enums import Tier
from esim_envdoctor.domain.exceptions import (
    CatalogNotFoundError,
    CatalogValidationError,
    ToolNotFoundError,
)
from esim_envdoctor.domain.models import ToolSpec


def _find_default_catalog_path() -> Path:
    """Resolve default path to config/tool_catalog.json."""
    cwd_path = Path.cwd() / "config" / "tool_catalog.json"
    if cwd_path.is_file():
        return cwd_path

    # Check relative to this module root (e.g. repo root)
    module_root = Path(__file__).resolve().parent.parent.parent.parent
    repo_path = module_root / "config" / "tool_catalog.json"
    if repo_path.is_file():
        return repo_path

    return cwd_path


def _validate_catalog_fields(raw: dict[str, Any], tool_id: str) -> None:
    """Validate type constraints of tool metadata fields."""
    if not isinstance(raw.get("role"), str):
        raise CatalogValidationError(f"Tool '{tool_id}' missing 'role' string")
    if not isinstance(raw.get("executables"), dict):
        raise CatalogValidationError(f"Tool '{tool_id}' missing 'executables' dict")
    v_args = raw.get("version_args")
    if not isinstance(v_args, list) or not all(isinstance(x, str) for x in v_args):
        raise CatalogValidationError(f"Tool '{tool_id}' 'version_args' must be a list of strings")
    v_regex = raw.get("version_regex")
    if not isinstance(v_regex, str) or not v_regex:
        raise CatalogValidationError(f"Tool '{tool_id}' missing 'version_regex' string")
    apt_pkg = raw.get("apt_package")
    if apt_pkg is not None and not isinstance(apt_pkg, str):
        raise CatalogValidationError(f"Tool '{tool_id}' 'apt_package' must be string or null")
    if not isinstance(raw.get("capabilities", []), list):
        raise CatalogValidationError(f"Tool '{tool_id}' 'capabilities' must be a list")
    if not isinstance(raw.get("windows_search_globs", []), list):
        raise CatalogValidationError(f"Tool '{tool_id}' 'windows_search_globs' must be a list")


def parse_tool_spec(raw: dict[str, Any], index: int = 0) -> ToolSpec:
    """Parse and validate a single tool entry dictionary."""
    if not isinstance(raw, dict):
        raise CatalogValidationError(f"Tool at index {index} must be an object")

    tool_id = raw.get("id")
    if not isinstance(tool_id, str) or not tool_id.strip():
        raise CatalogValidationError(f"Tool at index {index} missing non-empty 'id'")

    name = raw.get("name")
    if not isinstance(name, str) or not name.strip():
        raise CatalogValidationError(f"Tool '{tool_id}' missing non-empty 'name'")

    try:
        tier = Tier(raw.get("tier"))
    except (ValueError, KeyError):
        valid = [t.value for t in Tier]
        raise CatalogValidationError(
            f"Tool '{tool_id}' has invalid tier '{raw.get('tier')}'. Expected one of: {valid}"
        ) from None

    _validate_catalog_fields(raw, tool_id)
    apt_package = raw.get("apt_package")
    auto_install = raw.get("auto_install_allowed")
    if auto_install is None:
        auto_install = bool(apt_package)
    elif not isinstance(auto_install, bool):
        raise CatalogValidationError(f"Tool '{tool_id}' 'auto_install_allowed' must be a boolean")

    return ToolSpec(
        id=tool_id,
        name=name,
        tier=tier,
        role=raw["role"],
        executables={k: list(v) for k, v in raw["executables"].items()},
        version_args=list(raw["version_args"]),
        version_regex=raw["version_regex"],
        apt_package=apt_package,
        auto_install_allowed=auto_install,
        smoke_test=raw.get("smoke_test"),
        capabilities=tuple(raw.get("capabilities", [])),
        docs_url=raw.get("docs_url", ""),
        role_evidence=raw.get("role_evidence", ""),
        version_regex_status=raw.get("version_regex_status", ""),
        apt_package_status=raw.get("apt_package_status", ""),
        windows_search_globs=tuple(raw.get("windows_search_globs", [])),
    )


def load_catalog(path: str | Path | None = None) -> list[ToolSpec]:
    """Load and validate the tool catalog from JSON file."""
    catalog_path = Path(path) if path is not None else _find_default_catalog_path()

    if not catalog_path.is_file():
        raise CatalogNotFoundError(f"Tool catalog not found at: {catalog_path}")

    try:
        with open(catalog_path, encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as exc:
        raise CatalogValidationError(f"Invalid JSON in catalog file {catalog_path}: {exc}") from exc
    except OSError as exc:
        raise CatalogValidationError(f"Cannot read catalog file {catalog_path}: {exc}") from exc

    if not isinstance(data, dict):
        raise CatalogValidationError(f"Catalog root must be a JSON object, got {type(data)}")

    raw_tools = data.get("tools")
    if not isinstance(raw_tools, list):
        raise CatalogValidationError("Catalog missing 'tools' list")

    specs: list[ToolSpec] = []
    seen_ids: set[str] = set()

    for idx, raw_item in enumerate(raw_tools):
        spec = parse_tool_spec(raw_item, index=idx)
        if spec.id in seen_ids:
            raise CatalogValidationError(f"Duplicate tool id '{spec.id}' in catalog")
        seen_ids.add(spec.id)
        specs.append(spec)

    return specs


def get_tool_by_id(tools: list[ToolSpec], tool_id: str) -> ToolSpec:
    """Retrieve ToolSpec by ID or raise ToolNotFoundError."""
    for tool in tools:
        if tool.id == tool_id:
            return tool
    raise ToolNotFoundError(f"Tool '{tool_id}' not found in catalog")
