"""Start the application under test with its monitoring, and run k6 against it.

Usage: python scripts/stack.py {up|reset|down}
       python scripts/stack.py run <script.js> [k6 options...]
       python scripts/stack.py smoke

  up     fetch the pinned sources, build, start everything, seed the database
  reset  drop and re-seed the database and empty the cache
  run    run a script from k6/ and send its metrics to Prometheus
  smoke  up, then run the smoke test: the one command that proves the setup works
  down   stop everything and remove the volumes
"""

from __future__ import annotations

import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLONE_DIR = ROOT / ".toolshop"
COMPOSE_FILE = ROOT / "docker" / "compose.yml"
K6_DIR = ROOT / "k6"

REPO_URL = "https://github.com/testsmith-io/practice-software-testing.git"
TAG = "2.0"  # last upstream release published under the MIT license
COMMIT = "fbe6d4165262001eccec0a39d08c3567fa154192"

READY_URL = "http://127.0.0.1:8091/products"
READY_TIMEOUT_SECONDS = 180


def compose(*args: str) -> int:
    return subprocess.run(["docker", "compose", "-f", str(COMPOSE_FILE), *args]).returncode


def checked(*args: str) -> None:
    code = compose(*args)
    if code:
        sys.exit(code)


def fetch() -> None:
    if not CLONE_DIR.exists():
        subprocess.run(
            ["git", "clone", "--depth", "1", "--branch", TAG, REPO_URL, str(CLONE_DIR)], check=True
        )
    head = subprocess.run(
        ["git", "-C", str(CLONE_DIR), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if head != COMMIT:
        sys.exit(
            f"Unexpected commit in {CLONE_DIR}: {head} (expected {COMMIT}). Remove the folder."
        )


def reset() -> None:
    """Same data and an empty cache, so two runs start from the same state.

    Toolshop caches listings in files, which survive a re-seed and would point at old IDs.
    """
    checked("exec", "-T", "laravel-api", "php", "artisan", "migrate:fresh", "--seed", "--force")
    checked("exec", "-T", "laravel-api", "php", "artisan", "cache:clear")


def wait_until_ready() -> None:
    deadline = time.monotonic() + READY_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(READY_URL, timeout=10) as response:
                if response.status == 200:
                    return
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(2)
    sys.exit(f"Toolshop API did not become ready within {READY_TIMEOUT_SECONDS}s.")


def up() -> None:
    fetch()
    checked("build")
    checked("--profile", "setup", "run", "--rm", "composer")
    checked("up", "-d", "--wait")
    reset()
    wait_until_ready()
    print("Ready. API http://127.0.0.1:8091  Grafana http://127.0.0.1:3000", flush=True)


def k6_arguments(script: str, extra: list[str]) -> list[str]:
    """Compose arguments for one k6 run. Only scripts that live in k6/ are accepted."""
    if Path(script).name != script or not (K6_DIR / script).is_file():
        raise ValueError(f"No such script in k6/: {script}")
    return [
        "--profile", "load", "run", "--rm", "k6",
        "run", "-o", "experimental-prometheus-rw", "--tag", f"testid={Path(script).stem}",
        *extra, f"/k6/{script}",
    ]  # fmt: skip


def run(script: str, *extra: str) -> None:
    """Exit with k6's own code, so a crossed threshold fails the caller (and CI)."""
    try:
        arguments = k6_arguments(script, list(extra))
    except ValueError as error:
        sys.exit(str(error))
    code = compose(*arguments)
    if code:
        sys.exit(code)


def smoke() -> None:
    up()
    run("smoke.js")


def down() -> None:
    checked("--profile", "load", "--profile", "setup", "down", "--volumes", "--remove-orphans")


COMMANDS = {"up": up, "reset": reset, "down": down, "smoke": smoke}


def main(argv: list[str]) -> None:
    if len(argv) >= 2 and argv[0] == "run":
        run(argv[1], *argv[2:])
    elif len(argv) == 1 and argv[0] in COMMANDS:
        COMMANDS[argv[0]]()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
