"""Compare a measurement with a recorded baseline of the same conditions.

Usage: python scripts/compare.py BASELINE.json MEASUREMENT.json [--fail] [--summary FILE]
       [--html FILE]

Both files are written by `python scripts/baseline.py`. The measurement's typical (middle) p95 of
each endpoint is checked against that endpoint's p95 limit from the baseline: the slowest baseline
run plus the spread the baseline runs showed by themselves.

By default a slower endpoint only prints a GitHub warning and the exit code stays 0: shared runners
are noisy, and a gate that fails for noise gets ignored. Pass --fail once the nightly history shows
the limits hold. Two measurements made under different conditions are not compared at all (exit 2),
because the difference would say nothing.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# What must be equal for two measurements to be comparable.
CONDITIONS = ("journeysPerMinute", "duration", "cache", "script", "applicationCommit", "k6Image")

Report = dict[str, Any]


@dataclass(frozen=True)
class Finding:
    endpoint: str
    verdict: str  # ok, slower, missing, unlimited
    baseline_p95: float | None
    limit: float | None
    measured_p95: float | None

    @property
    def regression(self) -> bool:
        return self.verdict in ("slower", "missing")


def mismatches(baseline: Report, measured: Report) -> list[str]:
    """Conditions that differ. Container limits count too: the machine is part of the result."""
    a, b = baseline["conditions"], measured["conditions"]
    names = [name for name in CONDITIONS if a.get(name) != b.get(name)]
    if a.get("containerLimits") != b.get("containerLimits"):
        names.append("containerLimits")
    return names


def compare(baseline: Report, measured: Report) -> list[Finding]:
    findings: list[Finding] = []
    for name, base in baseline["endpoints"].items():
        limit = base["p95Limit"]
        now = measured["endpoints"].get(name)
        typical = base["p95"]["typical"]
        if now is None:
            findings.append(Finding(name, "missing", typical, limit, None))
        elif limit is None:
            findings.append(Finding(name, "unlimited", typical, None, now["p95"]["typical"]))
        else:
            verdict = "slower" if now["p95"]["typical"] > limit else "ok"
            findings.append(Finding(name, verdict, typical, limit, now["p95"]["typical"]))
    return findings


def failed_requests(measured: Report) -> int:
    total: float = sum(run["failedRate"] * run["requests"] for run in measured["runs"])
    return round(total)


def markdown(findings: list[Finding], measured: Report) -> str:
    c = measured["conditions"]
    lines = [
        "### Load measurement against the recorded baseline",
        "",
        f"{len(measured['runs'])} runs of {c['duration']} at {c['journeysPerMinute']} journeys "
        f"per minute. Failed requests: {failed_requests(measured)}. Typical p95 in ms; the limit "
        "is the slowest baseline run plus the spread between baseline runs.",
        "",
        "| Endpoint | Baseline p95 | Limit | Measured p95 | Result |",
        "|---|---|---|---|---|",
    ]
    for f in findings:
        cells = [
            "-" if value is None else f"{value:g}"
            for value in (f.baseline_p95, f.limit, f.measured_p95)
        ]
        lines.append(f"| `{f.endpoint}` | {' | '.join(cells)} | {f.verdict} |")
    return "\n".join(lines) + "\n"


def page(findings: list[Finding], measured: Report) -> str:
    """A small stand-alone page for GitHub Pages; every value from the files is escaped."""
    c = measured["conditions"]
    rows = "\n".join(
        "<tr><td><code>{}</code></td>{}<td>{}</td></tr>".format(
            html.escape(f.endpoint),
            "".join(
                f"<td>{'-' if v is None else f'{v:g}'}</td>"
                for v in (f.baseline_p95, f.limit, f.measured_p95)
            ),
            html.escape(f.verdict),
        )
        for f in findings
    )
    when = html.escape(str(c["measuredAt"]))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Load measurement</title>
<style>body{{font:16px/1.5 system-ui;max-width:52rem;margin:2rem auto;padding:0 1rem}}
td,th{{padding:.2rem .6rem;text-align:right}}th:first-child,td:first-child{{text-align:left}}
</style>
</head><body>
<h1>Load measurement against the recorded baseline</h1>
<p>Measured {when}: {len(measured["runs"])} runs of {html.escape(str(c["duration"]))} at
{int(c["journeysPerMinute"])} journeys per minute on a GitHub runner. Failed requests:
{failed_requests(measured)}. Typical p95 in ms.</p>
<table><thead><tr><th>Endpoint</th><th>Baseline p95</th><th>Limit</th><th>Measured p95</th>
<th>Result</th></tr></thead><tbody>
{rows}
</tbody></table>
<p>A shared runner is not production and not the author's machine: only compare this page with
its own history.</p>
</body></html>
"""


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Compare a measurement with a baseline.")
    parser.add_argument("baseline", type=Path)
    parser.add_argument("measurement", type=Path)
    parser.add_argument("--fail", action="store_true", help="exit 1 on a regression")
    parser.add_argument("--summary", type=Path, help="append a Markdown table to this file")
    parser.add_argument("--html", type=Path, help="write a stand-alone page to this file")
    args = parser.parse_args(argv)

    baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
    measured = json.loads(args.measurement.read_text(encoding="utf-8"))

    different = mismatches(baseline, measured)
    if different:
        print(f"::error::Not comparable, these conditions differ: {', '.join(different)}")
        return 2

    findings = compare(baseline, measured)
    text = markdown(findings, measured)
    print(text)
    if args.summary:
        with args.summary.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(text)

    if args.html:
        args.html.write_text(page(findings, measured), encoding="utf-8", newline="\n")

    regressions = [f for f in findings if f.regression]
    for f in regressions:
        detail = (
            "was not measured"
            if f.measured_p95 is None
            else f"p95 {f.measured_p95:g} ms is above the limit of {f.limit:g} ms"
        )
        print(f"::warning title=Slower than the baseline::{f.endpoint} {detail}")
    failed = failed_requests(measured)
    if failed:
        print(f"::warning title=Failed requests::{failed} requests failed during the measurement")
    if (regressions or failed) and args.fail:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
