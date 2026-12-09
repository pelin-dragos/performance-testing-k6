from typing import Any

import pytest

import experiments
import stack


def test_overlapping_runs_are_not_a_difference() -> None:
    assert experiments.compare([10, 11, 12], [11.5, 13, 14]) == "no difference"


def test_separate_runs_show_the_change_of_the_median() -> None:
    assert experiments.compare([100, 110, 120], [150, 165, 170]) == "+50%"
    assert experiments.compare([100, 100, 100], [80, 75, 70]) == "-25%"


def test_every_override_file_exists_and_every_variant_states_its_hypothesis() -> None:
    for name, variant in experiments.VARIANTS.items():
        if variant.override:
            assert (experiments.EXPERIMENTS_DIR / variant.override).is_file(), name
        assert variant.hypothesis
        assert variant.expect == "".join(variant.expect.split()), "output is compared unspaced"


def test_overrides_reach_every_compose_call(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(stack, "OVERRIDES", [experiments.EXPERIMENTS_DIR / "debug-off.yml"])

    command = stack.compose_command("up")

    assert command.count("-f") == 2
    assert command[-1] == "up"


def test_numbers_come_from_the_normal_and_overload_steps() -> None:
    def step(label: str, rps: float, failed: float) -> dict[str, Any]:
        return {
            "label": label,
            "readP95": 1.0,
            "writeP95": 2.0,
            "requestsPerSecond": rps,
            "failedRate": failed,
            "writeFailedRate": failed,
            "monitoring": {"apiCpu": 0.5, "dbCpu": 0.1},
        }

    found = experiments.numbers(
        [step("warmup", 1, 1.0), step("normal", 130, 0.0), step("overload", 400, 0.02)]
    )

    assert found["overloadRps"] == 400
    assert found["failedRate"] == 0.02


def test_fewer_than_three_repetitions_are_refused() -> None:
    with pytest.raises(SystemExit):
        experiments.main(1)
