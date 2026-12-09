# CI baseline

`baseline.json` here is the baseline of the nightly run on a GitHub-hosted runner. It is a
different machine from the one behind `../baseline/`, so the two are never compared.

It does not exist until someone records it:

1. Run the workflow `CI` manually (Actions, Run workflow). The nightly job measures
   `NIGHTLY_RUNS` runs at `NIGHTLY_JOURNEYS` journeys per minute (see `.github/workflows/ci.yml`).
2. Download the artifact `nightly-measurement` and look at `nightly/baseline.md`: the runs should
   not differ much from each other, and nothing may have failed.
3. Copy `nightly/baseline.json` here and open a pull request.

Record it again, from several runs, whenever the load, the images or the application commit
change: `scripts/compare.py` refuses to compare measurements made under different conditions.
Until the repository variable `PERF_GATE_BLOCKING` is `true`, a slower endpoint is only a warning.
