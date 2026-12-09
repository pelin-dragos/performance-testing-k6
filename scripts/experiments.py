"""Change one setting at a time and measure whether it makes a difference.

Usage: python scripts/experiments.py [repetitions]        (default 3, about 25 minutes each)
       python scripts/experiments.py check <variant>      apply a variant and verify it only

Every variant is the default stack plus one change. The variants take turns, in a different
order in each round, so a slow drift of the machine does not favour one of them. The hypotheses
below were written before the first measured run. Writes results/experiments.{json,md}.
"""

from __future__ import annotations

import json
import statistics
import subprocess
import sys
from dataclasses import dataclass
from typing import Any

import baseline
import load
import stack

EXPERIMENTS_DIR = stack.ROOT / "docker" / "experiments"
CONTROL = "control"
DEFAULT_REPETITIONS = 3
MIN_REPETITIONS = 3


@dataclass(frozen=True)
class Variant:
    change: str
    hypothesis: str
    verify: str  # shell command inside the API container
    expect: str  # text its output must contain, spaces removed
    override: str | None = None
    prepare: str | None = None


ABOUT = "cd /var/www && php artisan about --json"
VARIANTS = {
    CONTROL: Variant("none", "-", ABOUT, '"debug_mode":true'),
    "pool-10": Variant(
        "10 PHP workers instead of 5",
        "No more requests per second: the CPU is already the limit.",
        "php-fpm -tt 2>&1",
        "pm.max_children=10",
        override="pool-10.yml",
    ),
    "no-timestamps": Variant(
        "OPcache does not check files for changes",
        "No measurable difference: files are checked at most once a minute.",
        'php -r \'echo "v=", ini_get("opcache.validate_timestamps");\' 2>/dev/null',
        "v=0",
        override="no-timestamps.yml",
    ),
    "debug-off": Variant(
        "APP_DEBUG=false",
        "Slightly less CPU per request.",
        ABOUT,
        '"debug_mode":false',
        override="debug-off.yml",
    ),
    "config-cache": Variant(
        "Laravel configuration cached into one file",
        "Clearly less CPU per request and more requests per second.",
        ABOUT,
        '"config":true',
        prepare="cd /var/www && php artisan config:cache",
    ),
    "no-cache": Variant(
        "no application cache",
        "More database work and slower reads; fewer requests per second.",
        ABOUT,
        '"cache":"array"',
        override="no-cache.yml",
    ),
}

# key: (heading, decimals)
METRICS = {
    "normalReadP95": ("Read p95 ms, normal", 1),
    "normalWriteP95": ("Write p95 ms, normal", 1),
    "normalApiCpu": ("API CPU cores, normal", 3),
    "normalDbCpu": ("DB CPU cores, normal", 3),
    "overloadRps": ("Requests/s, overload", 0),
    "overloadReadP95": ("Read p95 ms, overload", 0),
}


