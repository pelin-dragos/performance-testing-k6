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


def test_data_adds_only_users_by_default() -> None:
    sql = stack.data_sql(0)

    assert "INSERT INTO users" in sql
    assert "INSERT INTO products" not in sql


def test_data_adds_the_requested_number_of_products() -> None:
    assert "WHERE i < 5000" in stack.data_sql(5000)


@pytest.mark.parametrize("count", [-1, stack.MAX_EXTRA_PRODUCTS + 1])
def test_data_rejects_counts_out_of_range(count: int) -> None:
    with pytest.raises(ValueError, match="between"):
        stack.data_sql(count)


def test_script_and_k6_agree_on_the_number_of_test_users() -> None:
    auth = (stack.K6_DIR / "lib" / "auth.js").read_text(encoding="utf-8")

    assert f"const PERF_USERS = {stack.PERF_USERS};" in auth
