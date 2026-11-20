"""Unit tests for configuration store, backup rotation, validation, and environment overlay."""

from __future__ import annotations

import contextlib
import json
import os
from pathlib import Path

import pytest

from esim_envdoctor.cli import main
from esim_envdoctor.configuration.backup import create_backup, list_backups, prune_backups
from esim_envdoctor.configuration.store import ConfigStore
from esim_envdoctor.configuration.validator import validate_config_dict, verify_path_properties
from esim_envdoctor.discovery.scanner import ToolScanner
from esim_envdoctor.domain.enums import Presence, Tier
from esim_envdoctor.domain.exceptions import ConfigurationError
from esim_envdoctor.domain.models import CommandResult, ConfigFile, ToolSpec
from esim_envdoctor.platform.environment import build_child_env
from esim_envdoctor.services.config_service import ConfigService


class FakeRunner:
    """Mock runner simulating command executions."""

    def __init__(self, responses: dict[tuple[str, ...], CommandResult] | None = None) -> None:
        self.responses = responses or {}
        self.calls: list[list[str]] = []

    def run(
        self,
        cmd: list[str],
        timeout: float = 10.0,
        env: dict[str, str] | None = None,
        cwd: str | Path | None = None,
    ) -> CommandResult:
        self.calls.append(cmd)
        key = tuple(cmd)
        if key in self.responses:
            return self.responses[key]
        return CommandResult(
            argv=list(cmd),
            returncode=0,
            stdout="** ngspice-42 : Circuit level simulation program\n",
            stderr="",
            duration_s=0.01,
        )


def _make_dummy_executable(path: Path) -> Path:
    """Create a dummy executable file."""
    path.write_text("#!/bin/sh\necho test\n", encoding="utf-8")
    with contextlib.suppress(OSError):
        os.chmod(path, 0o755)
    return path


