import pytest
import stack


def test_run_sends_metrics_to_prometheus_and_passes_options_through() -> None:
    arguments = stack.k6_arguments("smoke.js", ["--vus", "2"])

    assert arguments[-1] == "/k6/smoke.js"
    assert "experimental-prometheus-rw" in arguments
    assert arguments[-3:-1] == ["--vus", "2"]


@pytest.mark.parametrize("script", ["missing.js", "../scripts/stack.py", "/etc/passwd"])
def test_run_accepts_only_scripts_in_the_k6_folder(script: str) -> None:
    with pytest.raises(ValueError, match="No such script"):
        stack.k6_arguments(script, [])
