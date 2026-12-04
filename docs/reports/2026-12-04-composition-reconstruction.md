# Controlled composition reconstruction · partial result

**2026-12-04.** D-046 stopped at an execution failure before the second-seed
matrix and clean refit were complete. Five epoch-300 fits and their five
fresh-process reloads passed. The completed comparisons on seed 1 show a
tradeoff between bulk, isotope-trace and inventory fidelity. All three
prespecified two-seed screens are **inconclusive**.

[Issue #60](https://github.com/jaharris87/crucible-astro/issues/60) ·
[PR #61](https://github.com/jaharris87/crucible-astro/pull/61) ·
[Accepted protocol](../../experiments/composition_reconstruction/PROTOCOL.md) ·
[Sanitized aggregates](../../experiments/composition_reconstruction/results.json.gz) ·
[Artifact card](../model-cards/composition_reconstruction_comparison_v0_1.md)

## Validation snapshot fidelity

All trained arms used the rank-16 composition architecture and the same
17,659 train and 3,220 validation snapshots with all 160 ordered native-Y
components. The 3,220 validation snapshots belong to 51 histories and 14 groups.
Rows below are separate fits or frozen descriptive references. Equal-group RMS
takes the square root after averaging history MSEs within groups and averaging
across groups. Tiny RMS uses `0 < Y < 1e-12`.

| Arm and seed | Pooled RMS Y | Equal-group RMS Y | Pooled A-weighted RMS | Zero RMS Y | Tiny RMS Y | p99 abs ΔB | p99 abs ΔQ | p99 abs ΔYe |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A1, offset-log | 1.8624e-3 | 2.0007e-3 | 1.7937e-2 | 4.5231e-12 | 9.0144e-12 | 0.66900 | 0.29500 | 0.028529 |
| B1, floor-log | 2.4919e-3 | 2.6656e-3 | 1.6366e-2 | 1.3988e-12 | 2.5840e-10 | 0.65118 | 0.31480 | 0.034518 |
| C1, B plus A-weighted loss | 4.7259e-4 | 4.6262e-4 | 4.2592e-3 | 4.3737e-10 | 3.7481e-10 | 0.24620 | 0.11375 | 0.010123 |
| D1, C plus B and Q penalties | 6.4819e-4 | 6.0478e-4 | 4.1213e-3 | 1.1198e-8 | 7.7167e-9 | 0.15215 | 0.072548 | 0.013651 |
| A2, offset-log | 1.3224e-3 | 1.4607e-3 | 1.4695e-2 | 1.9058e-12 | 6.3552e-12 | 0.74221 | 0.32743 | 0.016415 |
| Frozen 3A rank-16 PCA | 1.0247e-4 | 9.3687e-5 | 4.4516e-3 | 1.4089e-5 | 1.9616e-5 | 1.2812e-7 | 0.0076161 | 0.0076161 |
| Frozen 3B raw AE | 1.9369e-3 | 2.0718e-3 | 1.6434e-2 | 1.1919e-11 | 1.9170e-11 | 0.73785 | 0.32237 | 0.040697 |

The matched [3A](2026-11-30-phase3a.md) and [3B](2026-12-03-phase3b.md)
rows come from the unchanged public artifacts. Their architectures, objectives
or checkpoint rules differ. For these populations, PCA has smaller pooled
native-Y RMS than any completed arm. All completed arms have lower tiny-bin
RMS than PCA. A1 and A2 also have lower zero and tiny RMS than the raw frozen
3B AE. These comparisons describe the observed tradeoffs across experiments.

- **B vs A.** On seed 1 the floor-log input increased equal-group RMS by
  33.2% and positive above-floor trace RMS by 28.7× in level. Nine of 14 groups
  exceeded the permitted regression. Zero-bin RMS fell. There were no
  positive reference components at or below the floor in the checked
  populations. The observed trace regression concerns the above-floor range,
  where the transform and fitted scaling also differ.
- **C vs B.** On seed 1 the A-weighted term reduced equal-group native-Y RMS
  by 82.6% and pooled A-weighted RMS by 74.0%. The worst group RMS fell from
  `5.5181e-3` to `7.7077e-4`. The zero and positive trace safeguards failed,
  even though all 14 group guards passed.
- **D vs C.** On seed 1 the soft inventory terms reduced p99 absolute B and Q
  errors by 38.2% and 36.2%. Maximum absolute B error increased from
  `0.68169` to `0.77150` and p99 absolute Ye error increased from
  `0.010123` to `0.013651`. Equal-group native-Y RMS increased by 30.7%,
  trace guards failed and 13 of 14 groups exceeded the permitted regression.
  Separate improvements in B and Q tails did not carry to Ye.

The exp readout returned only strictly positive values in the completed
terminal evaluations, with no numerical zeros, subnormals or positive
subfloor values. The completed fit traces also recorded zero such events.
The floor encoder censored 580,811 training zeros and 127,122 validation
zeros. The exact-equality, positive below-floor and additional rounded
collision counts were zero. The aggregate retains species and weighted
errors, history/group tails, strata, inventories, zero/tiny bins and
terminal loss terms separately. There is no selected successor. The second
seed cannot confirm or refute the three seed-1 contrasts.

## Stop, reload and cost

The exact executable was `fbda172c0484842cc850578d7b9fd59eb9868578`.
Attempts 001–010 completed A1, B1, C1, D1 and A2 and their associated zero-fit
reloads. Attempt 011, B2, lost its supervised process after 148 complete
epochs. The retained trace was finite through that point. The saved trace
SHA256 is `aacd4a5f866069bc7d445e31a075584ef61a257202a9f97b39538b0909597a35`.
The ledger recorded its durable fit start and retained it as interrupted.
The exact termination mechanism is unavailable.
[Interruption review](https://github.com/jaharris87/crucible-astro/pull/61#issuecomment-7416185628).

Attempt 012, the sole replacement, stopped before checked loading or a new
fit start. The exact runtime comparator detected the CPU query changing from
the sandbox fallback `arm` to the more specific `Apple M4 Max` in the resumed
permission context. A read-only probe found this was the only runtime metadata
difference, and both contexts matched the reviewed installed source and lock.
The second failure triggered the protocol stop. There were **six counted
fit starts**, including attempt 011. C2, D2 and the D1 clean refit were never
started. [Stop and diagnostic receipt](https://github.com/jaharris87/crucible-astro/pull/61#issuecomment-7416211554).

All five fresh-process reloads matched model arrays exactly and recorded zero
maximum differences in emitted Y, log output coordinates, latents and
numerical reports on both splits. The verifier reapplied the saved-artifact
checks and obtained the same development classifications after each reload.
The same-host clean-refit test is unevaluated.

Completed primary workers took 74.42–81.66 s wall time each, including
64.57–72.14 s for optimization. Reload workers took 7.76–8.14 s. Across
completed primaries, median validation transform+encode times ranged from
6.50 to 6.99 ms and median guarded decode+exp times ranged from 6.50 to
7.12 ms over 3,220 snapshots. Each measurement is based on three fixed-batch
passes after a warm-up. Primary peak RSS was approximately 1.08–1.11 GB
and reload RSS 1.34 GB. Attempt 012 took 1.48 s wall time and about 291 MB
peak RSS. Attempt 011 has no terminal timing or RSS receipt. There is no
matched-accuracy performance comparison or solver speedup estimate.

The result concerns finite within-parent development snapshots. Final test
stayed sealed, 2D stayed paused, and no RHS learning, integration, rollout
or producer call was made. Model and data arrays stay local.
