"""Run every unit test of the repository.

    python3 tools/run_tests.py

A test lives in a folder named `tests`, beside the code it tests. This finds every
such folder under `tools/` and runs each with unittest's own discovery, so a new
folder of tests needs no line in CI. It ends with 1 if a test fails, and if a
folder of tests holds none.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent


def folders() -> list[Path]:
    """Return every folder of tests, sorted."""
    return sorted(path for path in TOOLS.rglob("tests") if path.is_dir())


def main() -> int:
    """Run each folder's tests in a process of its own, and say which failed."""
    failed = []
    for folder in folders():
        name = folder.relative_to(TOOLS.parent).as_posix()
        print(f"== {name}", flush=True)
        if not any(folder.glob("test_*.py")):
            print("no test in this folder", file=sys.stderr)
            failed.append(name)
            continue
        command = [sys.executable, "-m", "unittest", "discover", "-s", str(folder)]
        if subprocess.run(command, check=False).returncode != 0:
            failed.append(name)
    if failed:
        print(f"run_tests.py: failed: {', '.join(failed)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
