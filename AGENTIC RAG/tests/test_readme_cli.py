"""The CLI command documented in the README must find the agentic_rag package."""

import re
import shlex
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def documented_cli_command() -> list[str]:
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    match = re.search(r"^(python\S* .*agentic_rag.*)$", readme, flags=re.MULTILINE)
    assert match, "README should document the CLI command"
    return shlex.split(match.group(1))


def test_documented_cli_command_resolves_package():
    command = documented_cli_command()
    command[0] = sys.executable
    # Import the entry module without running the crew, then check the package loaded.
    if command[1] == "-m":
        probe = [command[0], "-c", f"import importlib; importlib.import_module({command[2]!r})"]
    else:
        script = command[1]
        probe = [
            command[0],
            "-c",
            "import runpy, sys; sys.argv=[sys.argv[1]]; "
            "g = runpy.run_path(sys.argv[0], run_name='probe'); "
            "assert 'agentic_rag.crew_factory' in sys.modules",
            script,
        ]
    result = subprocess.run(probe, cwd=PROJECT_ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
