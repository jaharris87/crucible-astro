# CRUCIBLE handoff

**Current 3B work, 2026-12-03:** [3A final closeout](https://github.com/jaharris87/crucible-astro/issues/54#issuecomment-7385190857) records PR #55 integrated at `c4661e2c04d1d1d2c7e8e809ae5d7fd66dbb01a8`, passing merged checks and closure; it supersedes the pre-merge 3A status below. [3B #56](https://github.com/jaharris87/crucible-astro/issues/56), [draft PR #57](https://github.com/jaharris87/crucible-astro/pull/57), and one 3B goal are active. [D-045](https://github.com/jaharris87/crucible-astro/issues/56#issuecomment-7385509405) accepts the independently reviewed [protocol](../experiments/ae_reconstruction/PROTOCOL.md), state use and representation-only dependency exception. Implementation and public tests precede the bounded private campaign; no 3B fit or result has yet been recorded. D-043 still pauses 2D; final test remains sealed. Stop before reduced RHS or any producer call, integration or rollout.

The in-progress implementation includes the transform, network, selection,
numeric persistence, 3A-based reporting and a guarded campaign runner. Public
fixtures exercise a synthetic primary, reload and clean refit; the retained local
3A access configuration also passed checked train/validation identity and count
inspection without fitting. The [implementation plan](superpowers/plans/2026-12-03-phase3b-ae.md)
tracks remaining work. The runner and evidence still need pre-fit self-review,
final public verification and a pinned clean source before any private fit. No
private fit or AE result has yet been recorded.

Updated **2026-12-03**. Phase 1, the documentation migration and **2A–2C are
complete**. The maintainer explicitly [accepted final 2C closeout](https://github.com/jaharris87/crucible-astro/issues/43#issuecomment-7047751430)
after all audit repairs and merged-result checks. [Milestone #3](https://github.com/jaharris87/crucible-astro/milestone/3)
remains open; [the single Phase 2 sequence](PHASE_2_LAUNCH.md) owns dependencies.
**Phase 3A resumed on 2026-12-03.** Governing [#54](https://github.com/jaharris87/crucible-astro/issues/54)
and [PR #55](https://github.com/jaharris87/crucible-astro/pull/55) remain open.
[D-044](https://github.com/jaharris87/crucible-astro/issues/54#issuecomment-7289825196)
accepts the exact protocol, state use and representation-only dependency exception.
The 3A-only native goal is active.

The [original independent review](https://github.com/jaharris87/crucible-astro/pull/55#issuecomment-7290384793)
identified three P2 findings at `1d4036ab91d625d569f0651d845e431a2b560353`.
Repair source `2a283e07cd97944b0a1d8533d8505e6dc880a005` adds the missing
per-state A-weighted RMS distribution, includes JSON serialization and saving
in the persistence timer, and requires a reference before reproduction work. The follow-up guard also
rejects an empty reference argument.
The [supplement](../experiments/pca_reconstruction/supplement.json) covers all
16 split/rank combinations from the checked snapshots and retained arrays.
Original persistence fields measure only the NPZ stage. The supplement gives
separately measured JSON save costs. Retained run manifests and public aggregates
are preserved. The installed suite passed 683 tests. The exact candidate's
focused review and checks are recorded on PR #55.

The [3A report](reports/2026-11-30-phase3a.md), [artifact card](model-cards/pca_reconstruction_v0_1.md),
[guide](../experiments/pca_reconstruction/README.md) and [public aggregates](../experiments/pca_reconstruction/results.json)
retain all ranks and source/artifact/check identities. Fit source is `a74d5a9`;
recovery/reproduction/check source is `d60ca8f`. The variance heuristic recommends
rank 16 (0.9998574263 training variance); validation RMS is 1.02469e-4 native Y,
with substantial rare-species errors and 198,695 components below -1e-12.
No physically adequate reduced state or kinetics/trajectory result is claimed.

Three fit invocations completed: original primary, clean locked refit and leakage
probe. One post-evaluation hardware-query environment failure is retained; its
[single retry](https://github.com/jaharris87/crucible-astro/issues/54#issuecomment-7290111558)
reused the saved basis without refitting. No retry allowance remains. Original
failed-process stage timings/RSS are unavailable; total wall cost, exception and
all partial outputs are retained. Reload/clean reproduction have zero projector,
reconstruction and numerical-report differences at every declared rank. The
basis NPZ remains `eba5260d575f765fe0669a9736b2074a56459a34bc3e6b8ed1926ea3439271fc`.
Private access/attempts remain ignored under `.local/phase3a/`; accepted inputs,
overlay/memberships and frozen 2B artifacts are unchanged. No test-role arrays or
outcomes, AE, RHS, producer or integration calls were used.

After focused repair review and required checks, obtain the concrete human
interpretation and merge decision. After merge, verify
installed synthetic checks, source/artifact identities and checked basis loading;
do not launch another private fit/reconstruction campaign under spent authority.
3A is not complete before human acceptance/merge and merged verification.
The maintainer suggested log-space reconstruction; the report makes zero handling,
inversion and native-Y reporting explicit choices for the next proposal. No
preprocessing change or additional fit is inferred from that suggestion.

2D remains **paused incomplete** under [D-043](https://github.com/jaharris87/crucible-astro/issues/44#issuecomment-7289196492).
Its validation contraction failed; job62300558 is terminal CANCELLED; no trajectory
reference set is qualified. Preserve #44 / draft PR #51 at `2a0d709` / milestone #3
open. No unmerged 2D implementation is imported. Do not resume its native goal or
start 3B, reduced RHS, producer execution, rollouts, final-test release or 2E.

## Verified integrated state

The original 2C implementation was independently reviewed and merged through
[PR #48](https://github.com/jaharris87/crucible-astro/pull/48) at
**`505d5562040ec7733ec7903c7123f86921653186`**. Its merged tree equals the reviewed
tree; locked noneditable 611-test suite, CI, synthetic reload and private callable
checks passed in the [merged receipt](https://github.com/jaharris87/crucible-astro/issues/43#issuecomment-7045039634).
The scheduled fresh-context read-only Sol High merged 2A–2C audit also passed,
with its original scope/limits preserved in the [audit receipt](https://github.com/jaharris87/crucible-astro/issues/43#issuecomment-7045144994).
Those passing checks did not cover every defect subsequently demonstrated.

Earlier settled receipts: [Phase 1](https://github.com/jaharris87/crucible-astro/issues/15#issuecomment-7014392482),
[migration](https://github.com/jaharris87/crucible-astro/issues/39#issuecomment-7019298012),
[2A](https://github.com/jaharris87/crucible-astro/issues/41#issuecomment-7020463315),
[2B](https://github.com/jaharris87/crucible-astro/issues/42#issuecomment-7043899683).
The [2B model card](model-cards/genesis_modelcard_full_state_mlp_v0_1.md),
[dated report](reports/2026-11-20-phase2b.md) and [guide](../experiments/mlp_baseline/README.md)
retain the frozen negative digital-fidelity baseline. Zero whole-vector attainment
and unbounded binary64 relative RMS/max are accepted results, not repair authority.

## Accepted audit reconciliation and next boundary

The maintainer requested assessment of Codex, Claude and Gemini audits of
`505d556`. The [consolidated dispositions](reports/2026-11-20-phase2c-audit-assessment.md)
preserve attribution, reproduced defects, qualified scientific claims and bounded
deferrals. Original reports/proposals/checkouts remain unchanged.

[Repair PR #49](https://github.com/jaharris87/crucible-astro/pull/49) merged at
**`eaa94463475e068c303b32f6a307f6f53ea5cc4e`** under D-034 after a fresh separate
Sol High exact-candidate review and required CI. The merged tree equals the
reviewed tree. Actual merged locked noneditable suite and Linux CI each pass
**651 tests, zero skips**. All eight synthetic attempts pass with all 80 arrays
bitwise unchanged; all 20,879 permitted callbacks, fresh reload/compare, original
scoring provenance and preservation checks pass. The [merged receipt](https://github.com/jaharris87/crucible-astro/issues/43#issuecomment-7047719265)
records exact checks/limits; the [final maintainer acceptance](https://github.com/jaharris87/crucible-astro/issues/43#issuecomment-7047751430)
supplies the last reserved decision. No further broad 2A–2C audit is scheduled.

Close issue #43 and the existing native 2C goal through that accepted receipt;
keep milestone #3 open. Draft the Phase 2D launch prompt using #44 and the existing
sequence, without starting its work or creating a 2D goal. Its concrete real
trajectory/forcing/reference protocol and producer execution still require
separate acceptance. D-034's delegation does not carry into 2D.

Deferred compatibility/scorer/callback/loading/nonlinear verification proposals
retain their triggers in the assessment; they are not blanket prerequisites or
approved redesigns. Preserve the frozen negative baseline and sealed final test.

## Evidence and reproduction boundaries

D-033 accepted the [reviewed protocol](https://github.com/jaharris87/crucible-astro/issues/43#issuecomment-7044376981),
SHA256 `35bddc1edbffc1a60a86a863e161417aca0543a9d4754a94d3b18e2cb91fc6b2`.
The accepted campaign executed at `f3a12a7`: six positive integrations and both
expected negative attempts passed constraints/refinement and fresh reproduction.
All 20,879 permitted frozen callbacks passed saved-batch/one-row identity and the
declared singleton/batch allowance. The [dated 2C report](reports/2026-11-20-phase2c.md),
[aggregates](../experiments/integration/results.json) and
[public synthetic artifacts](../experiments/integration/artifacts/manifest.json)
retain those original source bindings. Repair regression evidence is separate.

Private records, original model/scalers/predictions and run evidence remain local.
The model NPZ SHA256 remains
`4d048163a5bd4d256ad7e6ed90be15a48321587525ab94e33ae253bb6cfdd793`.
An old external development checkout containing the scoring configuration was
removed after original merged checks. The current private resolver now overrides
that digest to the identical committed bytes; the original overlay and 2B access
file were preserved. See the [loading guide](science/data/LOADING.md).

The [Qiosk/original Zhang-paper trace](../experiments/integration/GROUNDING.md)
continues to ground the separation of source learning, representation and
integration. Analytic wrapper verification supplies no nuclear rollout claim.
Preserve physical ordered 160 Y, T9/rho, composition-derived Ye and signed Y/s;
no fitting, projection, real MLP integration or final-test model use.

## Scientific and execution boundary

D-025 qualifies `ccsn-primary-native-rhs-pointwise` 0.1.0: **24,314 states /
380 histories / 94 operational groups**, with **17,659 / 3,220 / 3,435**
train/validation/test states. Full ordered 160-species molar Y, recorded T9/rho,
and native Ye=Q/B define the pinned D-019 instantaneous RHS. D-024 headline
metrics and the explicitly accepted D-026 successor scorer remain distinct from
the unchanged original qualification/scorer bindings.

[The qualified card](data-cards/genesis_datacard_ccsn_native_pointwise_qualified_v0_1.md)
and [finite contract](science/benchmark/NATIVE_RHS.md) own purpose/limitations.
Qualification covers finite within-parent numerical emulation; physical application,
heating/energy and rollout accuracy remain unqualified. One parent, operational
grouping, residual correlation and component-support gaps limit inference.
Dataset redistribution rights remain unresolved. Original HDF5 quarantine masks
remain false; permitted use resolves through the separate overlay.

D-017/D-020/D-023 producer authority is exhausted. No new producer build/run,
RHS/NSE/Jacobian/trajectory call, raw/reference modification, bulk conversion,
paid service, release or deployment is authorized. 2D requires its concrete
scientific/reference execution decision; 2E requires frozen-protocol final-test
release. No reduced modeling, model-family search or Phase 3 follows this authority.
