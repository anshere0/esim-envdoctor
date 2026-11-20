"""Atomic JSON configuration store with crash-safety and backup creation."""

from __future__ import annotations

import contextlib
import json
import os
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Any

import platformdirs

from esim_envdoctor.configuration.backup import create_backup
from esim_envdoctor.configuration.validator import validate_config_dict
from esim_envdoctor.domain.exceptions import ConfigurationError
from esim_envdoctor.domain.models import ConfigFile


def get_config_dir() -> Path:
    """Resolve configuration directory honoring ENVDOCTOR_HOME override."""
    env_home = os.environ.get("ENVDOCTOR_HOME")
    base = Path(env_home) if env_home else Path(platformdirs.user_config_dir("esim-envdoctor"))
    base.mkdir(parents=True, exist_ok=True)
    return base


def get_config_path(config_dir: Path | None = None) -> Path:
    """Return default or configured path to config.json."""
    return (config_dir or get_config_dir()) / "config.json"


def config_to_dict(config: ConfigFile) -> dict[str, Any]:
    """Serialize ConfigFile to dictionary."""
    return asdict(config)


def dict_to_config(data: dict[str, Any]) -> ConfigFile:
    """Deserialize dictionary into ConfigFile domain model."""
    valid, errors = validate_config_dict(data)
    if not valid:
        raise ConfigurationError(f"Invalid configuration data: {'; '.join(errors)}")

    return ConfigFile(
        schema_version=data.get("schema_version", 1),
        esim=dict(data.get("esim", {})),
        tools=dict(data.get("tools", {})),
        preferences=dict(data.get("preferences", {})),
    )


class ConfigStore:
    """Atomic configuration store implementing IConfigStore protocol."""

    def __init__(self, config_path: Path | str | None = None) -> None:
        self.config_path = Path(config_path) if config_path else get_config_path()

    def load(self) -> ConfigFile:
        """Load user configuration from disk or return default ConfigFile if absent."""
        if not self.config_path.is_file():
            return ConfigFile()

        try:
            raw = self.config_path.read_text(encoding="utf-8")
            data = json.loads(raw)
            return dict_to_config(data)
        except (json.JSONDecodeError, OSError) as err:
            msg = f"Failed to read config from {self.config_path}: {err}"
            raise ConfigurationError(msg) from err

    def save(self, config: ConfigFile) -> None:
        """Atomically write ConfigFile to disk with timestamped backup."""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)

        if self.config_path.is_file():
            create_backup(self.config_path, max_backups=5)

        data = config_to_dict(config)
        payload = json.dumps(data, indent=2)

        dir_path = self.config_path.parent
        with tempfile.NamedTemporaryFile("w", dir=dir_path, delete=False, encoding="utf-8") as tf:
            tf.write(payload)
            tf.flush()
            os.fsync(tf.fileno())
            temp_name = tf.name

        try:
            os.replace(temp_name, self.config_path)
        except OSError as err:
            with contextlib.suppress(OSError):
                os.remove(temp_name)
            raise ConfigurationError(f"Atomic configuration save failed: {err}") from err
