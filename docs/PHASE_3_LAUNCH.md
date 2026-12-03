# Phase 3 — Bounded reconstruction and reduced-dynamics increments

**Accepted planning sequence, 2026-11-30; planning issue [#52](https://github.com/jaharris87/crucible-astro/issues/52).**
[PR #53](https://github.com/jaharris87/crucible-astro/pull/53) merged at
`853a0075ba6070844711bf4784401403ad736ead`; the [planning closeout](https://github.com/jaharris87/crucible-astro/issues/52#issuecomment-7289487307)
records acceptance and merged verification. Current 3A preparation is [#54](https://github.com/jaharris87/crucible-astro/issues/54),
with its [concrete protocol](../experiments/pca_reconstruction/PROTOCOL.md) with
[independent protocol review/repairs passed](https://github.com/jaharris87/crucible-astro/issues/54#issuecomment-7289787816).
Experiment/data-use/dependency [D-044 is accepted](https://github.com/jaharris87/crucible-astro/issues/54#issuecomment-7289825196);
execute only that bounded protocol. Its original proposal heading remains frozen evidence.
The maintainer requested this breakdown, following [D-043](https://github.com/jaharris87/crucible-astro/issues/44#issuecomment-7289196492):
pause 2D incomplete and prepare PCA/AE reconstruction next. This document divides
existing [Phase 3](ROADMAP.md#phase-3--initial-reduced-dynamics-and-trajectory-validation)
/ S05; it grants no fitting, producer execution, final-test access or merge
authority. It does not replace the [Phase 2 sequence](PHASE_2_LAUNCH.md).

The accepted planning sequence is **3A PCA diagnostic → 3B AE reconstruction → 3C reduced
RHS → 3D development rollouts → 3E frozen assessment**. PCA is a representation
diagnostic for the initial nonlinear method, not a second reduced-dynamics method
or a Phase 4 tournament. Dimensions, transforms and model configurations remain
open under D-006 until concrete experiment acceptance.

## Execution and goal boundaries

Invoke one subphase at a time, with one governing issue, one persistent goal and
normally one coherent implementation PR. Create its issue/goal when invoking it;
do not create five speculative execution goals now. Each goal includes its small
protocol, implementation, bounded experiment, report/guide, exact-candidate
independent review, human acceptance/merge and merged-result verification. Use
the existing [workflow](process/WORKFLOW.md), not another status system. Keep
actual state and the next decision in progress/handoff; link detailed evidence.

Before fitting or physical execution, accept the concrete cases/data use,
transforms, configuration, metrics/thresholds, execution/retry scope and stopping
rules. Routine implementation and accepted runs then proceed without per-command
questions. Review consequential protocol choices once, then review the actual
implementation candidate; do not repeat completed broad audits. Preserve failed
attempts. Any changed scientific contract or additional execution needs a concrete
decision, rather than an open-ended repair campaign.

A reproducible negative result may complete a diagnostic increment when that is
its accepted claim and the human accepts the interpretation. Broken reproduction,
missing required evidence or a failed mandatory criterion cannot be called a
pass. Stop with the exact gap; never tune indefinitely to manufacture success.

**3A dependency exception accepted under D-044:** snapshot reconstruction needs no new native
trajectory. A 3A execution decision can explicitly allow this representation-only
part of S05 ahead of unfinished 2D/2E. Later 3B/3C invocations must state their own
permitted dependency boundary. The original planning request granted no such exception; the separate
[D-044 acceptance](https://github.com/jaharris87/crucible-astro/issues/54#issuecomment-7289825196)
now grants only this bounded 3A snapshot use. Default 3D/3E dependencies remain accepted, integrated 2D references and
2E baseline evidence; any narrower alternative needs an explicit scope decision.
Do not resume the paused 2D goal to implement Phase 3.

## 3A — PCA reconstruction diagnostic

**Question:** how much snapshot information can a fixed linear representation
retain, and where does it lose abundance structure?

**Scope:** use the existing qualified training/validation snapshots and grouped
memberships. Fit preprocessing and one PCA basis on training states only; evaluate
a small predeclared rank list without architecture search. Specify physical Y
units, centering/scaling, zeros, inverse map and rank-selection rule before fitting.
Keep validation for the declared diagnostic/selection; final-test outcomes stay
sealed. Do not reinterpret the 2B scalers or overwrite any accepted artifact.

**Deliver/exit:** a saved transform/basis, fresh-process reconstruction reproduction,
rank/error curve, native-Y per-species and history/group summaries, tails/worst
cases, inventory/Ye/negativity diagnostics and measured fit/encode/decode costs.
Separate optimization-space and physical-space errors. Declare any A weighting,
relative/log floors and denominators; D-024 rate profiles are not reconstruction
thresholds. Negative PCA abundances are visible limitations, not silently clipped
or normalized. Meaningful synthetic inverse, rank and train-only-fit checks pass.
The report supports a concrete recommendation for 3B, not a closure or accuracy
claim for dynamics.

**Not included:** AE fitting, RHS targets/learning, new producer calls or integration.

**Persistent goal:** “Complete Phase 3A: establish and reproduce the accepted
train-only PCA reconstruction diagnostic on permitted snapshots, report its rank,
physical-abundance and constraint limitations, integrate the reviewed result with
human acceptance, and stop before AE fitting.”

## 3B — One autoencoder reconstruction model

**Depends on:** integrated 3A evidence and an accepted bounded nonlinear experiment.
The PCA diagnostic need not meet an invented reconstruction-quality threshold
before an AE can be investigated.

**Scope:** one chosen encoder/decoder design with a declared bottleneck dimension,
training objective, seed/repeat policy, optimizer and stopping/retry rules. Any
limited tuning allowance is explicit before fitting. Scaling and possible log(Y)
coordinates require an explicit zero/floor, inverse and domain policy; log inputs
are not adopted automatically. Prefer a composition-only representation initially;
condition-dependent alternatives must account for the extra derivative inputs.
Temperature/density may later condition kinetics without being encoded state.
The frozen 162→64→64→160 MLP has hidden layers, not this reduced state.

**Deliver/exit:** pinned encoder/decoder and fitted transforms, model card, executable
reconstruction guide, reproducible train/validation results and the same physical
diagnostics as 3A. Record all fits/failures and costs. Public tests exercise nonlinear
maps, inverse/domain failures and persistence without private-data CI. Freeze the
chosen representation and state whether its reconstruction supports proceeding;
an accepted negative outcome authorizes no automatic redesign or extra fits.

**Not included:** latent RHS fitting, reconstructed-state native evaluations,
rollouts, broad AE/PCA model-family selection or final-test evaluation.

**Persistent goal:** “Complete Phase 3B: fit and reproduce one explicitly accepted
autoencoder reconstruction experiment, freeze its representation and limitations,
integrate the reviewed result with human acceptance, and stop before reduced-RHS
learning.”

## 3C — Consistent reduced RHS and pointwise learning

**Depends on:** an integrated, frozen representation accepted for this experiment;
qualified compatible instantaneous RHS labels and a concrete fitting protocol.
Resolve source identity before fitting: existing D-019 labels and D-039's distinct
trajectory RHS must not silently become the same target. A reduced-RHS experiment
may be explicitly limited to D-019 pointwise emulation; that would not clear 3D.

**Scope:** implement the correct derivative map and train one vector kinetics
source with the representation frozen. For a composition-only composed map
z=G(Y), its target is J_G(Y) f(Y,c). A conditioned/time-dependent map requires
the additional condition/time terms in [DESIGN](science/DESIGN.md#representation-and-derivative-consistency).
Differentiate preprocessing correctly; scaling a target for optimization does not
make it a coordinate derivative. Check supplied derivatives with independent
analytic maps and bounded finite-difference sweeps before using them.

**Deliver/exit:** separate reconstruction error, representation/tangent residual
J_D(G(Y)) J_G(Y) f(Y,c) − f(Y,c), and learned reduced-RHS error
g_hat(G(Y),c) − J_G(Y) f(Y,c), with decoded physical-rate diagnostics. These are
diagnostics at saved Y, not evaluations of f at reconstructed states. Report
conditioning/aliasing indications without claiming closed dynamics from pointwise
fit. Save/reload and fresh-process predictions reproduce; loss, units, coverage,
failure accounting and costs are explicit. Reuse the small checked boundaries
where needed; no unused learned Jacobian framework.

**Not included:** native evaluations, reference regeneration, changing the frozen
representation, learned integration or a second kinetics source. Any actual new
physical evaluation requires its separately accepted concrete producer scope.

**Persistent goal:** “Complete Phase 3C: verify the accepted representation's
derivative map, fit and reproduce one frozen-representation reduced RHS on the
named compatible pointwise benchmark, separate all error sources, integrate the
reviewed result with human acceptance, and stop before learned rollouts.”

## 3D — Development trajectory demonstration

**Depends on:** integrated 3C, an accepted frozen model and numerical rollout
protocol, and compatible qualified native trajectories. Under the default order,
2D/2E must be integrated. The failed/deferred 2D campaign does not satisfy this.

**Scope:** a small fixed development/validation case set, declared initial encode,
forcing/interpolation, solver/precision/Jacobian policy, horizon/output grid and
domain/failure rules. Run the frozen reduced dynamics and decode physical Y.
Separate initial reconstruction, tangent/closure, learned-RHS and accumulated
trajectory errors where the evidence permits; do not assume they add linearly.
Test closure/history and numerical sensitivity on these declared cases. Count
incomplete horizons, negatives, domain exits, transitions and solver failures;
add no hidden clipping, normalization, fallback or memory state.

**Deliver/exit:** reproducible full attempted-case accounting, abundance/Ye and
established inventory diagnostics, measured solver work and end-to-end cost,
and a human go/no-go decision on a frozen 3E protocol. A negative rollout result
can inform that decision; it is not accurate evolution or a speedup. Existing
references are reused only within their accepted meaning. No solver benchmark
matrix, extra reference campaign or final-test outcome is included.

**Persistent goal:** “Complete Phase 3D: assess the frozen reduced model on the
accepted development forced IVPs with compatible references, reproduce all
trajectory/failure and numerical-sensitivity results, integrate the reviewed
evidence with human acceptance, and stop before final-test evaluation.”

## 3E — Frozen held-out assessment and Phase 3 decision

**Depends on:** integrated development evidence, accepted scientific thresholds
and comparison scope, and explicit final-test release for the frozen artifacts
and protocol. Use the existing grouped memberships; no new split or test-driven
retuning. Any held-out native reference generation needs its own concrete accepted
producer authority and convergence evidence before model comparison.

**Scope/deliver:** run the locked reconstruction, RHS and rollout assessment,
including the identity/full-state control where qualified, all failures, uncertainty
appropriate to histories/groups, per-component/worst-case and declared aggregate
observables, fresh-process reproduction and total cost. Compare speed only at
matched accepted accuracy, horizons and outputs; include solver and transform
overhead and unsuccessful attempts. If no model attains the required accuracy,
report no matched-accuracy speedup. Do not retrain the accepted negative 2B baseline.

**Exit:** human retain/revise/reject decision for the one reduced method, reviewed
report/cards/guide, accepted merge and passing merged checks. Energy readouts and
transition/regime coverage require their own qualified contracts: unavailable
energy is an explicit missing part of the original Phase 3 exit, not a fabricated
zero or a silently dropped deliverable. Either satisfy that parent exit or obtain
an explicit narrower phase-scope decision; an abundance-only report cannot by
itself close the original Phase 3. CCSN results alone do not satisfy r-process NS3.
Stop before Phase 4, production coupling, data/model release or active learning.

**Persistent goal:** “Complete Phase 3E: execute and reproduce the accepted frozen
held-out reduced-model assessment after explicit release, report accuracy,
failures, observables, costs and all remaining scientific limits, obtain the
human Phase 3 decision and approved integration, and stop before Phase 4.”

## Next bounded action

The subdivision is accepted/integrated through PR #53. D-044 accepted the concrete
3A experiment and snapshot exception. The [reproduced diagnostic](reports/2026-11-30-phase3a.md)
now needs exact-candidate implementation review, human interpretation/merge and
merged verification. Do not start the next subphase automatically. Ground its transform/loss choices in
the actual Qiosk implementation, relevant original Zhang papers from the distinct
author groups, and the native abundance conventions via the ignored reference
locator and [evidence guidance](science/EVIDENCE.md#optional-local-reference-discovery).
This high-level subdivision selects no log offset, numerical threshold, PCA rank,
AE width or training campaign. Keep 2D paused and milestone #3 open.
