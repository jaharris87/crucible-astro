# Abundance-weighted offset-log reconstruction

This extension of [issue #62](https://github.com/jaharris87/crucible-astro/issues/62)
and [PR #63](https://github.com/jaharris87/crucible-astro/pull/63) tests an explicit
abundance weight in log space. D-047's three-fit comparison is complete and stays
frozen. This proposal has its own reviewed protocol, snapshot-use and execution
decision. It adds one objective, with independent rank-16 and rank-32 fits.

## Inputs and objective

Use the same checked `state_training` train and validation snapshots as D-047 and
3A (17,659 and 3,220 rows, exact memberships and ordered 160 native-Y components).
Validate their frozen fingerprints before fitting. The checked loader verifies
the entire bundle, returns only the requested train/validation rows, and the
experiment ignores the returned RHS. Temperature and density are strata only.
Final test stays sealed. The requested representation-only exception leaves
2D paused and adds no producer calls, AE training, RHS work, dynamics or release.

Let `u_ni = log(Y_ni + 1e-10)` and `C_ni = u_ni - mu_i`, where `mu` is the
unchanged training mean from the saved D-047 offset-log basis. For a rank-k
reconstruction `L` of the centered log coordinates, minimize on training rows:

`loss(L) = sum_ni w(Y_ni) (C_ni - L_ni)^2 / sum_ni w(Y_ni)`

`w(Y) = 100` for `Y >= 1e-6`, and `1` otherwise. The threshold is the already
reported abundant-Y boundary. The 100-fold multiplier gives the abundant bin
priority while preserving a positive weight for every entry. The D-047 training
population has 407,231 out of 2,825,440 entries in this bin, so it accounts for
roughly 94% of the nominal sum of weights. The realized loss share still depends
on the errors. The multiplier is fixed across the ranks. This objective weights
each isotope entry by its input abundance.
Squared mass-fraction error instead multiplies squared native-Y error by `A_i²`.
There is no mass-fraction or inventory term in this fit, no new scaling, and no
cutoff, weight or rank search.

## Fitting and encoding

Use the frozen D-047 offset-log basis verified against the [published aggregate](results.json.gz),
SHA-256 `0660a68e36b7143582c48c821df047c4cdc09952159eaef74b0ca913b7801c54`.
Initialize each rank with weighted least-squares encoding in that original
rank-k subspace. Hold the intercept `mu` fixed. Weighting differs by entry, so
one ordinary SVD no longer solves both ranks. For current rank-k fitted matrix
`L`, form `M = L + (w/max(w)) * (C-L)` elementwise and replace `L` with the
rank-k SVD approximation of `M`. This step minimizes the quadratic upper bound
with curvature `max(w)`. Record weighted objective at initialization and every
sweep. Allow a numerical increase up to `1e-12 * max(1, previous_loss)` and
fail on a larger increase. Stop if improvement is at most
`1e-7 * max(1, previous_loss)` or after 64 sweeps, whichever comes first.
Reaching the cap is reportable. This iteration is a local optimization.

Use a rank-k orthonormal row basis `V` from the last sweep. For each snapshot,
find `z` minimizing `sum_i w(Y_i) * (C_i - (z V)_i)^2` in the fixed basis.
Use positive weights and the full snapshot available to the encoder at
reconstruction time. No held-out row updates the fitted basis or intercept.
With orthonormal rows and weights between 1 and 100, the row-wise weighted
least-squares design has condition number at most 10. Use reduced QR with the
square root of each loss weight multiplying that row of the design. The encoder
can jump at the cutoff because its weights change discretely. This is a
snapshot encoder with a linear log-space decoder and input-dependent projection.
Check that this weighted projection on training does not worsen the terminal
objective. Decode `exp(z V + mu) - 1e-10` with the existing stable inverse.
Retain raw negatives and all finite outputs. Stop on nonfinite arithmetic or a
mandatory failed check, without postprocessing or a retry.

## Controlled comparisons and outcomes

- **Frozen offset-log PCA** supplies its published same-rank reference, including
  its original ordinary projection. Verify its reconstruction identity and
  compute the log errors for the new weighting comparison, without refitting.
- **Projection-only control** encodes the same inputs by weighted least squares
  on the frozen offset-log basis. This step uses zero fits and isolates weighting
  in the encoder.
- **Weighted subspace** uses the same weighted encoder with the fitted weighted
  basis. Its difference from the projection-only control measures the additional
  effect of fitting the basis under the weighted objective.

At both ranks and splits, report weighted and unweighted log-coordinate error
separately from the [D-047 physical scorecard](PROTOCOL.md#report-and-interpretation).
Use abundant-bin native-Y RMS and pooled X RMS as the main validation comparisons.
Report zero/trace error, history/group and species tails, B/Q/Ye, negatives,
strata, and cost. Lower log-space loss with worse physical bulk error is an
unfavorable result for reconstruction. Bulk gains that lose trace or worsen
tails or physical constraints are tradeoffs. Use no outcome-driven fit changes or
automatic winner selection. The evidence is development on one parent simulation.

## Bound, verification, and reporting

At most two weighted fit starts including failures, in order 16 then 32. No
retry. One fresh-process reload does no fitting. Verify exact basis, encoder
and reconstruction fingerprints plus detailed report identities. Use the same
binary64 environment and checked loader as D-047. The two saved rank bases and
iteration traces remain private. Publish validated sanitized aggregates,
attempts, hashes and measured timings. Complete exact pushed head/base review
and public numerical checks before the execution decision. After execution
independently review the new result against the exact candidate and maintain
the human interpretation and merge decisions in the same PR.

After approval, use the [D-047 setup](PROTOCOL.md#checks-attempt-bound-and-receipts)
and run the approved head with the reviewed digest and the retained offset-log
basis. Choose a new ignored campaign directory. Run `reload` with the same
arguments in a fresh process only after a complete primary.

```sh
uv run --no-sync python -B -m crucible.weighted_log_pca primary \
  --source "$pca_source" --protocol-sha256 "$pca_protocol_sha256" \
  --access "$pca_local_access" --reference-basis "$pca_offset_basis" \
  --campaign .local/pca-weighted-run
```
