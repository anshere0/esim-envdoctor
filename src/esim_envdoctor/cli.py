"""CLI presentation layer for eSim EnvDoctor."""

from __future__ import annotations

import argparse
import sys

from esim_envdoctor import __version__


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
    parser.parse_args(argv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
