from typing import Any

import pytest

import baseline


def run(p95: float, count: int = 1000) -> dict[str, Any]:
    return {"endpoints": {"GET /x": {"count": count, "median": 5.0, "p95": p95, "p99": p95 * 2}}}


def test_limit_is_the_slowest_run_plus_the_range_between_runs() -> None:
    entry = baseline.aggregate([run(20), run(30), run(40)])["GET /x"]

    assert entry["p95"] == {"typical": 30, "min": 20, "max": 40}
    assert entry["p95Limit"] == 60


def test_limit_keeps_a_minimum_margin_when_runs_agree() -> None:
    entry = baseline.aggregate([run(10), run(10), run(10)])["GET /x"]

    assert entry["p95Limit"] == 10 + baseline.MIN_MARGIN_MS


def test_an_endpoint_with_few_samples_gets_no_limit() -> None:
    runs = [run(10), run(10), run(10, count=baseline.MIN_SAMPLES - 1)]

    assert baseline.aggregate(runs)["GET /x"]["p95Limit"] is None


def test_two_runs_are_not_a_baseline() -> None:
    with pytest.raises(ValueError, match="at least"):
        baseline.aggregate([run(10), run(11)])


def test_runs_that_reached_different_endpoints_are_rejected() -> None:
    other: dict[str, Any] = {"endpoints": {}}

    with pytest.raises(ValueError, match="same endpoints"):
        baseline.aggregate([run(10), run(10), other])
