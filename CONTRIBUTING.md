# Contributing

1. Create a branch; `main` only changes through pull requests that pass the required checks.
2. `uv sync`, then `uv run pre-commit install`.
3. Before opening a pull request: `uv run ruff check . && uv run mypy && uv run pytest`, and
   `python scripts/stack.py smoke` if you touched `k6/`, `docker/` or `scripts/stack.py`.

## Adding a scenario

Put the journey under `k6/lib/`, add its weight to the mix in `k6/mixed.js`, and run
`python scripts/stack.py measure mixed.js`. Say in the pull request what the journey stands for and
what it leaves out. A scenario that only repeats the same cached read measures the cache; vary the
inputs.

## Changing a limit or a threshold

A limit comes from measured runs, not from a guess. Re-run `python scripts/baseline.py`, commit the
regenerated `baseline/` and say what changed in the conditions. Do not loosen a limit to make a
run pass without saying why.

## Changing the stack

Container limits, image versions and application settings are part of every result. A change to
`docker/compose.yml` needs a new baseline, and the database image is upgraded by hand
(Dependabot ignores it).

Only run the scripts against the local stack they start. Commit messages follow Conventional Commits.
