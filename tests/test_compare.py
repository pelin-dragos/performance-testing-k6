import json
from pathlib import Path
from typing import Any

import pytest

import compare

LIMITS = {"cpus": 2.0}


def entry(p95: float, limit: float | None = 20.0) -> dict[str, Any]:
    return {"p95": {"typical": p95, "min": p95, "max": p95}, "p95Limit": limit}


def report(endpoints: dict[str, Any], **conditions: Any) -> dict[str, Any]:
    base = {
        "journeysPerMinute": 600,
        "duration": "3m",
        "cache": "warm",
        "script": "mixed.js",
        "applicationCommit": "abc",
        "k6Image": "k6",
        "containerLimits": LIMITS,
    }
    run = {"requests": 1000, "failedRate": 0.0}
    return {"conditions": {**base, **conditions}, "endpoints": endpoints, "runs": [run] * 3}


def test_a_run_inside_the_limit_passes() -> None:
    base = report({"GET /x": entry(10, 20)})
    findings = compare.compare(base, report({"GET /x": entry(20)}))
    assert [f.verdict for f in findings] == ["ok"]


def test_a_run_above_the_limit_is_slower() -> None:
    base = report({"GET /x": entry(10, 20)})
    (finding,) = compare.compare(base, report({"GET /x": entry(20.1)}))
    assert finding.verdict == "slower"
    assert finding.regression


def test_an_endpoint_that_was_not_reached_is_a_regression() -> None:
    (finding,) = compare.compare(report({"GET /x": entry(10)}), report({}))
    assert finding.verdict == "missing"
    assert finding.regression


def test_an_endpoint_without_limit_is_reported_but_never_fails() -> None:
    base = report({"GET /x": entry(10, None)})
    (finding,) = compare.compare(base, report({"GET /x": entry(9999)}))
    assert finding.verdict == "unlimited"
    assert not finding.regression


def test_different_conditions_are_named() -> None:
    a = report({}, journeysPerMinute=600)
    b = report({}, journeysPerMinute=1200)
    assert compare.mismatches(a, b) == ["journeysPerMinute"]


def test_different_container_limits_are_not_comparable() -> None:
    b = report({})
    b["conditions"]["containerLimits"] = {"cpus": 4.0}
    assert compare.mismatches(report({}), b) == ["containerLimits"]


def write(path: Path, data: dict[str, Any]) -> str:
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


@pytest.mark.parametrize(
    ("flag", "code"),
    [([], 0), (["--fail"], 1)],
)
def test_a_regression_only_fails_when_asked(tmp_path: Path, flag: list[str], code: int) -> None:
    base = write(tmp_path / "b.json", report({"GET /x": entry(10, 20)}))
    now = write(tmp_path / "m.json", report({"GET /x": entry(50)}))
    assert compare.main([base, now, *flag]) == code


def test_incomparable_runs_always_fail(tmp_path: Path) -> None:
    base = write(tmp_path / "b.json", report({}, duration="3m"))
    now = write(tmp_path / "m.json", report({}, duration="5m"))
    assert compare.main([base, now]) == 2


def test_failed_requests_warn_and_fail_on_request(tmp_path: Path) -> None:
    measured = report({"GET /x": entry(10)})
    measured["runs"][0]["failedRate"] = 0.01
    base = write(tmp_path / "b.json", report({"GET /x": entry(10)}))
    now = write(tmp_path / "m.json", measured)
    assert compare.main([base, now]) == 0
    assert compare.main([base, now, "--fail"]) == 1


def test_the_summary_is_appended(tmp_path: Path) -> None:
    base = write(tmp_path / "b.json", report({"GET /x": entry(10)}))
    now = write(tmp_path / "m.json", report({"GET /x": entry(10)}))
    summary = tmp_path / "s.md"
    summary.write_text("earlier\n", encoding="utf-8")
    compare.main([base, now, "--summary", str(summary)])
    text = summary.read_text(encoding="utf-8")
    assert text.startswith("earlier\n")
    assert "| `GET /x` | 10 | 20 | 10 | ok |" in text


def test_the_page_escapes_what_it_shows(tmp_path: Path) -> None:
    base = write(tmp_path / "b.json", report({"GET /<b>": entry(10)}, measuredAt="<now>"))
    now = write(tmp_path / "m.json", report({"GET /<b>": entry(10)}, measuredAt="<now>"))
    out = tmp_path / "index.html"
    assert compare.main([base, now, "--html", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "GET /&lt;b&gt;" in text
    assert "&lt;now&gt;" in text
    assert "<b>" not in text
