# Mass-fraction and log-space PCA for composition reconstruction

[Issue #62](https://github.com/jaharris87/crucible-astro/issues/62) governs this
snapshot-only comparison after [#54](https://github.com/jaharris87/crucible-astro/issues/54),
[#58](https://github.com/jaharris87/crucible-astro/issues/58), and
[#60](https://github.com/jaharris87/crucible-astro/issues/60). The maintainer invoked
all three variants. Private execution needs acceptance of this reviewed protocol,
its purpose-specific snapshot use and the representation-only exception ahead of
incomplete 2D/2E. 2D stays paused. Final test stays sealed. Exclude producer calls,
new AE fits, RHS learning, integration, rollout, data/model release, and method
or rank selection from validation.

## Data, maps and comparison

Use the [checked `state_training` loader](../../docs/science/data/LOADING.md) for
exact 3A `train` (17,659 rows, 274 histories, 66 groups) and `validation` (3,220,
51, 14). Bind shared qualification/payload/membership/order and each role's
ordered record IDs and native Y bytes to the published [3A aggregate](../pca_reconstruction/results.json)
with SHA-256 `562e1cbbdf2628a17b5ef4ee8e5d0e46e1ed876bbcd7f4ebc0bcb3af0d976200`.
The immutable loader verifies the full bundle, including all role bindings, as
in 3A and D-046. This experiment receives only train and validation outputs and
ignores the returned RHS. It never requests, transforms, scores, or inspects
the final-test split for performance.
Use all 160 ordered native molar abundances Y. T9 and density are reporting strata
only. One parent simulation limits what the validation evidence establishes.

| Arm (execution order) | Fit coordinates \(u_i\) | Raw inverse |
| --- | --- | --- |
| Mass fraction | \(A_iY_i\) | \(\hat u_i/A_i\) |
| Offset log | \(\log(Y_i+10^{-10})\) | \(\exp(\hat u_i)-10^{-10}\) |
| Floor log | \(\log(\max(Y_i,10^{-30}))\) | \(\exp(\hat u_i)\) |

Follow the [3A numerical algorithm](../pca_reconstruction/PROTOCOL.md) in each
coordinate system. Fit the per-component mean and one full pooled SVD on training
only in binary64, without unit-variance scaling or whitening. Truncate that same
basis at ranks 16 and 32. The full basis is a numerical control, not a candidate.
Compare with the frozen native-Y PCA at the same ranks without refitting it.
Mass-fraction PCA minimizes squared mass-fraction error on the training rows
among centered linear rank-k projections. The log variants test whether a linear
projection after a multiscale transform improves physical reconstruction. The
log contrast changes both the mapping and its small-abundance scale. The earlier
AE is descriptive context because its model and objective differ.

Use natural logs. Use `expm1` near/below the offset to reduce cancellation. Keep
finite negative decodes of mass-fraction and offset-log PCA visible. Floor log
maps zero, below-floor positives and equality to the same coordinate before
projection. Its decoder can emit positives below the input floor, and it has no
exact-zero channel. Retain finite positive subnormals and count them. A floor-log
exponential rounding to zero is a mandatory numerical failure. Any nonfinite
transform, inverse, reconstruction or metric is a mandatory failure. No clipping,
normalization, inventory projection or output floor is applied.

## Report and interpretation

For both splits and ranks, score the raw decoded Y with the original
[3A metrics](../pca_reconstruction/PROTOCOL.md#reconstruction-and-constraint-reporting). Report
pooled and history-first equal-group error, state/species/history/group tails,
fixed metadata strata, finite negative counts (including below `-1e-12`), and
per-input B, Q and Ye. Retain the detailed history/group reports locally. Report
separate native-Y error and mass-fraction RMS/L1 summaries. Preserve the 3A
reference-Y populations (`0`, `(0,1e-12)`, `[1e-12,1e-6)`, `>=1e-6`) and add
mass-fraction error in those same populations. For both log variants, report
input zero and positive below/equal/above `1e-30` populations, their native-Y
errors, and decoded zero/below-floor/subnormal counts. State absent populations.
Keep training errors in fitted coordinates separate from native and physical
metrics. Use the published 3A values where the definitions match.

Use validation RMS in X and native-Y RMS in the `>=1e-6` bin as the primary bulk
comparisons at each rank. Lower error supports a change on that metric. Report
disagreement between these metrics, ranks or groups, and any worsening of
zero/trace error, worst-group/species tails, negatives or B/Q/Ye explicitly.
Report trace gains alongside any bulk loss. These are descriptive comparisons,
without tuned thresholds, statistical generalization claims or an automatic
winner. No dynamics or speedup claim follows.

## Checks, attempt bound and receipts

Before any private load, require the exact reviewed clean pushed source, the
reviewed protocol digest, pinned Python/lock, byte-identical installed relevant
modules and all five 3A BLAS thread settings at one. Synthetic checks cover
independent forward/inverse oracles, physical domains and floor collisions,
numerical failure, validation mutation, no-fit reload and rejection of unrelated
snapshot roles. After load require exact 3A bindings and disjoint roles. Training
coordinate MSE agrees with the discarded singular-value energy (`rtol=1e-8`,
`atol=1e-24`). Full projection on both roles agrees with its mapped input within
`2e-12 * max(1,max(abs(u)))` component-wise, and its inverse agrees with the
uncompressed inverse within `rtol=2e-10`, `atol=2e-12`. Comparing to the
uncompressed inverse isolates full-rank numerical error from floor collisions.

Attempt at most **three fits, including failures**, one per arm, in order. No
automatic replacement or clean refit. After all primary results, reload in one
fresh same-host process using the retained numeric bases and the same frozen
source, inputs and settings. Reload performs no fit, verifies stored basis file
and array identities, and requires exact fingerprints of recomputed latents,
reconstructions and detailed reports. This verifies reload, not independent
refitting or cross-host portability. Stop on invalid bindings, a mandatory
numerical check, a failed fit, or any unexplained reload difference. Keep started
and completed receipts and any available partial outputs. Poor but valid
reconstruction is deliverable evidence and authorizes no rerun.

Retain private bases, detailed reports, hardware/software/settings and local
failure evidence in one new ignored campaign directory on the authorized host.
Record wall time for input loading, coordinate transforms, SVD, projection,
inverse, reporting and basis persistence, and process peak RSS. Timings are
batch measurements with shared costs stated separately. Publish only aggregate
diagnostics, tested source and protocol identifiers, sanitized attempt status,
and artifact digests. After execution update the same draft PR, independently
review the exact result, confirm fast-checks, and obtain human interpretation and
merge. After human merge verify the tree and required checks before closeout.

Use Python 3.12.9 and a locked, noneditable install. Set the five thread setting
variables in the [3A recipe](../pca_reconstruction/README.md#reproduce-the-declared-campaign)
before Python imports. After approval use the reviewed protocol digest, the exact
approved executable head and an unused directory directly under `.local`.

```sh
uv run --no-sync python -B -m crucible.pca_transforms primary \
  --source "$pca_source" --protocol-sha256 "$pca_protocol_sha256" \
  --access "$pca_local_access" --campaign .local/pca-transforms-run
```

After a complete primary, execute the same command with `reload` in a fresh
process. Inspect `reload/public-summary.json` for the allowlisted aggregate;
other campaign paths stay private.
