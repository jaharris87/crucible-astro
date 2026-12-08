# Phase 3C follow-up · rate-informed rank-32 representation

**Proposed D-051 · [governing issue #68](https://github.com/jaharris87/crucible-astro/issues/68).**
Can one rank-32 basis informed by signed XNet rates preserve the instantaneous
directions while a constrained decoder returns physically valid abundances?
D-049 ruled out both rank-16 maps for a learned fit and kept native-Y PCA32 as
the development reference. Its PCA32 validation cosine attainment was 74.32%,
and all 3,220 validation decodes had at least one component below −1e−12.
The largest PCA rate tails were below 1 GK and below 1e6 g/cm³.
[Report](../../docs/reports/2026-12-07-phase3c-rate-directions.md) ·
[Final integration receipt](https://github.com/jaharris87/crucible-astro/issues/64#issuecomment-7520690898)

Planning started on verified main `c1f0d256844b4e289f099b40f120e46bba8b8f73`.
Its tree `c0b452ffc9fd05198909e3498eb229482702f0ea` matches the independent
evidence review of PR #65; merged fast-checks passed all 830 public tests.
[Reviewed PR](https://github.com/jaharris87/crucible-astro/pull/65#issuecomment-7505430481) ·
[Merged checks](https://github.com/jaharris87/crucible-astro/actions/runs/48085808795/job/147545847329)

## Four paired arms

Use column vectors, 160 native molar-Y coordinates in the original species
order, and the original frozen 3A training mean `m` in every arm. For a basis
`V` with 32 orthonormal rows, encode `z = V(Y − m)` and form the affine
decode `y0 = m + Vᵀz`. No whitening or per-species coordinate scaling.

| Arm | Basis | Decoder |
| --- | --- | --- |
| A | Original frozen native-Y PCA32 | Original affine inverse |
| B | Exact PCA32 from A | Project the affine inverse onto the baryon simplex |
| C | One new rate-informed native-Y rank-32 basis | Same affine formula |
| D | Exact saved basis from C | Exact same projection as B |

Measure the constraint effect with B−A and D−C and the rate-informed objective
effect with C−A and D−B. Use the same rows for each contrast. Compare paired
per-state errors, reductions on the same groups and the difference between the
two decoder effects. Label the latter as an interaction, including cases where
the projection removes a rate benefit visible in C. A reproduces the D-049
PCA32 reference. Matched rank refers to the learned 32-dimensional span.
The constrained arms use one additional explicit scalar, baryon inventory,
which is part of the decoder intervention.

## Named data use and dependency request

Authorize only the D-025 finite within-parent benchmark
`ccsn-primary-native-rhs-pointwise` 0.1.0, explicitly loaded with
`use="rhs_training"` and only `split="train"` and `split="validation"`.
Use `fresh_rhs` paired to the original saved Y by record ID, in native signed
molar Y/s, under the D-019 call provenance, recorded T9/rho and original
composition-derived Ye. T9/rho are external conditions for reporting and
neighbor eligibility. Time, group, history and record keys bind provenance or
weights and are absent from both maps. Stored historical derivatives, rates
from differencing snapshots, and any rates evaluated at decoded states are
outside the named use. Preserve signed values, exact-zero rates and all
160 species, with no row selection.

| Role | States / histories / groups | Ordered record-list SHA-256 | Ordered native-Y SHA-256 |
| --- | --- | --- | --- |
| Train | 17,659 / 274 / 66 | `59148dfa608fd227ac1501371c11d0f7c0739c18160a130980ef5d8031d751ef` | `2eddc8b888849ffed7693049fdb231dc2148cdf189afeebec8f8a22b24571470` |
| Validation | 3,220 / 51 / 14 | `7065b0b8731f4c5569df0ecfc68dd2d258f9e6c175895cf545e6beb7375ce543` | `b009418e42456aaa81e14c0b241f45016e0dd3a9ace255f59cfa546d0f326f89` |

Use the exact [3A overlay, payload, eligibility, membership and species bindings](../pca_reconstruction/PROTOCOL.md#permitted-inputs-and-roles)
and the [D-049 joined-input contract](../rate_directions/PROTOCOL.md#named-evidence-and-permission-requested).
Require matching ordered species `(id,A,Z)`, units, call identities, finite inputs,
nonnegative Y, positive B and density, nonnegative T9, unique records and disjoint
histories/groups. Authenticate and compare ordered Y, F, conditions, record
and call fingerprints to the published D-049 bindings before fitting. Authenticate
the frozen 3A numeric NPZ SHA-256
`eba5260d575f765fe0669a9736b2074a56459a34bc3e6b8ed1926ea3439271fc`
and its companion JSON SHA-256
`38505878004c78bb5726c339423254dad9ef2bd4a44192098603a77ec329dd46`
before a numeric-only load. The accepted [D-049 public aggregate](../rate_directions/results.json)
has SHA-256 `4869158b9d0e1ee3505b58e5f01d4f223d5e1b5bcb5ae6c54fa1a25be33ed2f9`.
Planning uses public records only. An authorized runner may perform the checked
loader's immutable full-bundle integrity check. The final-test split stays
sealed and is never returned, transformed, scored or used to make choices.

Request a pointwise-only exception to the [3C dependency order](../../docs/PHASE_3_LAUNCH.md#3c--consistent-reduced-rhs-and-pointwise-learning)
ahead of incomplete 2D/2E for this one representation fit and its saved-state
diagnostic. D-043 keeps 2D paused. D-039 trajectory references have a distinct
source contract. This proposal leaves trajectory qualification, 2E and later
Phase 3 gates pending. Its saved-state derivative is neither a producer call
nor a fitted dynamics model. The finite validation evidence is from one
parent and this split has informed earlier representation work.

## One basis fit

Let `x_i = Y_i − m` for training row i and `s_i = ‖F_i‖₂`, using a scaled
norm. Retain A's uniform state-row weights `p_i = 1/Ntrain` so the state
term alone has the same objective as the frozen PCA. For the rate term let
`w_i = 1/(G H_g n_h)`, with G operational groups, H_g histories in row i's
group, and n_h rows in its history. This gives equal total weight per group,
then equal history weight within each group, then equal row weight within
each history. Compute `s*` as the weighted median of strictly positive
training `s_i` using the rate weights renormalized on that population. Take
the smallest positive norm whose cumulative weight reaches half, with
canonical membership order resolving ties. Compare twice the cumulative
weight with the total positive weight using exact rational group/history
weights for the median selection, including equality at half.

Set `r_i = F_i / max(s*, s_i)` (exact zero for zero F). Small rates retain
relative magnitude under the common scale s*, so tiny directions are never
amplified to unit length. Rates at or above s* each have unit norm, so their
contribution depends on group/history weight and direction, independent of
how fast they burn. Compute `S = Σ p_i ‖x_i‖₂²` and `R = Σ w_i ‖r_i‖₂²`
on training only. Stop if there are no positive training rates, if either
block energy is zero or nonfinite, or if scaling cannot be represented safely.

Stack state rows `sqrt(p_i/(2S)) x_iᵀ` and rate rows
`sqrt(w_i/(2R)) r_iᵀ`, each in train membership order. Take the first 32 right
singular vectors in one deterministic thin SVD using the locked 3A CPU binary64
SciPy `gesdd` path, one BLAS thread, with no further centering of either block.
Equivalently minimize the sum of discarded squared energies with a fixed 50%
weight for each block after trace normalization. The rate rows are tangents
anchored at zero, so a directional mean is not subtracted. Both fit terms use
native-Y directions. Absolute native-Y/s rates are used for scoring.
Freeze scales, rank and weights. Save the basis, center, scales, singular
spectrum and input bindings. Set each row's largest absolute loading positive
using native order for tied loadings. Require max Gram error ≤1e−12 and a
resolved rank cut `s32 − s33 > 1e−12 s1` on the descending singular values.
An unresolved cutoff is inconclusive and spends the single fit. No data-driven
weight, alternate rank, constraint variant, restart or follow-up fit is in scope.

## Decoder and actual directional derivative

Let `a` and `Z` be ordered mass and charge numbers. The B/D decoder receives
`(z,B0)` and minimizes `½ ‖y − y0‖₂²` in **unweighted native Y** subject to
`y_i ≥ 0` and `aᵀy = B0`. At encoding, compute `B0 = aᵀY` from the full
composition then available and carry that scalar with z. Decoding needs either
that explicit encoded scalar or the same inventory supplied by the caller.
The diagnostic always uses the encoded scalar. It is not fixed to unity or
retrieved from the reference at decode time. B/D use 32 coordinates plus
one inventory value. A/C use the 32 coordinates only. No reference Y, Q, Ye,
rates or other target-derived quantities may enter the decoder. Future
inventory availability and evolution for rollout would need their own contract.

With positive ordered a and `B0 > 0`, the unique minimizer is
`y_i = max(y0_i − λ a_i, 0)`; solve the monotone mass equation by sorting
the breakpoints `y0_i/a_i` and solving on the active interval. Handle ties
together and use stable sums. Require finite `λ,y`, literal nonnegative y,
and `|aᵀy − B0| ≤ 1e−12 B0`. Independently evaluate the KKT residual
`‖y − max(y0 − λa,0)‖∞`, which checks stationarity and complementary
slackness together. Its limit is
`1e−12 max(‖y0‖∞, |λ| ‖a‖∞, ‖y‖∞)`, with exact equality when the scale is
zero. A post-hoc renormalization is not part of the map. Nonpositive or
nonfinite inventories and invalid numeric results are mandatory failures.

For every original saved (Y,F), evaluate `u = VF`, `v = Vᵀu`. For A/C set
`H = v`. For B/D differentiate the actual composition map
`Y ↦ (V(Y−m), aᵀY) ↦ y` with the inventory direction `β = aᵀF`.
Record β and the residual `aᵀH − β`; do not force exact conservation on
the supplied rates or replace β with zero. The rate estimate is the forward
directional derivative for the formal path `Y + tF`, t decreasing to zero
from positive values. Extend the encoder formula to this path, even where
the supplied numerical tangent points out of the feasible input orthant.
Report outward components and keep those rows. For B/D, B0 stays positive
locally because its value at t=0 is positive.

Given the signed slack `q_i = y0_i − λ a_i`, compute a scalar λ' to solve
`aᵀH = β`, with
`H_i = v_i − λ' a_i` for `q_i > 0`,
`H_i = max(v_i − λ' a_i,0)` for `q_i = 0`, and
`H_i = 0` for `q_i < 0`. Positive decoded support guarantees a strictly
monotone scalar equation. The derivative can equivalently be checked by
least squares on the tangent constraints, free on positive support,
nonnegative on ties, and zero on strictly inactive species. Resolve
slack signs reliably, with exact or higher-precision fallback at ambiguous
floating-point ties, rather than silently merging near ties. Apply the same
calculation along −F at a kink, report the conventional backward derivative
as its negative, and count components where the two differ. Score only
the forward derivative. A centered secant across a kink can average distinct
derivatives. For each computed constrained tangent verify finite `λ',H`,
exact H=0 on strictly inactive coordinates, H≥0 on tied coordinates, and
`|aᵀH − β| ≤ 1e−12 (‖a‖₂ ‖H‖₂ + |β|)` using its signed path's β. Independently
evaluate the infinity-norm residual of the three-case formula for H above,
with limit `1e−12 max(‖v‖∞, |λ'| ‖a‖∞, ‖H‖∞)` using the signed v. Both
residual checks require exact equality when their scale is zero.

For both the saved reference (Y,F) and predicted (Yhat,H), compute
`B = aᵀY`, `Q = ZᵀY`, `Ye = Q/B`,
`Bdot = aᵀF`, `Qdot = ZᵀF`, and
`Yedot = (Qdot − Ye Bdot)/B`, using the corresponding state and tangent
in each case. Apply no charge or Ye constraint. This permits weak evolution
and distinguishes real rate error from error in the reconstructed observable.
No energy or heating quantities are inferred.
[Native moment contract](../../docs/science/validation/PHYSICAL_ERROR_BUDGETS.md)

## Verification before any private start

Run the [public synthetic probe](synthetic_probe.py) in the locked environment.
It checks the rank-32 objective, rate clipping and group/history weights on
generated arrays. Its tiny projection fixtures use independent support
enumeration as a primal oracle and verify forward and backward differences at
a boundary, an inventory tangent, and a changing Ye. This is planning evidence.

Require independent exact-source review and passing required CI on a future
implementation. Verify the actual loader and map paths with public controls for
row or species permutation, sealed-role refusal, validation mutation leaving
training fit inputs/scales unchanged, all-zero F, finite negatives in an affine
arm, multiple projection ties, one-ULP perturbations on both sides of a tie,
strict inactivity, entry and exit at a boundary, moving B0, inadmissible
inventory, a deliberately omitted β and a mass-preserving wrong H. The two
wrong-tangent controls must fail the applicable residual checks. Include the
exact-half weighted-median fixture and reject a changed published PCA32
neighbor count in the pre-fit reconciliation.
Check closed-form and independent projection/KKT oracles. Compare directional
derivatives at both signs for public smooth and kink fixtures against one-sided
differences to scaled error ≤1e−7 on two consecutive decade steps, using a
known local segment and a stable scaled tangent. Include a case where a centered
difference fails the forward oracle. For private B/D rows require the KKT and
directional checks on every row. Audit both one-sided secants on every row
with an exact tie and one non-tie row per split and constrained arm where
available. Select the latter by the smallest `min_i |q_i|/a_i` with
ascending membership index breaking equal distances. For each sign σ, use
the path in `(y0,B0)` with direction `σ(v,β)/d`, where
`d = max(‖v‖₂, |β|/‖a‖₂)`; exact zero requires H=0 and skips the secant.
Take steps h and h/10 with `h = min(1e−4, b/4, c/4)`, where b is the first
strictly positive signed-slack zero along the outgoing affine branch for an
initially nonzero slack, and c is the first positive step at B0=0. Use infinity
when no such event exists. At both steps the forward quotient along the
signed path must match `Hσ/d` in L2 error within
`1e−7 max(1, ‖Hσ/d‖₂)`, where Hσ is the forward derivative along σF.
Use higher precision if needed to resolve the step, signs or subtraction.
A mandatory check that cannot be resolved makes the run inconclusive.
Public controls also cover changed retained F, H, basis and receipt fields,
and prove the fresh-process path makes zero fit calls.

## Separate measurements and frozen validation screens

Report per-split measures for all four arms, with full attempted-case accounting and the
[D-049 definitions](../rate_directions/PROTOCOL.md#measurements-and-fixed-development-screens)
for shared metrics. Before fitting, reconcile A against the D-049 PCA32
snapshot, physical and rate aggregates on both splits, and against the single
published neighbor aggregate with validation queries and training references.
Match integer counts and undefined categories exactly, and comparable
floating reductions within relative 1e−10 and absolute 1e−15 in their
reported units. Benchmark mismatch stops the campaign. Report thresholds below
as development triage, with validation used for the single decision and
training for diagnostics and fitted scales. These are not D-024 or astrophysical
accuracy tolerances.

1. **Snapshot.** Report pooled, equal-history and history-first equal-group
   native-Y RMS, per-species and original 3A abundance strata, using the same
   raw reference Y. For a positive representation result, require D pooled and
   equal-group validation RMS ≤1.10 times B on each reduction.
2. **Physical.** Publish raw negative counts, minima, affected row counts and
   signed B, Q and Ye errors. On every validation row D must have literal
   nonnegative Yhat, positive B, `|B−B0| ≤ 1e−12 B0`, Ye in [0,1] within
   1e−12 arithmetic slack, and `|ΔYe| ≤ 1e−3`. Apply the same screen to B.
   For affine comparators report the original D-049 physical screen
  independently. For a finite affine decode with B≤0, count the invalid
  inventory and mark Ye and its rate undefined while retaining the Y, Q and
  rate diagnostics. A constrained decode violating numerical feasibility in
   either split is an invalid measurement. A valid decode with excessive
   snapshot or Ye drift is a scientific failure.
3. **Rate.** Score the actual H against F. Use the D-049 absolute native-Y/s
   residual metrics, sign reversals and zero leakage/loss by species,
   gain, cosine and relative error `L = ‖H−F‖₂/‖F‖₂` on nonzero F, with
   exact H=0 required for zero F. Use stable scaled norms and reductions.
   Report pooled, history and group summaries and fixed marginal T9 and
   density bins from D-049, plus the fixed intersection T9<1 GK and
   rho<1e6 g/cm³. Show exact support, p90/p99 L, cosine attainment and native
   RMS, highlighting the two cool/low-density marginals even when the total
   improves. D must pass all four D-049 rate cutoffs (group-balanced M≤0.5,
   p90 L≤1, worst group mean L≤1, cosine≥0.8 for ≥90% of nonzero-F rows).
   Additionally D must have strictly smaller M and at least 20% reduction
   versus both A and B, no higher p99 L or worst-group mean L than either,
   and p90 L in each cool/low-density marginal ≤0.90 times both A and B
   (require nonzero-F support). Summarize Q and Ye and their rates with
   signed bias, RMS and p99 absolute error, including the same marginals
   and zero-reference cases. Require D's equal-group RMS errors for Qdot
   and Yedot each ≤1.10 times B, with exact zero required if B's error is zero.
4. **Near neighbors.** Query validation against training references only.
   Reuse the D-049 cross-group/history search, fixed
   condition windows, training-only latent standard deviations, tie rule,
   distance cutoff and native F versus latent u disagreement for both basis
   maps. Use the same 32-axis pairs for A/B and for C/D, so a decoder cannot
   change this comparison. Report decoded H disagreement and `|ΔB0|` on
   those same pairs separately. Also report cross-basis summaries on the
   common matched validation queries, identifying that the selected training
   pair can differ by basis. D's separate near-neighbor screen requires at
   least 50% validation matches, at least one per validation group and at
   most 10% with material latent-rate disagreement (D-049 `d>0.5`).
   This screens the 32-axis representation with T9/rho available. It does
   not test a conditional kinetics model with carried inventory or establish
   closure. Sparse support blocks a further recommendation.

Passing the first three screens supports the finite representation claim.
Passing the fourth as well permits a recommendation for a separately decided
learned-RHS protocol. Record failed screens independently, including the case
where the representation passes and the neighbor screen fails. Complete the
valid four-arm measurement and reproduction after a scientific miss. A
reproduced negative result is a deliverable. Stops for provenance, numeric
domain, reference reproduction, rank resolution, mandatory verification or
fresh-process mismatches yield invalid or inconclusive evidence and preserve
the attempted status. Report all failures without retrying or retuning.

## Bounded execution and handoff

After separate maintainer approval and implementation review, permit one primary
start with at most one new basis SVD followed, after a complete primary result,
by one same-host fresh-process verification with zero fits. Both starts count
even if interrupted or failed. In the second process authenticate the saved
numeric-only basis and input/primary receipts, reload, recompute all four arms'
outputs, and require matching per-array fingerprints and deterministic report
fields. Recompute declared training scales as a check without fitting.
Record locked source, environment, CPU/thread and batch policy, timings and
peak memory. Privately retain attempted-case logs, authenticated bindings,
basis, per-row decodes and rates, active sets/kinks, residuals, neighbor
identities and deterministic reports. Only allowlisted aggregates, public
species labels, digests and de-identified summaries are candidates for public
evidence. No private access or experiment occurs during planning. Producer
calls, learned latent RHS, integration, rollouts, final-test release, data or
model redistribution and merge require separate authority.
