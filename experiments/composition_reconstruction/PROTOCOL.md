# Controlled composition reconstruction protocol

**2026-12-04 proposal · [Governing issue #60](https://github.com/jaharris87/crucible-astro/issues/60).**
The [merged survey](../../docs/reports/2026-12-03-composition-reconstruction-survey.md)
motivates four paired rank-16 snapshot reconstruction configurations. The floor,
precision and underflow policy, coefficients and development margins below are
concrete proposals for review and maintainer decision D-046. The current
authority covers protocol preparation, public synthetic probes, and review.
Private execution requires an explicit decision on the exact reviewed protocol,
the named train/validation state use, a representation-only dependency exception
ahead of incomplete 2D/2E, and the bounded campaign. D-044 and D-045 applied to
their respective runs. Issue #56 has its own closeout.

## Scope and exact inputs

The unit of prediction is a composition snapshot from one finite within-parent
benchmark. Use only train and validation from the checked
[benchmark loader](../../docs/science/data/LOADING.md),
`load_benchmark("ccsn-primary-native-rhs-pointwise", "0.1.0",
use="state_training", split=role, config=local_access)`, with these exact
[3A/3B bindings](../pca_reconstruction/PROTOCOL.md#permitted-inputs-and-roles).

| Binding | Expected SHA256 or count |
| --- | --- |
| Qualification overlay | `e1bcd8b3cceabf252c1307ad008cdbc4a1da1cd556e84bf923d742ce3cf2ce0c` |
| Payload | `f4171d1600586f28b4a514071c8c029d1a84c7634f9f11ae8a6b4b25c6a0c980` |
| Membership | `f5a99420101fb7b73e94d481d64aab2c279a5f04915d76f20b84edd2b98bdd3a` |
| Eligibility | `9e135890f3ef34444a737475415b9e7d1d5fe861adbcda90c1297740bd2da2ad` |
| Ordered species list | `762ae10a75a37493d279fd421a0c78ce71d322c4c2193a3ef883a1d8dfa4f3ad` |
| Ordered train record list | `59148dfa608fd227ac1501371c11d0f7c0739c18160a130980ef5d8031d751ef` |
| Ordered validation record list | `7065b0b8731f4c5569df0ecfc68dd2d258f9e6c175895cf545e6beb7375ce543` |
| Train | 17,659 rows, 274 histories, 66 groups |
| Validation | 3,220 rows, 51 histories, 14 groups |

Verify the loader's immutable bindings and the experiment's expected roles,
counts, order, disjoint record/history/group membership, and canonical
compact sorted-key UTF-8 JSON digests. Bind the exact per-role binary64 Y-array
digest and common ordered `species_Z_A` digest to each run. Keep all 160
components in native molar-abundance Y order and units. Validate shapes, finite
nonnegative reference Y, ordered nuclear Z/A with `A>0` and `0<=Z<=A`,
finite positive input B, and finite input Ye in [0,1]. Preserve signed zero
in source bindings and count both signs as reference zero. A mismatch fails
before fitting. The loader structurally verifies all roles when serving a
permitted split. The campaign requests only train and validation, ignores RHS,
and leaves final test sealed for fitting, selection, scoring and inspection.

Only Y enters the encoder and only the 16 coordinates enter the decoder.
T9, density, recorded category, history and group are diagnostic metadata.
Ye, time, identifiers, inventory targets and thermodynamic fields are excluded
from the maps. Every data-derived statistic uses only the ordered training
rows. No resplit, filter, resampling, target normalization, projection, decoder
side channel, or changes to frozen artifacts. 2D stays paused under
[D-043](../../docs/DECISIONS.md#decision-d-043-pause-incomplete-2d-prepare-reconstruction-proposal).
Producer calls, RHS learning, integration, rollout, energy, architecture
search, final-test release, data/model release and deployment are outside
scope.

## Controlled matrix

Use the [3B architecture](../ae_reconstruction/PROTOCOL.md#transform-objective-and-model)
`160 → 64 → 32 → 16 → 32 → 64 → 160`. All affine layers have bias and
float64 CPU parameters. Apply `tanh` after layers 1, 2, 4 and 5, with a linear
bottleneck and final affine. Before exp, the output coordinate for each species
is `u_j = log(mean_train(Y_j) + epsilon) + v_j`, where `v_j` is the final
affine output and the species intercept is frozen across all arms. Fix
`epsilon = 1e-10` in native Y units. Decode `Yhat = exp(u)` in every arm.
The intercept starts predictions at species-dependent scales while the
unrestricted final affine allows positive Yhat below the input floor. No
abundance floor, ceiling, clipping or subsequent normalization is applied to
the output.

For each arm's encoder transform `t_j(Y)`, compute the training species
population mean `mu_j`, standard deviation `sigma_j` (ddof=0), and
`s_j=max(sigma_j,1)` in binary64. Feed `(t_j(Y)-mu_j)/s_j` to the encoder.
Save raw and effective scales, including constants. For the shared loss
transform define `g(Y)=log1p(Y/epsilon)` and
`slog_j=max(std_train(g(Y_j), ddof=0),1)`, fit once for all arms. In A the
encoder scales equal the common loss scales. Keep the floor `f = 1e-30` and
the loss offset distinct, including when reporting collisions and traces.

Let `e=Yhat-Y` and `dX=A*e` component by component. Compute `X=A*Y`,
`B=Y·A`, `Q=Y·Z` on reference snapshots. The scalar normalizers
`rX=sqrt(mean_train,components(X²))`,
`rB=sqrt(mean_train(B²))`, `rQ=sqrt(mean_train(Q²))` are shared training
statistics. Require each to be finite and strictly positive. For each batch,
using its actual row count, compute these squared losses in the indicated
order of operations.

| Term | Definition |
| --- | --- |
| Log-sensitive | `Llog = mean_rows,components(((hhat-g(Y))/slog)²)` with the stable predicted log coordinate below |
| A-weighted component | `LX = mean_rows,components((dX/rX)²)` |
| B inventory | `LB = mean_rows(((e·A)/rB)²)` |
| Q inventory | `LQ = mean_rows(((e·Z)/rQ)²)` |

Use the indicated left-to-right sum of active terms. All proposed coefficients
are 1 after normalization. D matches each input's B and Q softly. These
moments can hide compensating isotope errors. Ye is separately measured as
`Q/B`, with no Ye loss term and no assumed time invariant or unit B.

| Arm | Encoder transform | Objective |
| --- | --- | --- |
| A | `log1p(Y/epsilon)` | `Llog` |
| B | `log(max(Y,f))` | `Llog` |
| C | `log(max(Y,f))` | `Llog + LX` |
| D | `log(max(Y,f))` | `Llog + LX + LB + LQ` |

B vs A tests the input coordinate **including** its fitted recentering and
rescaling under a shared outcome and objective. C vs B tests the proposed
A-weighted component term at the proposed floor and weights. D vs C tests the
joint addition of two soft inventory terms. It cannot allocate their effects
individually. This sequence has no estimate for floor-by-loss interactions or
the effect of the shared positive decoder. The frozen
[rank-16 PCA](../../docs/reports/2026-11-30-phase3a.md) and
[3B AE](../../docs/reports/2026-12-03-phase3b.md) are descriptive references.
Compare only matching metric definitions and populations after checking
identities. Positivity and the optimization/checkpoint policies differ from
3B. Read the frozen public aggregates without refitting or regenerating either
reference. The survey and [its merged receipt](https://github.com/jaharris87/crucible-astro/pull/59#issuecomment-7413920127)
establish the design's provenance. The paired results concern these settings and
these groups. Two seeds disclose limited optimizer sensitivity on shared data.

## Precision and failure behavior

Use locked Python 3.12.9, NumPy 2.5.5, SciPy 1.18.1 and PyTorch 2.9.1,
deterministic CPU kernels and float64 from checked input through transform,
affine/tanh, intercept/add/exp, loss, backward, Adam and physical reductions. Set
`OPENBLAS_NUM_THREADS`, `OMP_NUM_THREADS`, `MKL_NUM_THREADS`,
`VECLIB_MAXIMUM_THREADS`, `BLIS_NUM_THREADS` to 1 before numerical imports
and PyTorch intra-op and inter-op to 1 before work. Use no autocast, GPU,
downcast or explicit flush-to-zero mode. Record the actual host, OS, CPU,
backend, lock and settings. Public binary32 probes exercise portability of
the proposed floor, without authorizing binary32 fitting.

Compute the predicted log-loss coordinate as
`hhat = torch.nn.functional.softplus(u - log(epsilon), beta=1.0, threshold=40.0)`.
In real arithmetic this is `log1p(exp(u)/epsilon)`. The explicit linear branch
above 40 avoids overflowing an intermediate exponential and its correction is
below binary64 rounding precision there. Use ordinary autodiff through the
specified kernel. The separately emitted `Yhat = exp(u)` enters the physical
terms and reports. `hhat` and its derivative can remain nonzero when the
emitted abundance has rounded to zero. The derivative through the emitted
exp used by physical terms is then zero. This arithmetic policy is common to
all four arms.

Check finite input transforms, all affine outputs **before** tanh, latent,
decoder coordinate u, loss coordinates and terms, representable outputs,
gradients before the update, and parameters and numerical optimizer state
after the update. Check finite reporting reductions where defined. A nonfinite
intermediate, including overflow in exp, moments, squares or gradients, fails
the attempt. Preserve the stage and evidence. Keep finite positive subnormals
and subfloor values. A finite u rounded to zero by exp is a numerical
underflow. Count underflows over all training forward passes (with the number
of component evaluations and row visits) and at terminal evaluation separately,
including affected rows and positive reference components lost. Report positive
subnormal and subfloor counts and minimum finite u separately. Never substitute
epsilon for an emitted zero.
Require every checked decoded row to have finite positive B and finite Q and
Ye in [0,1]. A negative output, all-zero row or invalid inventory is a numerical
failure. Preserve enough evidence to diagnose it. Distinguish exp rounding
from squared nonzero residuals that underflow during diagnostics.

Before private execution, public probes on the intended host must check
zero, signs and both sides of f, constants and scales, casting before/after a
floor (including positive binary64 values that become zero in binary32),
positive exp below f, normal/subnormal and round-to-zero behavior, exp and
loss overflow, affine overflow hidden by tanh, and finite analytic forward
and gradient controls. Probe both the stable log-loss and emitted exp paths at
ordinary, finite-exp/overflowing-ratio and exp-underflow inputs. Probe actual
kernels with normal and subnormal interior
values and finite-to-zero/overflow examples. Record observed boundaries or
backend limitations rather than infer an exact crossing from a rounded
logarithm. An environment incompatible with the approved policy fails
preflight.

Protocol-stage public probes on CPU with the locked numerical packages verified
that `1e-30` is normal in binary32 and binary64, that exact-zero and clamped
inputs collide, and that representable positive outputs can lie below it.
They observed cast-to-zero, exp subnormals, arithmetic zero and exp overflow.
At binary64 `u=700` the direct exp/epsilon intermediate overflowed with finite
emitted Y, while the specified loss was finite with derivative 1. At `u=-746`
the emitted Y was zero and the specified loss coordinate and derivative were
both about `1.04e-314`. These are synthetic kernel observations. The executable
candidate still requires its own pre-fit probes.

## Pairing, checkpoint and attempt limits

Use PyTorch `nn.Linear.reset_parameters` defaults in the 3B module order.
Initialize with the first seed in each pair before model construction and
make a separate CPU generator for permutation with the second seed.
The two pairs are `20261203/20261204` and `20261205/20261206`. Verify exact
initial parameter and per-epoch order digests within each seed across all
arms. For every epoch use one `torch.randperm` of the ordered train rows
and contiguous batches of 256 including the 251-row remainder. Each row
appears once per epoch. No reshuffling in validation or evaluation.

Use the 3B PyTorch Adam settings in all arms: `lr=0.001`,
`betas=(0.9,0.999)`, `eps=1e-8`, `weight_decay=0`, `amsgrad=False`,
`foreach=False`, `fused=False`, `maximize=False`, `capturable=False`,
`differentiable=False`. Zero gradients with `set_to_none=True`. One update
per batch, no scheduler, clipping, dropout, extra regularizer, row reweighting
or gradient updates on validation. Record each epoch's row-weighted average of
batch objectives and active terms. Evaluate only the checkpoint after epoch
300 for each fit, after the last update. The planned training is exactly 300
epochs unless a failure stops it. No validation-selected checkpoint, early-stop
alternative, seed selection or tuning. Both final train and validation reports
are retained. In fixed ordered batches of 256, compute all four terminal loss
terms on both splits for each arm, including inactive terms, using row-weighted
batch reductions and no gradients. Record the terminal terms separately from
online training losses and physical reports. The reused validation groups are
development evidence.

Primary fit order is seed 1 A/B/C/D, then seed 2 A/B/C/D, each in a fresh
process. After each successful primary fit, verify and reload its saved artifact
in a fresh process, recomputing both split evaluations without fitting model
parameters or preprocessing. Restore the train-only envelope and loss
normalizers from the artifact. After the primary roles and reloads, refit
**D, seed 1** in a fresh checkout and locked noneditable installation on the
same host using its executed numerical source, ordered inputs and environment.
Fresh-process reloads and the clean refit establish only their recorded scope.

Reserve an append-only attempt ID before starting each process and durably
record a fit-start immediately before the fit role's first train-derived
statistic or model initialization, whichever comes first. Count a fit-start
even if the process crashes or leaves partial artifacts. Record preflight and
reload failures with zero fit starts. The cap is eight primary starts, one
clean refit and at most one replacement for a documented implementation or
environment fault, **ten fit starts total including failures**. An evaluation-
only replacement consumes the same allowance and may reload an intact artifact
without incrementing fit starts. No additional starts after a successful
planned role. Use a campaign-wide serialized ledger and reconcile incomplete
or orphaned receipts before any new start. Preserve original attempts.

Stop the campaign on any failed mandatory check or interrupted role. A single
documented replacement of that role is eligible only after a diagnosed
implementation/environment cause, relevant public regression checks and
independent review of any executable repair. Resume only if the accepted
contract remains intact and evidence establishes that comparison arithmetic,
pairing, inputs and relevant environment are equivalent to already successful
roles. If that cannot be established, stop for a maintainer decision and retain
partial evidence. A second failure, changed protocol, corrupt provenance or
unexplained reproducibility discrepancy stops the campaign. Poor accuracy,
finite exp underflows with otherwise valid rows, plateau, poor screens and
disagreeing seeds are results and provide no replacement authority.

Verify exact artifact manifest hashes, file sizes, numeric-only loading with
`allow_pickle=False`, names/shapes/dtypes and exact saved-array round-trip.
Compare against each saved primary in the corresponding role. Reload Yhat max
absolute error must be `<=1e-12*max(1,max(abs(Y)))` per split. Clean refit Yhat
uses `1e-10*max(1,max(abs(Y)))`; fitted statistics and all parameters use
`rtol=1e-10, atol=1e-12`. Compare refit epoch losses/terms and reload/refit
metrics at `rtol=1e-8, atol=1e-12` using
`abs(candidate-reference) <= atol + rtol*abs(reference)`. Arm, seed pair, data
split, membership, order digests, status/nulls, counts and selected epoch must
match exactly.
Compare terminal latents and u at `rtol=1e-10, atol=1e-12`. Tighten absolute
tolerance to `1e-24` for trace-bin and trace-species RMS, p99 and max where
reported, retaining `rtol=1e-8`.
Compare per-component exp-zero/subnormal/subfloor masks exactly so loose
absolute allowances cannot conceal changes in those populations. Compare
development-screen decisions after substituting each reloaded or refitted arm
for its original, with the remaining primary reports fixed. A classification
change fails the reproduction gate for that contrast. Report maximum
differences and every gate. Timings and memory are observations, excluded
from numerical equality tests. No cross-platform bit-identity claim.

## Physical evidence and development screens

Use the [3A reconstruction definitions](../pca_reconstruction/PROTOCOL.md#reconstruction-and-constraint-reporting)
on each full split and their applicable strata. Derive physical reports from raw
binary64 decoded Y using the ordered Z/A of the same records. Retain signed bias,
MAE, MSE, RMS and max for native Y and A-weighted component error, with pooled,
equal-history and history-first equal-group reductions. These average the
applicable MSE and then take its square root. Retain all species/history/group
tables privately where they include identifiers, plus the worst five histories
by RMS and by maximum (ties use ascending numeric history ID). Report p50/p90/
p99/max of per-history RMS and of within-group equal-history RMS, with each
history or group contributing once. Report component absolute and
per-state RMS p50/p90/p99/max using linear sample quantiles, A-weighted state
RMS/L1 distributions, and counts and explicit null reasons for empty
populations. Compute `abs(e)/max(Y,1e-12)` for the 3A floored-relative report.
The denominator is report-only. Use the same exact-zero, (0,1e-12),
[1e-12,1e-6), and [1e-6,infinity) reference bins.

For all arms cross-tabulate reference bins `Y=0`, `0<Y<f`, `Y=f`,
`f<Y<1e-12` and `Y>=1e-12` against decoded zero, positive binary64
subnormal, positive normal below f, and `Yhat>=f`. Report counts and native-Y
absolute errors, including RMS and p99 where defined. For the floor encoder
report exact collision counts by species and split (`Y<=f` with zero,
positive below and equality separately), and states affected. Count any
additional `Y>f` values that share the logarithm or standardized coordinate
of the floor by rounding. In A report the same reference populations as a
comparison. For each species with
`0<Y<1e-12`, report count and error RMS on that trace subset. Report zero
leakage and positive reference losses to underflow separately from retained
subfloor positives. Record exact negative and below-minus-`1e-12` counts,
decoded minimum, and any invalid or out-of-range inventories.

Report per-input residuals `Bhat-B`, `Qhat-Q`, and `Yehat-Ye` separately,
with signed/absolute means, RMS, p50/p90/p99/max and residual populations.
Report relative B residual using B, and count undefined Ye before stopping on
a numerical failure. Reuse the 3A T9 bins [0,1), [1,3), [3,5), [5,infinity) GK,
density bins (0,1e6), [1e6,1e8), [1e8,infinity) g/cm³, recorded category and
inside/outside the training component min/max envelope. Use marginal strata.
No filter or weighting in fitting depends on these reports. Report train and
validation separately from optimization loss.

For each validation contrast report individual seed results and deltas
(candidate minus control) for the complete metric set. Percentage deltas
require a positive control metric. Check each of these proposed development
rules on **both seeds**. An undefined primary endpoint cannot pass. For guards
on reference-defined empty populations report the omission and its population.
A missing or invalid prediction cannot make a population empty.

- **B vs A** screens favorably if the same endpoint on both seeds decreases at
  least 10%. The two prespecified endpoints are pooled native-Y RMS on
  `f<Y<1e-12` and the overall history-first equal-group native-Y RMS. The
  other endpoint must satisfy the applicable guard. On each seed the count of
  positive reference components lost to exp underflow must be at most A's.
- **C vs B** screens favorably if history-first equal-group native-Y RMS falls
  at least 10% and pooled A-weighted RMS strictly falls. Report pooled native-Y
  and groupwise A-weighted RMS even if they respond differently. Improvement
  in the objective alone supplies no favorable evidence.
- **D vs C** screens favorably if both pooled p99 absolute B and Q residuals
  fall at least 10%. Ye p99 and max must satisfy the guards. Conflicting isotope
  and inventory effects are reported even where both B and Q improve.

Every applicable guard must pass for a favorable screen. For an improvement
require a strictly positive control metric and candidate
`<=0.90*control` for a 10% decrease. A zero control has no percentage
improvement available. Across all contrasts guard pooled and history-first
equal-group native-Y and A-weighted RMS, plus p99 and max absolute B/Q/Ye:
candidate `<=1.10*control` in each guard. Use the same bound for p99 and max
of state native-Y and A-weighted RMS. Guard every corresponding validation
group's within-group equal-history native-Y RMS with candidate
`<=control+max(0.10*control,1e-5)` in native Y units. Report the maximum
within-group RMS and the worst paired regression, even if group rankings
change. For trace safeguards apply candidate
`<=control+max(0.10*control,2e-12)` to pooled RMS and p99 in each of the
zero, positive below-floor, floor-equality and positive above-floor trace
bins, and to each species' RMS on `0<Y<1e-12` when populated. Report
per-species and per-group extremes even when a guard passes. The two absolute
increments are proposed development judgments. The trace allowance is about
one tenth of the frozen 3B tiny-bin RMS and the group allowance is of order
one tenth of rank-16 PCA's overall equal-group RMS
([3A](../../docs/reports/2026-11-30-phase3a.md),
[3B](../../docs/reports/2026-12-03-phase3b.md)). Neither increment is a physical
tolerance. Report exact paired values, margins and which rules passed.

An adverse guard identifies a regression or tradeoff even with a primary
gain. Opposing seed directions, one-seed improvements, competing metrics,
or incomplete pairs leave the intended benefit inconclusive. A consistent
failure to improve the intended endpoint counts against the tested change at
the proposed settings. Rank the evidence contrast by contrast and preserve
per-seed and worst-group counterexamples. The screens do not select a
checkpoint, authorize further fits, qualify reconstruction, or establish
reduced dynamics, astrophysical generalization or solver speedup.

## Evidence and dependency-ordered plan

1. **Authorized now.** Draft and self-review this protocol from verified main.
   Push one draft PR for #60. Verify head/base and required `fast-checks` and
   obtain read-only fresh-context Sol High review of the complete exact pushed
   candidate. Preserve findings and dispositions in the PR. Obtain focused
   independent verification of substantive repairs.
2. **Maintainer decision D-046.** Recommend all four proposed arms and the
   finite binary64 policy, proposed floor/loss weights/margins and cap, with
   the exact reviewed protocol digest and explicit snapshot-use and
   representation-only exception. Alternatives are revision of named choices
   (including a separately reviewed A/B-only scope) or deferral. Record the
   decision in the register and link the issue receipt before private work.
3. **After approval, prepare and review the executable.** Use a separate
   follow-up module and campaign runner. Reuse the checked loader, exact
   contract and 3A reporting helpers where their semantics match, and use
   the guarded 3B affine/tanh topology and artifact conventions. The frozen
   3B fit loop, signed inverse, checkpoint and projection do not implement this
   campaign. Keep prior result files and tools stable. Use a separate ignored
   campaign root on the authorized local host, with guarded new paths,
   exclusive attempt creation and exact accepted protocol, source, installed
   module, lock, config and data identities. Use public tests for formulas,
   precision, no-validation dependence of fitted statistics or weights,
   paired initialization and batch order, fixed epoch, no-fit reload, refusal
   of wrong role/order/digest or tampered/path-escape artifacts, partial
   attempt accounting and a synthetic end-to-end mini-campaign. Verify
   synthetic reference values independently, including group reductions.
   Use locked noneditable installation, Ruff lint/format and the public suite.
   Complete self-review, exact pushed pre-fit review and required checks
   before opening a private input or running an approved fit.
4. **After pre-fit checks, execute only the accepted campaign.** Preserve the
   private ordered contract, attempt ledger, parameters and preprocessing
   arrays, traces, latents/reconstructed arrays, detailed diagnostics,
   manifests and reproduction receipts on the authorized host. Record
   parameters, artifact sizes, total elapsed time, peak process RSS in bytes,
   checked load, statistics/transforms, optimization, evaluation/reporting,
   persistence, fresh reload and refit times, including failures. Measure
   transform+encode and decode+exp separately using three repetitions per split,
   batches of 256 in fixed order on the same CPU/threads, after one untimed
   warm-up of each path. Report samples and medians. Include setup and all
   guarded paths in campaign elapsed time and report scope of the timed
   kernels. Publish sanitized aggregates, hash/size and attempt receipts,
   results, an artifact card and verification guide. Private paths, access
   config, record/history/group identities, row-level reports, species
   arrays per snapshot, weights and latents stay local.
5. **Before integration.** Self-review and obtain fresh read-only independent
   review of the exact final pushed head/base. Resolve consequential findings,
   verify substantive repairs and required current `fast-checks`, and give
   the maintainer scientific interpretation and the merge decision. After a
   human merge, verify the reviewed and merged trees and merged required
   checks, and link the receipt before issue closeout. Negative or inconclusive
   results are deliverable evidence.
