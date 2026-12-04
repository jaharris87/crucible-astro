# Phase 3B composition autoencoder

[D-045](https://github.com/jaharris87/crucible-astro/issues/56#issuecomment-7385509405) accepts the exact [protocol](PROTOCOL.md), purpose-specific train/validation state use and representation-only exception. The [protocol review](https://github.com/jaharris87/crucible-astro/issues/56#issuecomment-7385493139) is separate from the eventual implementation review and human interpretation/merge decision. No reconstruction, reduced dynamics or physical-use claim follows from acceptance alone.

The fixed map takes all 160 ordered native molar Y components, uses training-only offset-log statistics, and learns a 16-coordinate composition representation. T9/rho remain external diagnostic strata. The inverse is unbounded in standardized log coordinates and may return negative Y; a separately reported zero projection is diagnostic only. The accepted protocol fixes the network, seed, optimizer, validation checkpoint and stopping, tolerances and one-replacement failure bound. [R1 and its finite-intermediate evidence](FINITE_BOUNDS.md) document the executed source's missing pre-activation check and subsequent repair. The protocol defines the only permitted train/validation campaign. The final test remains sealed; do not run this guide for kinetics, rollout or producer work.

## Public checks

Use the locked Python 3.12 environment in [Contributing](../../CONTRIBUTING.md); no private access file is needed for `pytest tests/test_ae_reconstruction.py tests/test_ae_campaign.py`. These tests exercise synthetic transforms, stopping, persistence, raw/projected reporting, source guards and a small deterministic campaign. They are not scientific evidence.

## Retained campaign and verification

The primary and clean-refit roles have completed; their two planned fit invocations are spent. The reload role also completed, without a fit. The commands below record the executed procedure and do not authorize a new fit or a repeated private reconstruction campaign. The one replacement allowance applies only to a demonstrated implementation/environment failure under the protocol; none occurred. Verify existing artifacts and aggregates using the later commands in this section.

The executed source was `874e6212d0a2e694d03a6a1f5b00b9b7d8f42475`; the aggregate verifier was added later and must be run from the current result candidate. Use a clean checkout and `uv sync --locked --no-editable --reinstall-package crucible-astro` for verification. Reinstalling ensures an existing noneditable environment does not silently retain an older project wheel; the runner checks installed module bytes against source. The actual accepted local access configuration is an input parameter; never commit it, the private output directory, IDs, arrays, histories or machine-specific paths. The checked loader validates its immutable overlay and memberships; the runner additionally checks accepted source/split/species hashes and counts. A mismatch stops execution.

Set all five thread variables before importing Python:

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 BLIS_NUM_THREADS=1
export UV_CACHE_DIR="$PWD/.local/cache/uv" UV_PYTHON_DOWNLOADS=never
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
```

The historical primary command used a new ignored campaign directory and a local access file in place of these placeholders. The runner checks the protocol digest, source commit, tracked-tree cleanliness, installed source bytes and locked numerical versions before checked input loading and fitting. **Do not rerun this command under the spent primary role.**

```sh
source_sha=874e6212d0a2e694d03a6a1f5b00b9b7d8f42475
uv run --no-sync python -B -m crucible.ae_campaign primary \
  --campaign /absolute/local/new-campaign \
  --source "$source_sha" --protocol experiments/ae_reconstruction/PROTOCOL.md \
  --access /absolute/local/access.json
```

The subsequent historical roles were `reload` in a **fresh process**, then `reproduction` in a **fresh checkout of the same source** with a fresh locked noneditable installation and the same thread variables. Reload verified the primary manifest and artifact, evaluated both splits without fitting and compared saved arrays and reports. Reproduction performed the second and final planned fit and compared parameters, checkpoint/stopping, full epoch trace, reconstructed states and metric fields. Neither role evaluated final test. Do not rerun these roles as a new campaign without separate authority.

The protocol allowed at most one replacement across the whole campaign, solely for a documented implementation/environment cause after public checks pass. None was needed. Poor reconstruction and validation plateau do not qualify as causes; they do not authorize another fit. Never discard a failed run or silently replace an artifact.

From the **current reviewed source**, regenerate the sanitized aggregate from retained local files without fitting, encoding or decoding private arrays. Substitute the local campaign directory and a new output file. This verifies each manifest and numeric representation, recomputes saved-array differences, compares the retained reports and exact PCA input contracts, and writes public-only aggregates:

```sh
uv run --no-sync python -B -m crucible.ae_summary \
  --campaign /absolute/local/retained-campaign \
  --source 874e6212d0a2e694d03a6a1f5b00b9b7d8f42475 \
  --pca-results experiments/pca_reconstruction/results.json \
  --pca-supplement experiments/pca_reconstruction/supplement.json \
  --output /absolute/local/new-summary.json
```

Compare the resulting file with [results.json](results.json). This operation does not access the original snapshots or expose private arrays. For direct local use, `crucible.ae_reconstruction.load_artifact(primary_directory, contract)` verifies the saved manifest and returns the pinned encoder/decoder and transform arrays; obtain the contract from the retained private `contract.json`. Loading is numeric-only and performs no private-array encode or decode.

## Interpretation and retained evidence

The ignored campaign stores numeric-only representation arrays and manifests, full epoch trace, physical reconstructions/latents, raw/projected diagnostic reports, attempted roles, cost/environment details and comparison receipts. Native-Y errors, reference-abundance bins, species and group/history/tail summaries, T9/rho/envelope strata, B/Q/Ye, negative abundances and A-weighted errors use the 3A definitions. The standardized-log objective is optimization evidence, not a physical accuracy score. Compare against frozen rank-16 PCA only for matching split/metric/population; architecture and preprocessing differ. Publish sanitized aggregates and hashes only. A reproducible poor result is possible; it does not authorize an automatic redesign, more fits, or a later phase.
