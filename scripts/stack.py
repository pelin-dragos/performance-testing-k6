"""Start the application under test with its monitoring, and run k6 against it.

Usage: python scripts/stack.py {up|reset|smoke|down}
       python scripts/stack.py data [extra products]
       python scripts/stack.py run <script.js> [k6 options...]
       python scripts/stack.py measure <script.js> [k6 options...]

  up     fetch the pinned sources, build, start everything, seed the database
  reset  drop and re-seed the database and empty the cache
  data   add the test users, and optionally many more products
  run    run a script from k6/ and send its metrics to Prometheus
  measure  reset, add the test users, then run: every measured run starts from the same state.
           Set PERF_PRODUCTS=5000 to measure on the larger catalogue.
  smoke  up, then run the smoke test: the one command that proves the setup works
  down   stop everything and remove the volumes
"""

from __future__ import annotations

import os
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

PERF_USERS = 50  # must match k6/lib/auth.js
MAX_EXTRA_PRODUCTS = 100_000


# Extra compose files, set by experiments. Every compose call must see them: otherwise `run`
# would notice a difference and recreate the application with the default settings.
OVERRIDES: list[Path] = []


def compose_command(*args: str) -> list[str]:
    files = [part for path in (COMPOSE_FILE, *OVERRIDES) for part in ("-f", str(path))]
    return ["docker", "compose", *files, *args]


def compose(*args: str) -> int:
    return subprocess.run(compose_command(*args)).returncode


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


def data_sql(extra_products: int) -> str:
    """SQL that adds test users and copies of seeded products. Repeatable after `reset`.

    Users are inserted directly because registration calls an external password-breach service,
    and load tests must not send traffic to hosts we do not own. They copy the seeded
    customer's password hash.
    """
    if not 0 <= extra_products <= MAX_EXTRA_PRODUCTS:
        raise ValueError(f"extra products must be between 0 and {MAX_EXTRA_PRODUCTS}")
    sql = f"""
SET SESSION max_recursive_iterations = {MAX_EXTRA_PRODUCTS + 1};
INSERT INTO users (id, first_name, last_name, street, city, country, dob, email, password, role)
WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < {PERF_USERS})
SELECT CONCAT('PERFUSER', LPAD(i, 18, '0')), 'Perf', 'User', street, city, country, dob,
       CONCAT('perf', i, '@example.test'), password, 'user'
FROM n JOIN users ON email = 'customer@practicesoftwaretesting.com';
"""
    if extra_products:
        sql += f"""
INSERT INTO products (id, name, description, stock, price, is_location_offer, is_rental,
                      co2_rating, brand_id, category_id, product_image_id)
WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < {extra_products}),
seed AS (SELECT p.*, ROW_NUMBER() OVER (ORDER BY id) - 1 AS k, COUNT(*) OVER () AS total
         FROM products p)
SELECT CONCAT('PERFPROD', LPAD(i, 18, '0')), CONCAT(name, ' ', i), description, stock, price,
       is_location_offer, is_rental, co2_rating, brand_id, category_id, product_image_id
FROM n JOIN seed ON k = i % total;
"""
    return sql


def data(extra_products: str = "0") -> None:
    try:
        sql = data_sql(int(extra_products))
    except ValueError as error:
        sys.exit(str(error))
    command = compose_command("exec", "-T", "mariadb", "mysql", "-uroot", "-proot", "toolshop")
    code = subprocess.run(command, input=sql, text=True).returncode
    if code:
        sys.exit(code)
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
    # Created here, or Docker creates it owned by root on Linux. The k6 image runs as an
    # unprivileged user that is not ours, so everyone may write to it (it only holds our own
    # run reports).
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    reports.chmod(0o777)
    try:
        arguments = k6_arguments(script, list(extra))
    except ValueError as error:
        sys.exit(str(error))
    code = compose(*arguments)
    if code:
        sys.exit(code)


def measure(script: str, *extra: str) -> None:
    reset()
    data(os.environ.get("PERF_PRODUCTS", "0"))
    run(script, *extra)


def smoke() -> None:
    up()
    data()
    run("smoke.js", "-e", "THINK=0")


def down() -> None:
    checked("--profile", "load", "--profile", "setup", "down", "--volumes", "--remove-orphans")


COMMANDS = {"up": up, "reset": reset, "down": down, "smoke": smoke}


def main(argv: list[str]) -> None:
    if len(argv) >= 2 and argv[0] in ("run", "measure"):
        (run if argv[0] == "run" else measure)(argv[1], *argv[2:])
    elif argv[:1] == ["data"] and len(argv) <= 2:
        data(*argv[1:])
    elif len(argv) == 1 and argv[0] in COMMANDS:
        COMMANDS[argv[0]]()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
