## What and why

<!-- One or two sentences. Link the issue if there is one. -->

## How I checked it

- [ ] `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest` pass locally
- [ ] Changes to k6 scripts or compose files: `python scripts/stack.py smoke` passes on a fresh stack
- [ ] A change to a measured setting comes with its before and after numbers
- [ ] No secrets, personal data or copied upstream code

## Notes for the reviewer

<!-- Risks, things left out on purpose, follow-ups. -->