def in_api(command: str) -> str:
    result = subprocess.run(
        stack.compose_command("exec", "-T", "laravel-api", "sh", "-c", command),
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


def apply(name: str) -> None:
    """Recreate the application with the variant's setting and prove that it is in effect."""
    variant = VARIANTS[name]
    stack.OVERRIDES[:] = [EXPERIMENTS_DIR / variant.override] if variant.override else []
    stack.checked("up", "-d", "--wait", "--force-recreate", "laravel-api", "web")
    # The configuration cache lives in the source volume and outlives the container.
    in_api("cd /var/www && php artisan config:clear")
    if variant.prepare:
        in_api(variant.prepare)
    stack.wait_until_ready()
    output = in_api(variant.verify)
    if variant.expect not in "".join(output.split()):
        sys.exit(f"{name}: the change is not in effect, expected {variant.expect!r}")
    print(f"{name}: in effect", flush=True)


def numbers(steps: list[dict[str, Any]]) -> dict[str, float]:
    by_label = {step["label"]: step for step in steps}
    normal, overload = by_label["normal"], by_label["overload"]
    return {
        "normalReadP95": normal["readP95"],
        "normalWriteP95": normal["writeP95"],
        "normalApiCpu": normal["monitoring"]["apiCpu"],
        "normalDbCpu": normal["monitoring"]["dbCpu"],
        "overloadRps": overload["requestsPerSecond"],
        "overloadReadP95": overload["readP95"],
        "failedRate": max(normal["failedRate"], overload["failedRate"]),
        "failedWriteRate": max(normal["writeFailedRate"], overload["writeFailedRate"]),
    }


def measure_once() -> dict[str, float]:
    report = stack.ROOT / "reports" / "profile-capacity.json"
    report.unlink(missing_ok=True)
    (stack.ROOT / "reports" / "profile.log").unlink(missing_ok=True)
    stack.measure(
        "profile.js",
        "--quiet",
        "--log-output=file=/reports/profile.log",
        "-e", "PROFILE=capacity",
    )  # fmt: skip
    result = json.loads(report.read_text(encoding="utf-8"))
    for step in result["steps"]:
        step["monitoring"] = load.monitoring(result["startedAt"], step)
    return numbers(result["steps"])


def compare(control: list[float], variant: list[float]) -> str:
    """A difference counts only if the two sets of runs do not overlap."""
    if min(variant) <= max(control) and min(control) <= max(variant):
        return "no difference"
    before = statistics.median(control)
    return f"{(statistics.median(variant) - before) / before:+.0%}"


def cell(values: list[float], digits: int) -> str:
    middle, low, high = statistics.median(values), min(values), max(values)
    return f"{middle:.{digits}f} ({low:.{digits}f}-{high:.{digits}f})"


def markdown(facts: dict[str, Any], runs: dict[str, list[dict[str, float]]]) -> str:
    repetitions = len(runs[CONTROL])
    lines = [
        "# Experiment results",
        "",
        "Generated by `python scripts/experiments.py`; do not edit by hand.",
        "",
        f"Measured {facts['measuredAt']} on {facts['host']}, Docker "
        f"{facts['docker']['version']}, {repetitions} runs per variant. Normal is 1200 journeys "
        "per minute, overload 4800. Cells are the median (lowest-highest). A change counts only "
        "if its runs do not overlap the control's.",
        "",
        "| Variant | Change | Hypothesis, written before measuring |",
        "|---|---|---|",
        *[f"| {n} | {v.change} | {v.hypothesis} |" for n, v in VARIANTS.items() if n in runs],
        "",
        "| Measure | " + " | ".join(runs) + " |",
        "|" + "---|" * (len(runs) + 1),
    ]
    for key, (heading, digits) in METRICS.items():
        cells = [cell([run[key] for run in rows], digits) for rows in runs.values()]
        lines.append(f"| {heading} | " + " | ".join(cells) + " |")
    for key, heading in (("failedRate", "Failed %"), ("failedWriteRate", "Failed writes %")):
        cells = [f"{max(run[key] for run in rows):.2%}" for rows in runs.values()]
        lines.append(f"| {heading}, worst run | " + " | ".join(cells) + " |")
    others = [name for name in runs if name != CONTROL]
    lines += [
        "",
        "## Compared with control",
        "",
        "| Measure | " + " | ".join(others) + " |",
        "|" + "---|" * (len(others) + 1),
    ]
    for key, (heading, _) in METRICS.items():
        control = [run[key] for run in runs[CONTROL]]
        cells = [compare(control, [run[key] for run in runs[name]]) for name in others]
        lines.append(f"| {heading} | " + " | ".join(cells) + " |")
    return "\n".join([*lines, ""])


def main(repetitions: int = DEFAULT_REPETITIONS) -> None:
    if repetitions < MIN_REPETITIONS:
        sys.exit(f"At least {MIN_REPETITIONS} repetitions, or one run decides the result.")
    others = baseline.foreign_containers()
    if others:
        sys.exit(f"Stop these containers first, they would disturb the run: {', '.join(others)}")
    facts = baseline.conditions()
    for key in ("script", "journeysPerMinute", "duration"):
        del facts[key]

    folder = stack.ROOT / "results"
    folder.mkdir(exist_ok=True)
    names = list(VARIANTS)
    runs: dict[str, list[dict[str, float]]] = {name: [] for name in names}
    try:
        for turn in range(repetitions):
            shift = turn * 2 % len(names)
            for name in names[shift:] + names[:shift]:
                print(f"round {turn + 1}/{repetitions}: {name}", flush=True)
                apply(name)
                runs[name].append(measure_once())
                others = baseline.foreign_containers()
                if others:
                    sys.exit(f"Containers appeared during the run: {', '.join(others)}")
                (folder / "experiments.json").write_text(
                    json.dumps({"conditions": facts, "runs": runs}, indent=2) + "\n",
                    encoding="utf-8",
                    newline="\n",
                )
    finally:
        apply(CONTROL)
    text = markdown(facts, runs)
    (folder / "experiments.md").write_text(text, encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    if sys.argv[1:2] == ["check"] and len(sys.argv) == 3 and sys.argv[2] in VARIANTS:
        apply(sys.argv[2])
    elif len(sys.argv) <= 2 and all(a.isdigit() for a in sys.argv[1:]):
        main(*map(int, sys.argv[1:]))
    else:
        sys.exit(__doc__)
