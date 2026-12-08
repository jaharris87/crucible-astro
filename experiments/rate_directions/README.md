# D-049 zero-fit rate directions

The [approval receipt](https://github.com/jaharris87/crucible-astro/issues/64#issuecomment-7504951979)
accepts the exact [protocol](PROTOCOL.md). [Issue #64](https://github.com/jaharris87/crucible-astro/issues/64)
and [PR #65](https://github.com/jaharris87/crucible-astro/pull/65) track the
implementation, attempt inventory and human decision. Both private roles completed
and are spent. The [report](../../docs/reports/2026-12-07-phase3c-rate-directions.md)
explains the [reproduced aggregates](results.json) and decision. The private commands
record the procedure for audit.

## Public controls

Use a locked noneditable installation as specified in [Contributing](../../CONTRIBUTING.md).

```sh
uv run --no-sync python -B experiments/rate_directions/synthetic_probe.py
uv run --no-sync python -B -m pytest tests/test_rate_directions.py
```

The first command is the planning oracle. The second applies independent analytic,
autodiff and finite-difference checks to the actual runner. It also checks raw
negative outputs, failure paths, stable native-rate reductions, train-only distance
scales, and conditioned disagreement on constructed rows.

## Private execution and evidence

Start only after fresh independent review and passing checks on the exact pushed
head and base. Use the pinned locked noneditable build and a new ignored or local
campaign directory. The access file is the existing checked D-025 resolver.
PCA and AE directories contain the original 3A basis and 3B representation archive
and companion JSON, respectively. The paths below are placeholders.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 BLIS_NUM_THREADS=1
uv run --no-sync python -B -m crucible.rate_direction_campaign primary \
  --source "$reviewed_head" --base "$reviewed_base" \
  --campaign "$local_campaign" --access "$local_access" \
  --pca "$local_pca" --ae "$local_ae"
```

After a successful primary, the `recompute` role uses the same command arguments
in a new process on the same host. A failure spends its role and stops the campaign.
The two processes evaluate each whole split in a fixed CPU binary64 order.

Each role retains its start marker, source and environment, checked input
fingerprints, original and decoded snapshots, rate arrays, detailed group tables,
neighbor matches and completion or failure receipt. The recomputation checks all
array fingerprints and deterministic report fields. Only the allowlisted
`aggregates.json` and receipt summaries are candidates for publication. Keep all
raw arrays, private paths and identifiers, weights, and failure tracebacks local.
