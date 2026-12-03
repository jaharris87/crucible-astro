# Phase 3B composition autoencoder

[D-045](https://github.com/jaharris87/crucible-astro/issues/56#issuecomment-7385509405) accepts the exact [protocol](PROTOCOL.md), purpose-specific train/validation state use and representation-only exception. The [protocol review](https://github.com/jaharris87/crucible-astro/issues/56#issuecomment-7385493139) is separate from the eventual implementation review and human interpretation/merge decision. No reconstruction, reduced dynamics or physical-use claim follows from acceptance alone.

The fixed map takes all 160 ordered native molar Y components, uses training-only offset-log statistics, and learns a 16-coordinate composition representation. T9/rho remain external diagnostic strata. The inverse is unbounded in standardized log coordinates and may return negative Y; a separately reported zero projection is diagnostic only. The accepted protocol fixes the network, seed, optimizer, validation checkpoint and stopping, tolerances and one-replacement failure bound. It defines the only permitted train/validation campaign. The final test remains sealed; do not run this guide for kinetics, rollout or producer work.

## Public checks

Use the locked Python 3.12 environment in [Contributing](../../CONTRIBUTING.md); no private access file is needed for `pytest tests/test_ae_reconstruction.py tests/test_ae_campaign.py`. These tests exercise synthetic transforms, stopping, persistence, raw/projected reporting, source guards and a small deterministic campaign. They are not scientific evidence.

## Authorized private campaign

Use an exact clean committed source and `uv sync --locked --no-editable --reinstall-package crucible-astro`, record that full SHA, and run the public suite first. Reinstalling ensures an existing noneditable environment does not silently retain an older project wheel; the runner checks installed module bytes against source. The actual accepted local access configuration is an input parameter; never commit it, the private output directory, IDs, arrays, histories or machine-specific paths. The checked loader validates its immutable overlay and memberships; the runner additionally checks accepted source/split/species hashes and counts. A mismatch stops execution.

Set all five thread variables before importing Python:

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 BLIS_NUM_THREADS=1
export UV_CACHE_DIR="$PWD/.local/cache/uv" UV_PYTHON_DOWNLOADS=never
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
```

Use a new ignored campaign directory and actual local input path in place of the placeholders. The first command creates the campaign and exactly one primary attempt; rerunning it against that directory is refused. Do not invoke it again under another directory to evade the accepted allowance. The runner checks the protocol digest, source commit, tracked-tree cleanliness, installed source bytes and locked numerical versions before checked input loading and fitting.

```sh
source_sha=$(git rev-parse HEAD)
uv run --no-sync python -B -m crucible.ae_campaign primary \
  --campaign /absolute/local/new-campaign \
  --source "$source_sha" --protocol experiments/ae_reconstruction/PROTOCOL.md \
  --access /absolute/local/access.json
```

In a **fresh process**, run the same command with `reload` instead of `primary` against the same campaign. It verifies the primary manifest and artifact, loads the saved encoder/decoder/transforms, reruns both split reports without fitting, and checks saved array identity, reconstruction and report tolerances. In a **fresh checkout of the same source**, make a fresh locked noneditable installation, set the same thread variables and run `reproduction` against that campaign and the same access configuration. It performs the one clean refit and checks parameters, checkpoint/stopping, full epoch trace, reconstructed states and metric fields. Neither command reads final-test outcomes. Roles have exclusive directories and each leaves a start receipt; a failed invocation records a failure receipt, elapsed time, available stage costs and whether fitting started. Preserve incomplete attempt directories too.

If a role fails, stop and diagnose. The protocol allows at most one replacement across the whole campaign, solely for a documented implementation/environment cause after public checks pass; poor reconstruction and validation plateau do not qualify. The current role-directory guard does not automate recovery: preserve the original attempt and record its identity, cause, allowance consumption and exact replacement procedure in the issue before using that allowance. A second failure, changed scientific contract or unexplained reproduction gap requires a new decision. Never discard a failed run or silently replace an artifact.

## Interpretation and retained evidence

The ignored campaign stores numeric-only representation arrays and manifests, full epoch trace, physical reconstructions/latents, raw/projected diagnostic reports, attempted roles, cost/environment details and comparison receipts. Native-Y errors, reference-abundance bins, species and group/history/tail summaries, T9/rho/envelope strata, B/Q/Ye, negative abundances and A-weighted errors use the 3A definitions. The standardized-log objective is optimization evidence, not a physical accuracy score. Compare against frozen rank-16 PCA only for matching split/metric/population; architecture and preprocessing differ. Publish sanitized aggregates and hashes only. A reproducible poor result is possible; it does not authorize an automatic redesign, more fits, or a later phase.
