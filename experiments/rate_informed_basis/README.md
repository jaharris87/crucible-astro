# D-051 rate-informed native-Y basis

The [acceptance receipt](https://github.com/jaharris87/crucible-astro/issues/68#issuecomment-7521396455)
binds the [unchanged protocol](PROTOCOL.md). [Issue #68](https://github.com/jaharris87/crucible-astro/issues/68)
and [PR #69](https://github.com/jaharris87/crucible-astro/pull/69) track attempt
accounting, review, evidence and the maintainer's decision.

The [report](../../docs/reports/2026-12-08-phase3c-rate-informed-basis.md) explains
the reproduced negative result. The [aggregates](results.json) and
[execution record](execution.json) preserve the measurements, fingerprints and
both spent starts. The private commands below document the executed procedure.

## Public controls

Use the locked noneditable environment in [Contributing](../../CONTRIBUTING.md#installed-package-verification).

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 BLIS_NUM_THREADS=1
uv run --no-sync python -B experiments/rate_informed_basis/synthetic_probe.py
uv run --no-sync python -B -m pytest tests/test_rate_informed_*.py
```

The planning probe checks synthetic math. The runner controls use a generated
160-species checked benchmark, synthetic frozen PCA and a synthetic D-049
baseline. They run the primary and verification in separate processes and
reject fitting during verification. Other controls cover provenance, baseline
drift before fit, train-only fit inputs, projection constraints and derivatives.

## Bounded private execution

Use a clean checkout of the independently reviewed pushed head and confirm the
live base and required CI before opening private inputs. Use the same locked
noneditable environment and thread settings as above. Set the variables below
to the reviewed source identities, the checked D-025 access file, the original
3A basis directory and a new ignored or external local campaign directory.
Retain the campaign directory for both roles.

```sh
uv run --no-sync python -B -m crucible.rate_informed_campaign primary \
  --source "$reviewed_head" --base "$reviewed_base" \
  --campaign "$local_campaign" --access "$local_access" --pca "$local_pca"
```

Once the primary has completed, record the SHA-256 of its `primary/result.json`
in the attempt evidence and pass that value to the same-host fresh process.

```sh
uv run --no-sync python -B -m crucible.rate_informed_campaign verify \
  --source "$reviewed_head" --base "$reviewed_base" \
  --campaign "$local_campaign" --access "$local_access" --pca "$local_pca" \
  --primary-receipt-sha256 "$primary_receipt_sha256"
```

The primary reserves its campaign directory before inspecting inputs. The verify
role authenticates the primary receipt and retained files, recalculates the
training scales, and loads the numeric-only basis. It compares deterministic
reports and all retained array fingerprints. Each role reserves its own
directory and records start, completion or failure and fit accounting. A failed
or interrupted role is spent. A scientific screen miss leaves verification in
scope after a completed primary.

Retain source, host and elapsed-time receipts, raw states and rates, basis,
per-row outputs and private diagnostics locally. Publish only the allowlisted
aggregates, digests and de-identified summaries from the approved protocol.
