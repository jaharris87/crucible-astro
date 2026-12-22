# CRUCIBLE handoff

**D-051 reproduced, 2026-12-08.** [Issue #68](https://github.com/jaharris87/crucible-astro/issues/68)
and [PR #69](https://github.com/jaharris87/crucible-astro/pull/69) track the
[four-arm rate-informed rank-32 diagnostic](reports/2026-12-08-phase3c-rate-informed-basis.md).
One primary with one fit and one fresh-process verification with zero fits
completed at `2b1a083a2e019bf05122344fdb358b75dcc4cb69`. Deterministic files
and array fingerprints matched. D missed the snapshot, physical, rate and
neighbor screens. The [execution record](../experiments/rate_informed_basis/execution.json)
binds the retained private artifacts and both spent attempts. The next decision
is human interpretation and merge of the exact evidence candidate after its
review and checks. Keep final test sealed and 2D paused.

**D-049 closed, 2026-12-08.** [Issue #64](https://github.com/jaharris87/crucible-astro/issues/64)
tracks [D-049](DECISIONS.md#decision-d-049--frozen-rate-direction-diagnostic) and
[PR #65](https://github.com/jaharris87/crucible-astro/pull/65). The [report](reports/2026-12-07-phase3c-rate-directions.md)
records one primary, one exact fresh-process recomputation and zero fits. Neither
PCA16 nor AE16 advances under the frozen physical, rate and neighbor screens. PCA32
remains the development reference. The
[final integration receipt](https://github.com/jaharris87/crucible-astro/issues/64#issuecomment-7520690898)
records human acceptance, merge and passing merged checks at `c1f0d256844b4e289f099b40f120e46bba8b8f73`.

**PCA transform follow-up, 2026-12-07.** [Issue #62](https://github.com/jaharris87/crucible-astro/issues/62)
governs [D-047](DECISIONS.md#decision-d-047-three-pca-abundance-transforms) and
[D-048](DECISIONS.md#decision-d-048-abundance-weighted-offset-log-extension).
The [three-transform comparison](reports/2026-12-07-pca-transforms.md) and the
[abundance-weighted extension](reports/2026-12-07-abundance-weighted-log-reconstruction.md)
completed with three and two fits respectively. Each fresh-process reload used
zero fits and matched all fingerprints. Weighting improved the offset-log
bulk result, while rank-32 native-Y PCA retained lower bulk errors.
[PR #63](https://github.com/jaharris87/crucible-astro/pull/63) tracks exact-result
review, human interpretation and merge, and post-merge verification. No new
fit remains authorized. Final test stays sealed and 2D stays paused.

**Composition follow-up, 2026-12-04.** [Issue #60](https://github.com/jaharris87/crucible-astro/issues/60)
governs the [paired snapshot comparison](../experiments/composition_reconstruction/PROTOCOL.md)
from the [integrated survey](https://github.com/jaharris87/crucible-astro/pull/59#issuecomment-7413920127).
D-046's bounded campaign stopped after an interrupted B2 fit and a pre-fit
replacement failure. The [partial report](reports/2026-12-04-composition-reconstruction.md)
records five completed fits and reloads, six counted starts and three
inconclusive two-seed screens. [PR #61](https://github.com/jaharris87/crucible-astro/pull/61)
merged at `f8ac9ea110022ce78c85e0d33f302fc5f02d1e25` and
[#60 closed after merged verification](https://github.com/jaharris87/crucible-astro/issues/60#issuecomment-7502956113).
[PR #57](https://github.com/jaharris87/crucible-astro/pull/57)
has merged since the 3B record below. Its closeout remains in #56.

Updated **2026-12-03**. Phase 1, the documentation migration and 2A–2C are complete.
[3A final closeout](https://github.com/jaharris87/crucible-astro/issues/54#issuecomment-7385190857)
records PR #55 integrated at `c4661e2c04d1d1d2c7e8e809ae5d7fd66dbb01a8`,
passing merged checks and closure. It supersedes pre-merge status in the historical
3A report and card. The frozen PCA, its supplement and the 2B evidence remain unchanged.

**Current 3B:** [issue #56](https://github.com/jaharris87/crucible-astro/issues/56),
[draft PR #57](https://github.com/jaharris87/crucible-astro/pull/57) and one
3B persistent goal remain active. [D-045](https://github.com/jaharris87/crucible-astro/issues/56#issuecomment-7385509405)
accepted the independently reviewed [protocol](../experiments/ae_reconstruction/PROTOCOL.md),
purpose-specific train/validation state use and representation-only exception.
The [report](reports/2026-12-03-phase3b.md), [artifact card](model-cards/ae_reconstruction_v0_1.md),
[guide](../experiments/ae_reconstruction/README.md) and
[aggregates](../experiments/ae_reconstruction/results.json) describe the reproduced
result and its substantial limitations. Source `874e6212d0a2e694d03a6a1f5b00b9b7d8f42475`
executed one primary and one clean refit; fresh-process reload used no fit. All
roles passed with zero recorded parameter, reconstruction, trace and metric
differences. There were no failures or retries. The private representation NPZ
SHA256 is `7d4484fb18ba16f389bbdd4caf82e63a7cdb2191ded268af4d2972be0ed31a1d`.
The retained arrays, histories, model and local access configuration remain private.

The AE validation pooled native-Y RMS is 1.93686e−3; every state has a negative
decoded component and maximum |ΔB| is 1.72553. Matched rank-16 PCA has substantially
smaller native-Y RMS but worse zero/tiny-component absolute errors. Architectures
and objectives differ. These results do not establish physical adequacy or closed
reduced dynamics. The [independent review](https://github.com/jaharris87/crucible-astro/pull/57#issuecomment-7396611997)
found an unchecked hidden-affine overflow path in the executed source; the
candidate repair and [bounded impact analysis](../experiments/ae_reconstruction/FINITE_BOUNDS.md)
need focused verification. Required checks and the maintainer's interpretation
and merge decision remain. After an actual human merge, perform merged-result
checks before closing the goal or issue. Do not refit the spent roles.

2D remains **paused incomplete** under [D-043](https://github.com/jaharris87/crucible-astro/issues/44#issuecomment-7289196492):
its validation contraction failed and no trajectory references were qualified.
Keep #44, draft PR #51 and milestone #3 open. Final test remains sealed; no
reduced-RHS learning, native producer call, integration, rollout or release
is authorized by this task.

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

That receipt closed issue #43 and its 2C goal; milestone #3 remains open. The
subsequent 2D work was paused incomplete under D-043 as described above. D-034's
delegation does not carry into 2D or Phase 3.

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
Preserve physical ordered 160 Y, T9/rho, composition-derived Ye and signed Y/s.
The completed D-045 experiment includes only the declared diagnostic projection;
no additional fitting, real MLP integration or final-test model use follows.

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
release. D-025 itself grants no reduced-modeling, model-family search or Phase 3
execution authority; D-045 separately authorized only the completed 3B campaign.