def test_crash_safety_keeps_original_intact(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ensure atomic write failure does not corrupt original config or leave temp files."""
    config_file = tmp_path / "config.json"
    store = ConfigStore(config_path=config_file)

    initial_cfg = ConfigFile(schema_version=1, esim={"target_release": "2.6"})
    store.save(initial_cfg)
    initial_text = config_file.read_text(encoding="utf-8")

    def broken_replace(src: str, dst: str) -> None:
        raise OSError("Simulated disk error or write interruption")

    monkeypatch.setattr(os, "replace", broken_replace)

    new_cfg = ConfigFile(schema_version=1, esim={"target_release": "3.0"})
    with pytest.raises(ConfigurationError):
        store.save(new_cfg)

    assert config_file.read_text(encoding="utf-8") == initial_text
    temp_files = [
        f for f in tmp_path.iterdir()
        if f.name != "config.json" and not f.name.startswith("config.json.bak.")
    ]
    assert len(temp_files) == 0


def test_backup_creation_and_rotation(tmp_path: Path) -> None:
    """Ensure timestamped backups are rotated, keeping at most 5 backups."""
    config_file = tmp_path / "config.json"
    store = ConfigStore(config_path=config_file)

    for i in range(8):
        cfg = ConfigFile(
            schema_version=1,
            esim={"target_release": f"2.{i}", "install_source": "native"},
        )
        store.save(cfg)

    backups = list_backups(config_file)
    assert len(backups) == 5
    assert all(b.name.startswith("config.json.bak.") for b in backups)


def test_backup_pruning_under_threshold(tmp_path: Path) -> None:
    """Ensure prune_backups leaves backups intact when count is below limit."""
    config_file = tmp_path / "config.json"
    config_file.write_text("{}", encoding="utf-8")

    for _ in range(3):
        create_backup(config_file, max_backups=5)

    backups = list_backups(config_file)
    assert len(backups) == 3
    removed = prune_backups(config_file, keep=5)
    assert len(removed) == 0
    assert len(list_backups(config_file)) == 3


def test_verify_path_properties_rejects_invalid(tmp_path: Path) -> None:
    """Ensure path validation rejects non-absolute, non-existent, and directory paths."""
    ok, err = verify_path_properties("relative/bin/ngspice")
    assert not ok
    assert "must be absolute" in (err or "")

    ok, err = verify_path_properties(str(tmp_path / "nonexistent_binary"))
    assert not ok
    assert "does not exist" in (err or "")

    ok, err = verify_path_properties(str(tmp_path))
    assert not ok
    assert "not a regular file" in (err or "")


def test_config_service_set_path_rejects_invalid_path(tmp_path: Path) -> None:
    """Ensure set_path rejects invalid paths without updating store."""
    config_file = tmp_path / "config.json"
    store = ConfigStore(config_path=config_file)
    svc = ConfigService(store=store)

    ok, msg = svc.set_path("ngspice", "relative/bin/ngspice")
    assert not ok
    assert "must be absolute" in msg

    ok, msg = svc.set_path("ngspice", str(tmp_path / "does_not_exist"))
    assert not ok
    assert "does not exist" in msg

    cfg = store.load()
    assert "ngspice" not in cfg.tools


def test_config_service_set_path_rejects_probe_failure(tmp_path: Path) -> None:
    """Ensure set_path fails and does not save if tool version probe fails."""
    config_file = tmp_path / "config.json"
    fake_exe = _make_dummy_executable(tmp_path / "ngspice.exe")
    store = ConfigStore(config_path=config_file)

    runner = FakeRunner({
        (str(fake_exe.resolve()), "--version"): CommandResult(
            argv=[str(fake_exe.resolve()), "--version"],
            returncode=1,
            stdout="",
            stderr="Segmentation fault",
            duration_s=0.01,
        )
    })

    svc = ConfigService(store=store, command_runner=runner)
    ok, msg = svc.set_path("ngspice", str(fake_exe))
    assert not ok
    assert "probe failed" in msg.lower() or "broken" in msg.lower()

    cfg = store.load()
    assert "ngspice" not in cfg.tools


def test_config_service_set_and_unset_path(tmp_path: Path) -> None:
    """Ensure successful set-path persists override and unset-path removes it."""
    config_file = tmp_path / "config.json"
    fake_exe = _make_dummy_executable(tmp_path / "ngspice.exe")
    store = ConfigStore(config_path=config_file)

    runner = FakeRunner({
        (str(fake_exe.resolve()), "--version"): CommandResult(
            argv=[str(fake_exe.resolve()), "--version"],
            returncode=0,
            stdout="** ngspice-42 : Circuit level simulation program\n",
            stderr="",
            duration_s=0.01,
        )
    })

    svc = ConfigService(store=store, command_runner=runner)
    ok, msg = svc.set_path("ngspice", str(fake_exe))
    assert ok
    assert "Successfully set path" in msg

    cfg = store.load()
    assert "ngspice" in cfg.tools
    assert cfg.tools["ngspice"]["executable_path"] == str(fake_exe.resolve())

    ok, msg = svc.unset_path("ngspice")
    assert ok
    assert "Removed path override" in msg

    cfg2 = store.load()
    assert "ngspice" not in cfg2.tools


def test_override_wins_in_scanner(tmp_path: Path) -> None:
    """Ensure configured tool path override takes precedence in ToolScanner."""
    fake_exe = _make_dummy_executable(tmp_path / "custom_ngspice.exe")
    ngspice_spec = ToolSpec(
        id="ngspice",
        name="Ngspice",
        tier=Tier.CRITICAL,
        role="circuit_simulation",
        executables={"linux": ["ngspice"], "windows": ["ngspice.exe"]},
        version_args=["--version"],
        version_regex=r"ngspice-(\d+(?:\.\d+)*)",
        smoke_test="voltage_divider",
        apt_package="ngspice",
    )

    runner = FakeRunner({
        (str(fake_exe.resolve()), "--version"): CommandResult(
            argv=[str(fake_exe.resolve()), "--version"],
            returncode=0,
            stdout="** ngspice-42 : Circuit level simulation program\n",
            stderr="",
            duration_s=0.01,
        )
    })

    scanner = ToolScanner(
        command_runner=runner,
        host_os="linux",
        config_overrides={"ngspice": str(fake_exe.resolve())},
    )

    det = scanner.scan_tool(ngspice_spec)
    assert det.presence == Presence.FOUND
    assert det.executable_path == str(fake_exe.resolve())
    assert det.source == "config"
    assert det.parsed_version == "42"


def test_build_child_env_leaves_os_environ_untouched(tmp_path: Path) -> None:
    """Ensure build_child_env does not mutate global os.environ and prepends directories."""
    orig_env = dict(os.environ)

    tool_dir_1 = tmp_path / "bin1"
    tool_dir_2 = tmp_path / "bin2"
    tool_dir_1.mkdir()
    tool_dir_2.mkdir()
    exe1 = _make_dummy_executable(tool_dir_1 / "ngspice")
    exe2 = _make_dummy_executable(tool_dir_2 / "ghdl")

    cfg = ConfigFile(
        tools={
            "ngspice": {"executable_path": str(exe1), "enabled": True},
            "ghdl": {"executable_path": str(exe2), "enabled": True},
            "disabled_tool": {"executable_path": "/opt/dummy/bin/tool", "enabled": False},
        }
    )

    child_env = build_child_env(cfg)

    # os.environ must NOT be changed
    assert os.environ == orig_env

    # child_env must have directories prepended to PATH
    path_entries = child_env["PATH"].split(os.pathsep)
    assert str(tool_dir_1) in path_entries
    assert str(tool_dir_2) in path_entries
    assert "/opt/dummy/bin" not in path_entries

    idx1 = path_entries.index(str(tool_dir_1))
    idx2 = path_entries.index(str(tool_dir_2))
    assert idx1 < 2 and idx2 < 2


def test_validate_config_dict_schema() -> None:
    """Ensure schema validation catches invalid versions and missing sections."""
    valid, errors = validate_config_dict({"schema_version": 2})
    assert not valid
    assert any("Unsupported schema_version" in e for e in errors)

    valid, errors = validate_config_dict({
        "schema_version": 1,
        "esim": {"install_source": "invalid_source"},
        "tools": {},
    })
    assert not valid
    assert any("Invalid install_source" in e for e in errors)

    valid, errors = validate_config_dict({
        "schema_version": 1,
        "esim": {"install_source": "native"},
        "tools": {"ngspice": {"executable_path": "/valid/path"}},
        "preferences": {},
    })
    assert valid
    assert len(errors) == 0


def test_config_cli_dispatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Ensure config CLI show, set-path, unset-path, and validate commands work."""
    cfg_file = tmp_path / "config.json"
    fake_exe = _make_dummy_executable(tmp_path / "ngspice.exe")

    store = ConfigStore(config_path=cfg_file)
    runner = FakeRunner({
        (str(fake_exe.resolve()), "--version"): CommandResult(
            argv=[str(fake_exe.resolve()), "--version"],
            returncode=0,
            stdout="** ngspice-42 : Circuit level simulation program\n",
            stderr="",
            duration_s=0.01,
        )
    })

    monkeypatch.setattr(
        "esim_envdoctor.cli.ConfigService",
        lambda: ConfigService(store=store, command_runner=runner),
    )

    # show empty
    rc = main(["config", "show", "--json"])
    assert rc == 0
    out = capsys.readouterr().out
    data = json.loads(out)
    assert data["schema_version"] == 1

    # set-path
    rc = main(["config", "set-path", "ngspice", str(fake_exe)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Successfully set path" in out

    # validate
    rc = main(["config", "validate", "--json"])
    assert rc == 0
    out = capsys.readouterr().out
    val_data = json.loads(out)
    assert val_data["valid"] is True

    # unset-path
    rc = main(["config", "unset-path", "ngspice"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Removed path override" in out
