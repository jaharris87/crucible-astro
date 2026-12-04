# Artifact card — Phase 3B composition autoencoder v0.1

**Status:** reproduced finite snapshot experiment, with focused review of a repair and human interpretation/merge acceptance pending. The artifact is retained privately; this card and [sanitized aggregates](../../experiments/ae_reconstruction/results.json) are not a model or data release.

## Identity and permitted purpose

One composition-only encoder/decoder maps 160 ordered native molar abundances Y to 16 coordinates and back. Its sole evaluated purpose is finite train/validation snapshot reconstruction on `ccsn-primary-native-rhs-pointwise` 0.1.0, with the exact grouped memberships and source bindings in the [protocol](../../experiments/ae_reconstruction/PROTOCOL.md). D-045 [accepted](https://github.com/jaharris87/crucible-astro/issues/56#issuecomment-7385509405) that experiment, state use and representation-only exception. The finite dataset has one parent context; neither the training nor validation results qualify other networks, trajectories, physical predictions or production uses.

Executed source: `874e6212d0a2e694d03a6a1f5b00b9b7d8f42475`. Accepted protocol SHA256: `a1c06a8e209c3e7fd0db2a8ffad5ecb3797c8930424e7ebdb09256bd3382efb7`. Private numeric encoder/decoder/transform artifact: **215,506 bytes**, SHA256 `7d4484fb18ba16f389bbdd4caf82e63a7cdb2191ded268af4d2972be0ed31a1d`; companion manifest SHA256 `0c939142227745358b8550507ade744bacb958c7a6f365ed38d3b7d0585ce309`. Archive loading is numeric-only, without pickle, after hash, size, protocol and data/species contract checks. These identifiers do not grant redistribution rights.

## Map and training

For Y≥0, `q=log1p(Y/1e−10)` and `x=(q−mu)/scale`, where each q mean and population standard deviation is estimated on training rows only and `scale=max(std,1)`. The inverse is `Yhat=1e−10*expm1(xhat*scale+mu)`. Inputs must be finite and nonnegative; decoded finite log coordinates below zero produce negative Y, with a lower mathematical bound of −1e−10. The repaired implementation rejects nonfinite inputs, affine intermediates, parameters and outputs rather than silently repairing them. The executed source's missing pre-activation checks and the [bounded evidence about their effect](../../experiments/ae_reconstruction/FINITE_BOUNDS.md) remain explicit.

The float64 CPU network is `160→64→32→16→32→64→160`, tanh hidden layers with linear bottleneck and output. The fixed seed is 20261203; Adam, minibatch ordering, equal standardized-log squared-error weights, stopping and retry limits are pinned in the protocol. T9 and density are not encoded; they appear only in diagnostic strata. Validation loss selects the checkpoint and drives stopping. One primary and one clean refit used the same seed; epoch 292 was selected and both stopped at the 300-epoch limit. There was no architecture search, scientific retry or third fit.

## Measured limitations

Validation native-Y pooled RMS is 1.93686e−3 and maximum absolute error 0.250261. All 3,220 validation states have negative raw components; 141,392 components are negative, including 121,595 below −1e−12. Maximum absolute inventory difference from each input, |ΔB|, is 1.72553; maximum |ΔYe| is 0.0662116, and pooled A-weighted RMS is 0.0164337. No invalid decoded B/Ye denominator or finite Ye outside [0,1] was observed on train or validation. The separate nonnegative projection removes negatives but does not repair the large native-Y and inventory errors; it is not part of the pinned map.

At the same dimension and validation population, frozen PCA has pooled native-Y RMS 1.02469e−4 but much larger absolute errors in zero and tiny-reference populations. The AE's offset-log objective and PCA's unscaled native-Y objective differ as well as their architectures, so this comparison does not isolate a method effect. The [report](../reports/2026-12-03-phase3b.md) gives species, history/group, tails, strata, constraints and cost evidence. No quality threshold, generalization, physical application, energy, learned-RHS or rollout claim is made.

## Reproduction and boundary

The primary, fresh-process reload and fresh-checkout clean refit passed their declared checks on the same host. Model-parameter, reconstructed-state, epoch-trace and metric differences were zero; artifact bytes matched. Costs and actual software/hardware settings are in the report and aggregates. The [guide](../../experiments/ae_reconstruction/README.md) describes verified loading and the bounded campaign. Final test remains sealed; 2D remains paused, and any reduced-RHS experiment requires a separately accepted scope. Human interpretation and merge decisions remain outstanding.
