# performance-testing-k6

Performance tests (k6, Prometheus, Grafana) for the API of the [Toolshop practice application](https://github.com/testsmith-io/practice-software-testing), tag 2.0 (MIT).

**Work in progress:** stages 1 (setup) and 2 (scenarios and data). There are no performance results to rely on yet.

## Run

Needs Docker, Git and Python 3.12 or later.

```
python scripts/stack.py smoke
```

This fetches the pinned sources, starts the application with its monitoring and runs the smoke test. The dashboard is at <http://127.0.0.1:3000/d/toolshop-performance>.

```
python scripts/stack.py measure mixed.js  # reset, add test data, run the traffic mix
python scripts/stack.py run <script.js>   # any script from k6/, without resetting
python scripts/stack.py data 5000         # test users and 5000 more products
python scripts/stack.py reset             # same data, empty cache
python scripts/stack.py down              # stop and delete the volumes
```

Only run these scripts against the local stack they start.

## Checks

```
uv run ruff check . && uv run mypy && uv run pytest
```

## Notes

- [Stage 1 spikes](docs/stage-1-spikes.md)
- [Stage 2 scenarios, test data and first findings](docs/stage-2-scenarios.md)
