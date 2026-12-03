# Phase 3A native-Y PCA diagnostic

D-044 [accepts](https://github.com/jaharris87/crucible-astro/issues/54#issuecomment-7289825196)
both the exact [protocol v2](PROTOCOL.md) and its 3A-only snapshot-use/dependency
exception. The protocol's original proposal heading is frozen evidence; its
SHA256 remains `49a7f78fa7416a4ab94f8f4a71e58cfc029a1034fd86ddbb17dd753bc111b3a1`.
[Protocol review/repairs](https://github.com/jaharris87/crucible-astro/issues/54#issuecomment-7289787816)
are separate from implementation review and human interpretation/merge decisions.

Only train/validation `state_training` snapshots pass through the checked
[loader](../../docs/science/data/LOADING.md). All 160 physical molar Y coordinates
are preserved. No T9/rho composition inputs, normalization, clipping, log map,
learned decoder, RHS, producer or integration calls. One centered pooled basis
is truncated at 0/2/4/8/16/32/64/160; zero and full rank are controls. Validation
is descriptive and never selects fitted parameters or the variance heuristic.

## Reproduce the declared campaign

Use Python 3.12.9, uv 0.10.11 and the committed lock as in
[Contributing](../../CONTRIBUTING.md). Private inputs/outputs are not CI dependencies
or a data/model release. Resolve the original accepted overlay and exact-byte
scoring-configuration override with a local access JSON; never regenerate a
missing bound artifact. Public synthetic checks run with `pytest` without it.

Before Python imports, export all five thread settings:

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 BLIS_NUM_THREADS=1
export UV_CACHE_DIR="$PWD/.local/cache/uv" UV_PYTHON_DOWNLOADS=never
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
uv sync --locked --no-editable
```

Use the **executed source SHA recorded with the results**, a clean tracked tree
and new ignored output directories. Commands below are a recipe; paths are local
parameters. `--source` is checked against the checkout and recorded with installed
module/lock digests. `--protocol` must match the accepted digest. Example primary:

```sh
source_sha=$(git rev-parse HEAD)
uv run --no-sync python -B -m crucible.pca_reconstruction primary \
  --access /absolute/local/benchmark-access.json \
  --protocol experiments/pca_reconstruction/PROTOCOL.md \
  --source "$source_sha" --output .local/pca-primary
```

Run `reload` once in a fresh process with identical arguments, a new output
`.local/pca-reload` and `--reference /absolute/local/pca-primary`. This verifies
all reference artifact digests before loading the numeric basis, evaluates every
rank without SVD and compares saved reconstructions/reports. Saved-array byte
identity is separate from NPZ/manifest file identity.

In a **fresh checkout of that same source**, make a fresh locked noneditable
installation, use the same thread settings and inputs, then run `reproduction`
with a new output and the primary reference. It performs the second planned fit,
evaluates all ranks and compares mean/spectrum, retained projectors,
reconstructions and complete numerical reports under the declared tolerances.
No exact sign-sensitive basis-byte criterion replaces projector equivalence.
A near-degenerate cut does not excuse a different truncated projector.
The runner requires `--reference` for `reproduction`, `reload` and `leakage`.
Use a reference produced by the same report schema, including the source
recorded with the original campaign when checking those historical reports.

Finally run `leakage` once with the primary reference and a new output. This
changes validation Y in memory, fits fixed training once more and checks fitted
parameters/projectors. It performs **no reconstruction evaluation** of the mutated
validation. Never write mutated values back to accepted inputs.

There are three planned fit roles in total. Record every invocation/failure;
there is only one implementation/environment replacement allowance across the
campaign (at most four fit invocations including failures). An evaluation retry
consumes that same allowance and should load a valid basis without refitting.
Stop after a second failure, any scientific-contract change, unexplained
reproduction difference or mandatory numerical failure without a demonstrated
implementation/environment cause. Poor reconstruction and finite negative
outputs authorize no retry or changed rank list.

## Artifacts and interpretation

Each attempt has a start receipt, input contract and success/failure record.
`basis.npz` is numeric-only mean/full components/spectrum/constants/training count;
`basis.json` binds the full species/data/membership contract and hashes.
Each split/rank saves latents, physical reconstructions, per-state RMS/max and a
complete JSON report. The manifest pins file sizes/digests. Environment and costs
retain the actual software/hardware/BLAS/thread settings, input loading, fit/SVD,
encode/decode, persistence, reporting and peak RSS. Timing repeats are cost
measurements, not more fitted candidates or a matched-accuracy speedup.

The historical `persistence` fields in [results.json](results.json) measure the
NPZ stage. The repaired runner includes NPZ preparation, saving and JSON report
serialization and saving. The [supplement](supplement.json) reports per-state
A-weighted RMS percentiles for every split/rank and measures the A-weighted
calculation and saving the full supplemented JSON report separately.

To regenerate that report from retained outputs, check out the `source` recorded
in the supplement, install that revision with the locked environment, and use
the thread settings above. The reporting script loads checked snapshots and
verifies the retained primary, reload and reproduction manifests.

```sh
uv run --no-sync python -B experiments/pca_reconstruction/supplement.py \
  --access /absolute/local/benchmark-access.json \
  --primary /absolute/local/pca-primary \
  --reload /absolute/local/pca-reload \
  --reproduction /absolute/local/pca-reproduction \
  --output .local/pca-supplement
```

Use the successful primary receipt (the saved-basis retry in this campaign).
Keep the output directory private. Its `supplement.json` contains only
aggregates and digests. The rank/role distributions and supplemented report
hashes are reproducible from identical inputs. Wall-time samples vary with the
host and load.

Reports use native-Y error first, separate pooled/equal-history/history-first
equal-group summaries, per-species errors, all histories/groups, tails/worst
histories, reference-abundance bins and fixed category/T9/rho/envelope strata.
The sole relative floor is a reporting denominator `max(Y,1e-12)`; it changes no
state. Supplementary A-weighted errors are labeled separately. B/Q compare with
each input state and Ye=Q/B reports invalid decoded denominators/out-of-range
values. Exact and below-minus-1e-12 negativity counts remain visible. No constraint
is imposed on decoded outputs.

Keep detailed IDs, histories, arrays, reference metadata and machine paths local.
Publish only sanitized aggregate evidence and artifact identities. Reconstruction,
kinetics-source learning, numerical integration and physical trajectory evaluation
remain separate. The frozen full-state 2B MLP and its negative result are unchanged.
2D stays paused/incomplete and #44 / draft PR #51 / milestone #3 remain open.
The next AE proposal needs its own invocation/accepted scope; do not fit it here.
