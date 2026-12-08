# Composition reconstruction comparison

[D-046](../../docs/DECISIONS.md#decision-d-046-controlled-composition-reconstruction-campaign)
accepts the exact [protocol](PROTOCOL.md), its named train/validation use and
the bounded campaign after exact executable pre-fit review and required checks.
[Issue #60](https://github.com/jaharris87/crucible-astro/issues/60) governs the
work. The [draft PR](https://github.com/jaharris87/crucible-astro/pull/61) holds
the candidate and review receipts. The existing 3A and 3B artifacts remain the
descriptive references.

**Execution record.** The campaign [stopped under D-046](https://github.com/jaharris87/crucible-astro/pull/61#issuecomment-7416211554)
after the interrupted B2 fit and its sole replacement's pre-fit refusal.
See the [partial report](../../docs/reports/2026-12-04-composition-reconstruction.md)
and [artifact card](../../docs/model-cards/composition_reconstruction_comparison_v0_1.md).
The [compressed aggregate](results.json.gz) is readable with `gzip -dc results.json.gz`.
The published attempt schedule is a record of the spent authority. A new
execution decision is required to run any remaining fit.

## Public verification

Use Python 3.12.9 and uv 0.10.11 with the repository lock. See
[Contributing](../../CONTRIBUTING.md#quick-start).

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 BLIS_NUM_THREADS=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
uv sync --locked --no-editable --reinstall-package crucible-astro
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync pytest -p no:cacheprovider --basetemp=.local/test-scratch/composition
```

The focused tests are `test_composition_model.py`, `test_composition_metrics.py`
and `test_composition_campaign.py`. They use public constructed inputs and
exercise the losses and gradients, numerical guards, paired permutations,
checkpoint rule, train statistics, artifact loading, schedule, reproduction
tolerances and privacy controls. No benchmark access is needed.

## Executed campaign procedure

Use the exact reviewed source and a clean tracked checkout with a locked
noneditable installation. Use the thread environment above. Resolve the same
local access configuration through the [checked loading guide](../../docs/science/data/LOADING.md#local-configuration).
The runner requests only `state_training` train and validation, verifies every
published binding, and ignores returned RHS. Keep the access file and attempt
directory private. Use a new absolute path ending in
`.local/composition-reconstruction/<campaign>`. The fresh path protects
retained 3A and 3B evidence. Initialize once, and supply the reviewed full SHA.

```sh
uv run --no-sync python -B -m crucible.composition_campaign init \
  --campaign "$campaign" --source "$source_sha" --access "$local_access"
uv run --no-sync python -B -m crucible.composition_campaign next \
  --campaign "$campaign" --source "$source_sha" --access "$local_access"
```

Each `next` reserves one attempt and runs it in a fresh process. The checked
schedule alternates a primary fit and its no-fit reload, in A/B/C/D order for
seed 1, then seed 2. The first primary derives the shared training statistics,
and later primary arms restore them from its verified artifact. At the refit
slot, use a separate fresh checkout and fresh locked noneditable installation
on the same host at D/seed 1's executable source. Run the `refit` action in
place of `next`. It recomputes training statistics and fits that arm and seed.
Keep all attempt directories and inspect the local failure receipt if a role
fails. The one documented fault replacement requires the conditions in the
protocol. It consumes the same allowance for a reload failure as for a failed
fit. The runner accepts its private receipt via `--replacement` with the failed
attempt number, reviewed source, cause, public checks, review receipt and
equivalence evidence. Poor or inconclusive fidelity supplies no retry.

Use the retained attempt directories to verify and export the public aggregate
without fitting or reopening benchmark inputs.

```sh
uv run --no-sync python -B -m crucible.composition_summary \
  --campaign "$campaign" --output "$new_aggregate"
```

Compare the new JSON with the decompressed committed aggregate. The gzip
envelope omits the source filename and timestamp. The artifact card records
both checksums. The aggregate contains sanitized reports, protocol and run identities,
reproduction and development-screen checks, and measured costs. Model
parameters, preprocessing arrays, per-history/group records and per-snapshot
reconstructions stay local. The validated scope is finite within-parent
development snapshots. Final test stays sealed and 2D stays paused.
