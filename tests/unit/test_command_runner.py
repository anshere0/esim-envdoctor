"""Unit tests for isolated process execution runner."""

import sys

import pytest

from esim_envdoctor.execution.command_runner import CommandRunner


@pytest.fixture
def runner():
    """Create CommandRunner instance."""
    return CommandRunner()


def test_missing_executable(runner):
    """Verify missing executable returns mapped CommandResult without crashing."""
    result = runner.run(["non_existent_binary_xyz_12345"])
    assert result.returncode is None
    assert result.timed_out is False
    assert result.error is not None
    assert result.stdout == ""
    assert result.stderr == ""


def test_command_timeout(runner):
    """Verify timeout triggers terminate->kill and maps to timed_out=True."""
    code = "import time; time.sleep(5)"
    result = runner.run([sys.executable, "-c", code], timeout=0.2)
    assert result.timed_out is True
    assert result.error is not None
    assert "timed out" in result.error.lower()


def test_nonzero_exit_code(runner):
    """Verify non-zero exit code is captured correctly."""
    code = "import sys; sys.exit(42)"
    result = runner.run([sys.executable, "-c", code])
    assert result.returncode == 42
    assert result.timed_out is False
    assert result.error is None


def test_non_utf8_output_handling(runner):
    """Verify non-UTF-8 bytes are safely handled using errors='replace'."""
    code = "import sys; sys.stdout.buffer.write(b'HELLO\\xff\\xfeWORLD\\n')"
    result = runner.run([sys.executable, "-c", code])
    assert result.returncode == 0
    assert "HELLO" in result.stdout
    assert "WORLD" in result.stdout
    assert "\ufffd" in result.stdout  # Replacement character


def test_custom_environment_variable(runner):
    """Verify environment dict is passed as a copy to child process."""
    code = "import os; print(os.environ.get('ENVDOCTOR_TEST_FLAG', 'MISSING'))"
    result = runner.run([sys.executable, "-c", code], env={"ENVDOCTOR_TEST_FLAG": "ACTIVE_123"})
    assert result.returncode == 0
    assert result.stdout.strip() == "ACTIVE_123"


def test_bounded_tail_lines(runner):
    """Verify output is bounded to the last 2000 lines."""
    code = "for i in range(2500): print(f'line_{i}')"
    result = runner.run([sys.executable, "-c", code])
    assert result.returncode == 0
    lines = result.stdout.splitlines()
    assert len(lines) == 2000
    assert lines[0] == "line_500"
    assert lines[-1] == "line_2499"


def test_invalid_argv_types(runner):
    """Verify TypeError is raised if argv is not a list of strings."""
    with pytest.raises(TypeError):
        runner.run("not a list")  # type: ignore[arg-type]

    with pytest.raises(TypeError):
        runner.run(["echo", 123])  # type: ignore[list-item]


def test_empty_argv(runner):
    """Verify empty argv returns error result."""
    result = runner.run([])
    assert result.returncode == 1
    assert result.error == "Empty argv provided"


@pytest.mark.stress
def test_stress_200000_lines(runner):
    """Stress test: child prints 200,000 lines; finishes < 30 s; bounded memory."""
    import time

    code = "for i in range(200000):\n    print(i)"
    t0 = time.monotonic()
    result = runner.run([sys.executable, "-c", code], timeout=30.0)
    elapsed = time.monotonic() - t0

    assert elapsed < 30.0
    assert result.returncode == 0
    lines = result.stdout.splitlines()
    assert len(lines) == 2000
    assert lines[-1] == "199999"


def test_command_timeout_clean_kill(runner):
    """Verify timed out process is cleanly terminated within timeout period."""
    import time

    code = "import time\nwhile True:\n    time.sleep(0.1)"
    t0 = time.monotonic()
    result = runner.run([sys.executable, "-c", code], timeout=0.3)
    elapsed = time.monotonic() - t0

    assert result.timed_out is True
    assert elapsed < 2.5
    assert "timed out after 0.3 seconds" in (result.error or "")

