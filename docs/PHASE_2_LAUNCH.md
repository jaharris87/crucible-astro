# Phase 2 — Incremental execution sequence

The maintainer invoked this five-part structure on **2026-11-19** under
[D-029](DECISIONS.md#decision-d-029-incremental-phase-2-and-2a-execution), superseding
the former uninvoked D-028 launch draft at this path. Phase 1 and the D-027
migration are complete; [handoff](HANDOFF.md) records verified startup and current
scope. 2A is complete through PR #46 at `8b6cf71`; 2B is complete through
[PR #47](https://github.com/jaharris87/crucible-astro/pull/47) at `a81552e`
([final receipt](https://github.com/jaharris87/crucible-astro/issues/42#issuecomment-7043899683)).
D-032 invokes only 2C; its [concrete numerical protocol](https://github.com/jaharris87/crucible-astro/issues/43#issuecomment-7044234697)
has an [independent scope/simplicity PASS](https://github.com/jaharris87/crucible-astro/issues/43#issuecomment-7044293163)
and maintainer acceptance under D-033; its numerical exits and clean reproduction
pass. PR #48 integrated the implementation at `505d556`; reviewed audit repairs
merged through PR #49 at `eaa9446`. The maintainer [accepted final 2C closeout](https://github.com/jaharris87/crucible-astro/issues/43#issuecomment-7047751430).
Current boundaries are recorded in [progress](PROGRESS.md) and [handoff](HANDOFF.md);
D-035 invokes 2D protocol preparation after verified PR #50 / `75b2ec3` closure.
Its [two-case v2 proposal](../experiments/trajectory_reference/PROTOCOL.md) passed
independent review/focused repairs; D-036 scientific/producer scope was
[explicitly accepted](https://github.com/jaharris87/crucible-astro/issues/44#issuecomment-7048371383).
The first campaign has numerical failures and an interrupted validation run;
no full-horizon reference passed. Offline diagnosis resumed on 2026-11-23;
[D-038](../experiments/trajectory_reference/DIAGNOSTIC_PROTOCOL.md) completed after
explicit scientific/producer acceptance, with bounded verification and independent
artifact PASS in the [diagnostic report](reports/2026-11-23-phase2d-diagnostics.md).
[D-039](../experiments/trajectory_reference/ASSEMBLY_QUALIFICATION_PROTOCOL.md)
distinct-source qualification completed under explicit acceptance and exact review:
arithmetic/derivatives pass but first-step qualification fails. Its producer scope
is exhausted. The maintainer resumed 2D on 2026-11-24;
[D-040](../experiments/trajectory_reference/CORRECTION_PROTOCOL.md) proposes
correction-controlled trajectories, with independent protocol PASS and
[explicit scientific/producer acceptance](https://github.com/jaharris87/crucible-astro/issues/44#issuecomment-7140960473).
Only that conditional campaign is authorized after exact implementation review.
Following the requested human pause, D-041's
[explicit acceptance](https://github.com/jaharris87/crucible-astro/issues/44#issuecomment-7282128878)
covers only the bounded restart/remaining campaign under unchanged science;
host implementation review still precedes execution. D-042's
[explicit conditional delegation](https://github.com/jaharris87/crucible-astro/issues/44#issuecomment-7282181074)
covers reference acceptance/merge/closeout only after all required evidence and
checks pass; it does not declare those conditions met or grant Phase 2E.
The 2B [concrete MLP experiment](https://github.com/jaharris87/crucible-astro/issues/42#issuecomment-7042652534)
received independent scope review and maintainer acceptance under D-031 before fitting.
This is the single Phase 2 sequence; live issues hold execution detail.

Build one reproducible identity/full-state baseline, assessing instantaneous RHS,
integrated abundance evolution and cost separately. Reduced representations,
model-family comparisons and Phase 3 remain outside scope. Preserve D-019's
reference, D-024 metrics, D-025 qualification/memberships and D-026 successor
scorer identity without rewriting original bindings. Heating/energy remains
excluded unless separately qualified. No accuracy or speedup promise is required.

## Sequence and boundaries

Use one [Phase 2 milestone](https://github.com/jaharris87/crucible-astro/milestone/3),
normally one issue and coherent PR per sub-phase. Detail the active issue; later
issues remain short dependency/deliverable summaries. Each next sub-phase needs
accepted scope and integrated preceding work. Combine that decision with the normal
human merge checkpoint where practical. Use a native goal for the active sub-phase
only; no broad orchestration goal or additional tracker. Current status and next
decision belong in [progress](PROGRESS.md) and [handoff](HANDOFF.md).

| Sub-phase | Deliverable / acceptance boundary |
| --- | --- |
| **[2A — Load the qualified benchmark #41](https://github.com/jaharris87/crucible-astro/issues/41)** | Complete through [PR #46](https://github.com/jaharris87/crucible-astro/pull/46) / [final receipt](https://github.com/jaharris87/crucible-astro/issues/41#issuecomment-7020463315): minimal named-version/use/split loader, ordinary arrays and metadata, verified overlay/payload/species/units/reference/membership identities, physical-input duplicate checks, scientist example, synthetic tests and local real-data check. No training/fitted preprocessing. |
| [2B — Establish a pointwise baseline #42](https://github.com/jaharris87/crucible-astro/issues/42) | Complete under D-030/D-031 through PR #47 / final receipt above: frozen CPU full-state MLP and zero comparator, train-only preprocessing, complete train/validation reporting, fresh reload and bitwise clean reproduction, card, review and merged verification. Reproducible negative D-024 fidelity; final-test model outcomes sealed. |
| [2C — Verify numerical integration #43](https://github.com/jaharris87/crucible-astro/issues/43) | Complete under D-032/D-033 through PR #48, scheduled audit, external-audit reconciliation and repair PR #49, passing merged checks and final acceptance above. Small callable path with frozen-model pointwise equivalence; independent analytic/stiff integration, refinement, applicable constraints and failure/horizon/diagnostic/reproduction evidence. No real MLP rollout or new XNet calls. Original review, delegated protected merges, merged checks and required audit/repair dispositions are preserved in #43. |
| [2D — Establish real trajectory references #44](https://github.com/jaharris87/crucible-astro/issues/44) | Small pinned-XNet proposal with initial states, full forcing/interpolation, grid/horizons/domain, solver/convergence, observables/tolerances, failures/resources. Scientific and producer authority must cover required runs and justified retries before execution. Establish on development/validation histories; predefine final holdout protocol. Exit requires named numerical evidence and human reference acceptance. |
| [2E — Evaluate evolution and cost #45](https://github.com/jaharris87/crucible-astro/issues/45) | Freeze model/preprocessing/protocol and obtain final-test release. Attempt all declared pointwise/real-rollout horizons, retain failures/domain exits/solver diagnostics, report physical-space species/group errors and separate RHS/full-integration costs. Verify reload/clean reproduction, finalize card/report/limits and obtain human baseline or negative-result acceptance before milestone closure. |

Saved historical states plus fresh pointwise labels do not establish a converged
trajectory under the pinned reference. Missing references or unattempted required
rollouts are incomplete. If 2D is blocked, preserve work and present the concrete
gap without a general historical-provenance investigation. Speedup requires a
meaningful matched-accuracy comparison with hardware, precision, setup, solver and
Jacobian work and failures visible. Report poor accuracy honestly. No final-test
tuning; later research must disclose test reuse and address confirmatory evaluation.

## Engineering and evidence

Follow [WORKFLOW](process/WORKFLOW.md): issue → implementation/checks → self-review
→ draft PR → fresh independent review → repair → concrete human merge → merged
verification. Use `gpt-6.1-sol` High as advanced default, Luna for useful narrow work,
and Astra only under the existing justified-escalation policy. Independent reviewers
are fresh and separate from authors. Routine reversible engineering and steps in
an accepted experiment need no per-command approval; every merge remains human-owned.

Keep private paths configurable, real data local and accepted raw/overlay/reference
artifacts unchanged. Reuse existing validation and ordinary functions; extract
shared abstractions only when actual implementations need them. Synthetic tests
keep CI independent of real records. Distinguish structural final-test checks from
model-based final-test evaluation. Address scoring memory/I/O only where the actual
experiment shows a need, preserving aggregate/detail metrics and history/group
weights; supplementary diagnostics do not replace D-024 headline metrics or
introduce unapproved physical allowances.

Retain configurations, data/split/scorer identities, environment, seeds/trials,
measured results, failures and reload/reproduction evidence in linked records.
Model cards describe actual artifacts and official Genesis guidance/revision/access
gaps. Current guides stay concise; issues/PRs/experiment and review records hold
execution detail. No registry, general solver/data platform, paid services,
deployment or data release is authorized. Close each goal only after its actual
exits; close the milestone after accepted reviewed integration of 2E, then stop
before Phase 3.
