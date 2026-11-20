"""Basic version test."""

from esim_envdoctor import __version__


def test_version() -> None:
    """Verify package version string."""
    assert __version__ == "0.1.0"
