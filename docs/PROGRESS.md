# CRUCIBLE progress

**D-051 reproduced negative, 2026-12-08.** [Issue #68](https://github.com/jaharris87/crucible-astro/issues/68)
and [PR #69](https://github.com/jaharris87/crucible-astro/pull/69) track the
[rate-informed rank-32 diagnostic](reports/2026-12-08-phase3c-rate-informed-basis.md).
The affine rate-informed arm improved aggregate signed-rate metrics. The
baryon-constrained rate-informed arm missed all four frozen screens. One fit
and one zero-fit verification completed with matching fingerprints. Both
starts are spent. Human interpretation and merge of the evidence remain.
The final test stays sealed and 2D stays paused.

**D-049 closed, 2026-12-08.** [Issue #64](https://github.com/jaharris87/crucible-astro/issues/64)
tracks [D-049](DECISIONS.md#decision-d-049--frozen-rate-direction-diagnostic) and
[PR #65](https://github.com/jaharris87/crucible-astro/pull/65). The [report](reports/2026-12-07-phase3c-rate-directions.md)
records one primary, one exact fresh-process recomputation and zero fits. Neither
PCA16 nor AE16 advances under the frozen physical, rate and neighbor screens. PCA32
remains the development reference. The
[final receipt](https://github.com/jaharris87/crucible-astro/issues/64#issuecomment-7520690898)
records human acceptance, merge and passing merged checks.

**PCA transform follow-up, 2026-12-07.** [Issue #62](https://github.com/jaharris87/crucible-astro/issues/62)
and [PR #63](https://github.com/jaharris87/crucible-astro/pull/63) track
[D-047](DECISIONS.md#decision-d-047-three-pca-abundance-transforms) and
[D-048](DECISIONS.md#decision-d-048-abundance-weighted-offset-log-extension).
All five planned fits completed and both fresh-process reloads matched without
fitting. The [transforms](reports/2026-12-07-pca-transforms.md) and
[weighted fit](reports/2026-12-07-abundance-weighted-log-reconstruction.md)
show the bulk/trace tradeoff. Native-Y rank 32 remains the recommended bulk
development reference. Human interpretation, merge and merged verification remain.

**Composition follow-up, 2026-12-04.** [Issue #60](https://github.com/jaharris87/crucible-astro/issues/60)
tracks the [paired reconstruction protocol](../experiments/composition_reconstruction/PROTOCOL.md)
accepted under [D-046](DECISIONS.md#decision-d-046-controlled-composition-reconstruction-campaign).
The campaign stopped with [partial evidence](reports/2026-12-04-composition-reconstruction.md).
Five fits and their reloads passed. The incomplete second seed and clean-refit
roles leave all prespecified screens inconclusive. [PR #61](https://github.com/jaharris87/crucible-astro/pull/61)
merged and [#60 closed](https://github.com/jaharris87/crucible-astro/issues/60#issuecomment-7502956113).
The [survey](https://github.com/jaharris87/crucible-astro/pull/59#issuecomment-7413920127)
is integrated. The 3B status below is the pre-merge record for [PR #57](https://github.com/jaharris87/crucible-astro/pull/57),
whose separate closeout is tracked in #56.

**Current 3B work, 2026-12-03:** [3A closeout](https://github.com/jaharris87/crucible-astro/issues/54#issuecomment-7385190857) confirms merged PR #55 at `c4661e2c04d1d1d2c7e8e809ae5d7fd66dbb01a8`. [3B #56](https://github.com/jaharris87/crucible-astro/issues/56) has an independently reviewed [AE protocol](../experiments/ae_reconstruction/PROTOCOL.md) accepted with its data use and dependency exception in [D-045](https://github.com/jaharris87/crucible-astro/issues/56#issuecomment-7385509405). The [AE campaign](reports/2026-12-03-phase3b.md) completed and reproduced with two fits and no retry; a review finding has a candidate repair awaiting focused verification. Human interpretation/merge and merged verification remain. 2D remains paused and final test sealed.

Updated **2026-12-03**. Phase 1, the documentation migration, **2A–2C are complete**:
[Phase 1 receipt](https://github.com/jaharris87/crucible-astro/issues/15#issuecomment-7014392482),
[migration receipt](https://github.com/jaharris87/crucible-astro/issues/39#issuecomment-7019298012),
[2A receipt](https://github.com/jaharris87/crucible-astro/issues/41#issuecomment-7020463315),
[2B receipt](https://github.com/jaharris87/crucible-astro/issues/42#issuecomment-7043899683).
The original 2C implementation is merged through [PR #48](https://github.com/jaharris87/crucible-astro/pull/48)
at `505d5562040ec7733ec7903c7123f86921653186`; [merged checks](https://github.com/jaharris87/crucible-astro/issues/43#issuecomment-7045039634)
and the scheduled [independent integrated audit](https://github.com/jaharris87/crucible-astro/issues/43#issuecomment-7045144994)
passed within their recorded limits. Subsequent independent Codex, Claude and
Gemini audits supplied concrete counterevidence. The maintainer authorized their
[bounded assessment and repair](https://github.com/jaharris87/crucible-astro/issues/43#issuecomment-7047204328)
before final closeout. [Consolidated dispositions](reports/2026-11-20-phase2c-audit-assessment.md)
preserve attribution, reproduced defects, rejected claims and deferred work.

**Final 2C acceptance:** the maintainer [accepted closeout](https://github.com/jaharris87/crucible-astro/issues/43#issuecomment-7047751430)
after [PR #49](https://github.com/jaharris87/crucible-astro/pull/49) merged at
`eaa94463475e068c303b32f6a307f6f53ea5cc4e`. The [merged-result receipt](https://github.com/jaharris87/crucible-astro/issues/43#issuecomment-7047719265)
records 651 passing installed tests and merged Linux CI, eight-attempt regression
with 80/80 arrays bitwise unchanged, 20,879 passing frozen callbacks, reload/compare
and original scoring/protected-artifact checks. No demonstrated repair blocker
remains. The accepted negative 2B result, original source bindings and final-test
seal remain unchanged. Close #43/native 2C goal; milestone #3 stays open.

**Current task.** The bounded 3B campaign executed at
`874e6212d0a2e694d03a6a1f5b00b9b7d8f42475`; its primary fit, fresh reload and
clean refit passed with zero recorded parameter, reconstruction, trace and metric
differences. The [report](reports/2026-12-03-phase3b.md) and
[artifact card](model-cards/ae_reconstruction_v0_1.md) show the strong near-zero
reconstruction tradeoff and substantial native-Y and inventory limitations.
[Draft PR #57](https://github.com/jaharris87/crucible-astro/pull/57) needs focused
verification of its review repair, human interpretation/merge and merged verification; see
the [handoff](HANDOFF.md).

Under [D-043](https://github.com/jaharris87/crucible-astro/issues/44#issuecomment-7289196492),
2D stays paused/incomplete; its raw evidence remains in draft PR #51 at `2a0d709`.
#44 / PR #51 / milestone #3 stay open. No reduced RHS, producer call, rollout,
final-test outcome or 2E follows this reconstruction result.

## Phase status

| Phase | Dependency | Status / evidence |
| --- | --- | --- |
| 0A — Design | Reference investigation | Complete; [review](REVIEW.md), [transition](TRANSITION.md) |
| 0B — Bootstrap | Adopted workflow/publication authority | Complete through audit `01f06d8`; [final receipt](https://github.com/jaharris87/crucible-astro/issues/4#issuecomment-6960154582), [milestone #1](https://github.com/jaharris87/crucible-astro/milestone/1) |
| 1 — Qualification/benchmark | 0B; S01–S03 authority | D-025 accepted; actual [exit evidence](phase1/PHASE1_CLOSEOUT.md), [qualified data card](data-cards/genesis_datacard_ccsn_native_pointwise_qualified_v0_1.md), final closure in the live receipt |
| 2 — Full-state baseline | D-029; qualified benchmark | 2A/2B integrated; negative 2B pointwise result preserved; 2C implementation, audits, repairs and merged checks accepted; 2D paused incomplete under D-043; [incremental sequence](PHASE_2_LAUNCH.md), milestone #3 |
| 3 — Reduction | Accepted subphase scope/dependencies | [3A–3E subdivision](PHASE_3_LAUNCH.md) accepted; 3A integrated through PR #55; 3B reproduced under D-045 in draft PR #57, with focused repair review and human interpretation/merge pending. |
| 4–5 — Comparison/prototype | Later accepted baselines/science/scope | Not started; no architecture or model selected |

## Active Phase 2 sequence

| Sub-phase | Dependency / deliverable | Status / next gate |
| --- | --- | --- |
| [2A #41](https://github.com/jaharris87/crucible-astro/issues/41) | Qualified named-version/use/split arrays, example and tests | Complete at PR #46 / `8b6cf71`; 489 installed-package tests, merged CI and all-row structural checks in final receipt |
| [2B #42](https://github.com/jaharris87/crucible-astro/issues/42) | Integrated 2A; frozen pointwise MLP/comparator and reproducible validation | Complete at PR #47 / `a81552e`; 515 installed-package tests, exact independent review, human merge, merged CI/reload/preservation checks in final receipt; negative D-024 result; final-test model outcomes sealed |
| [2C #43](https://github.com/jaharris87/crucible-astro/issues/43) | Integrated 2B; checked callable adapter, independent analytic/stiff integration and scheduled merged 2A–2C audit | Complete: original PR #48 / `505d556`, scheduled audit and reconciled external audits, repair PR #49 / `eaa9446`, merged checks and explicit final acceptance; no fitting, real MLP rollout or new XNet execution |
| [2D #44](https://github.com/jaharris87/crucible-astro/issues/44) | Integrated 2C; accepted real reference trajectories/protocol | Paused incomplete under D-043; failed validation contraction; raw evidence preserved in draft PR #51 |
| [2E #45](https://github.com/jaharris87/crucible-astro/issues/45) | Integrated 2D; frozen pointwise/rollout/cost evaluation and report | Scope and final-test release pending; human baseline acceptance before milestone closure |

D-027 migration #39 is closed at `804fb75`; its linked final receipt controls closure.
Later issues remain short dependency/deliverable summaries. No next sub-phase
starts before scope acceptance and preceding integration. The completed 2C audit,
repair and acceptance records remain in #43 and its PRs; original reports and
dispositions are preserved. The subdivision is accepted; 3A is integrated and D-045 separately accepts the 3B experiment and its representation-only dependency exception. Human 3B interpretation and merge remain separate.

## Phase 1 issue dependencies and integrations

| Work | Dependencies | Actual status / next gate | PRs |
| --- | --- | --- | --- |
| [S01 #10](https://github.com/jaharris87/crucible-astro/issues/10) | 0B, audited producer/reference semantics | D-025 named-scope acceptance; final overlay/card/source review and closeout integration in final receipt | [#12](https://github.com/jaharris87/crucible-astro/pull/12), [#19](https://github.com/jaharris87/crucible-astro/pull/19), [#24](https://github.com/jaharris87/crucible-astro/pull/24), [#35 closeout](https://github.com/jaharris87/crucible-astro/pull/35) |
| [S02 #11](https://github.com/jaharris87/crucible-astro/issues/11) | Accepted bounded semantics | Quarantined reader complete; malformed/order/units/mask checks and independently interpreted real records | [#13](https://github.com/jaharris87/crucible-astro/pull/13) |
| [Diagnostic #14](https://github.com/jaharris87/crucible-astro/issues/14) | Separate D-017 authority | Exactly three calls complete/reviewed; authority exhausted | [#16](https://github.com/jaharris87/crucible-astro/pull/16) |
| [S03 #15](https://github.com/jaharris87/crucible-astro/issues/15) | S01/S02, accepted reference and groups | D-024/D-025 accepted; exact qualified memberships checked by author; fresh final artifact review and closeout integration remain in receipt | [#17](https://github.com/jaharris87/crucible-astro/pull/17), [#27](https://github.com/jaharris87/crucible-astro/pull/27), [#34](https://github.com/jaharris87/crucible-astro/pull/34), [#35 closeout](https://github.com/jaharris87/crucible-astro/pull/35) |
| [Pilot reference #18](https://github.com/jaharris87/crucible-astro/issues/18) | D-019/D-020, exact inputs and execution | All 5,157 calls and retained evidence verified; D-025 accepts named numerical purpose, final overlay closure tracked above | [#20](https://github.com/jaharris87/crucible-astro/pull/20), [#25](https://github.com/jaharris87/crucible-astro/pull/25) |
| [Reader repair #21](https://github.com/jaharris87/crucible-astro/issues/21) | Exact zero-sign evidence | Complete; original binary bits and other alignment checks preserved | [#22](https://github.com/jaharris87/crucible-astro/pull/22) |
| [Pilot HDF5 #23](https://github.com/jaharris87/crucible-astro/issues/23) | Complete pilot reference evidence | Quarantined engineering complete; original pilot artifact/card unchanged | [#25](https://github.com/jaharris87/crucible-astro/pull/25) |
| [Remaining reference #26](https://github.com/jaharris87/crucible-astro/issues/26) | D-021 scope, reviewed D-023 authority | All 19,159 calls verified (19,157 new + two repeated controls); fresh retained-evidence review integrated; authority exhausted | [#28](https://github.com/jaharris87/crucible-astro/pull/28), [#32](https://github.com/jaharris87/crucible-astro/pull/32) |
| [Physical diagnostics #29](https://github.com/jaharris87/crucible-astro/issues/29) | D-022 direction | Engineering complete; physical allowances/timescales/scales remain unapproved for later application uses | [#30](https://github.com/jaharris87/crucible-astro/pull/30) |
| [Primary union #31](https://github.com/jaharris87/crucible-astro/issues/31) | Both completed reference packets, exact working membership | Engineering complete, merged `44c25ab`; [390-test integration](https://github.com/jaharris87/crucible-astro/pull/32#issuecomment-7014367929); immutable all-false payload | [#32](https://github.com/jaharris87/crucible-astro/pull/32) |
| [Native scoring #33](https://github.com/jaharris87/crucible-astro/issues/33) | D-024, primary union | Merged `950ffa8`; both findings fixed, bounded freshness and [419-test merged integration](https://github.com/jaharris87/crucible-astro/pull/34#issuecomment-7014572050) pass | [#34](https://github.com/jaharris87/crucible-astro/pull/34) |
| [Audit reconciliation #36](https://github.com/jaharris87/crucible-astro/issues/36) | Independent audits of `15ac601`, accepted D-024/D-025 | [Dispositions](https://github.com/jaharris87/crucible-astro/issues/36#issuecomment-7016554530); D-026 accepted, [PR #37 integrated `850996e`](https://github.com/jaharris87/crucible-astro/pull/37#issuecomment-7017579899). PR #35 integrated `e86c7a2` after final independent review/human approval; merged tree, installed package, 454 tests and CI pass. Closure recorded in the final receipt | [#37 numerical repairs](https://github.com/jaharris87/crucible-astro/pull/37), [#35 closeout](https://github.com/jaharris87/crucible-astro/pull/35) |

## Scientific status

Qualified view: **24,314 / 380 / 94** states/histories/operational groups, with
17,659/3,220/3,435 states in train/validation/test. It supports only the named
finite within-parent native numerical-emulation claim. Energy/rollouts, physical
application accuracy, independent simulations and wider CCSN/NSM coverage remain
unqualified. MLP fit/preprocessing/reload, bitwise clean reproduction and complete pointwise
reports are verified. Validation whole-vector attainment is 0
for every D-024 profile; nonzero relative RMS/max have unbounded binary64 reports.
[3A PCA](reports/2026-11-30-phase3a.md) and [3B AE](reports/2026-12-03-phase3b.md) reconstruction are evaluated descriptively, with their respective limitations; rollout performance and scientific speedup remain **not evaluated**. Full NS1–NS3 are not completed here.

[Handoff](HANDOFF.md) gives the stop/resumption boundary. Historical
[Phase 1 start](reports/2026-11-17-phase1-start.md) and
[bootstrap report](reports/2026-11-17-bootstrap.md) remain unchanged snapshots.
Use [the meeting-report template](process/MEETING_REPORT_TEMPLATE.md) and actual final
receipt/card for current reporting, not those dated snapshots.
