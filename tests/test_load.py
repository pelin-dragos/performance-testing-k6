from typing import Any

import pytest

import load


def step(**changes: Any) -> dict[str, Any]:
    base = {
        "readP95": 20.0,
        "failedRate": 0.0,
        "writeFailedRate": 0.0,
        "monitoring": {"dropped": 0},
    }
    return {**base, **changes}


def test_a_healthy_step_misses_nothing() -> None:
    assert load.misses(step()) == []


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"readP95": load.READ_P95_TARGET_MS + 1}, "slow reads"),
        ({"failedRate": load.FAILED_RATE_TARGET}, "failed requests"),
        ({"monitoring": {"dropped": 3}}, "dropped journeys"),
        ({"writeFailedRate": load.FAILED_RATE_TARGET}, "failed writes"),
    ],
)
def test_each_missed_target_is_named(changes: dict[str, Any], expected: str) -> None:
    assert load.misses(step(**changes)) == [expected]


def test_monitoring_is_reduced_over_the_steady_part_of_a_step() -> None:
    assert load.window_query("up", "max", 105) == "max_over_time((up)[105s:2s])"


def test_a_missing_value_is_not_shown_as_zero() -> None:
    assert load.number(None) == "-"


def test_the_profile_name_is_checked() -> None:
    with pytest.raises(SystemExit):
        load.main("unknown")


def test_dropped_journeys_ignore_the_counter_of_an_earlier_run() -> None:
    earlier_then_current = [[(90.0, 7000.0), (150.0, 10.0), (190.0, 25.0)]]

    assert load.dropped_between(earlier_then_current, 100, 100, 140) == 0
    assert load.dropped_between(earlier_then_current, 100, 140, 200) == 25
    assert load.dropped_between(earlier_then_current, 100, 160, 200) == 15


def test_dropped_journeys_add_up_over_all_series() -> None:
    assert load.dropped_between([[(110.0, 3.0)], [(120.0, 4.0)]], 100, 100, 130) == 7
