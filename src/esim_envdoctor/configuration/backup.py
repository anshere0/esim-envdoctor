"""Timestamped backup manager for configuration files."""

from __future__ import annotations

import contextlib
import shutil
from datetime import datetime, timezone
from pathlib import Path

_backup_seq = 0


def get_backup_timestamp() -> str:
    """Return formatted UTC timestamp for backup filenames."""
    global _backup_seq
    _backup_seq += 1
    now_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    return f"{now_str}_{_backup_seq:04d}"


def list_backups(config_path: Path | str) -> list[Path]:
    """List all timestamped backup files for a config path, sorted chronologically."""
    p = Path(config_path)
    parent = p.parent
    if not parent.is_dir():
        return []

    prefix = f"{p.name}.bak."
    backups = [f for f in parent.iterdir() if f.is_file() and f.name.startswith(prefix)]
    return sorted(backups, key=lambda f: f.name)


def prune_backups(config_path: Path | str, keep: int = 5) -> list[Path]:
    """Remove older backups exceeding the maximum retention count."""
    backups = list_backups(config_path)
    if len(backups) <= keep:
        return []

    to_delete = backups[:-keep]
    removed: list[Path] = []
    for f in to_delete:
        with contextlib.suppress(OSError):
            f.unlink()
            removed.append(f)
    return removed


def create_backup(config_path: Path | str, max_backups: int = 5) -> Path | None:
    """Create a timestamped backup of the configuration file and prune old backups."""
    p = Path(config_path)
    if not p.is_file():
        return None

    ts = get_backup_timestamp()
    backup_path = p.parent / f"{p.name}.bak.{ts}"
    try:
        shutil.copy2(p, backup_path)
    except OSError:
        return None

    prune_backups(p, keep=max_backups)
    return backup_path
