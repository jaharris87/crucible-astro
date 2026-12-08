# D-051 rate-informed rank-32 representation

**2026-12-08 · Reproduced negative development result.** The rate-informed
affine arm reduced validation rate error. Its baryon-constrained counterpart
lost that gain and failed the frozen snapshot, physical, rate and
near-neighbor screens. Retain the four-arm diagnostic as development evidence
and keep the frozen native-Y PCA32 as the development reference. Advancement
to a learned latent RHS is unsupported. Scientific acceptance and merge
are reserved to the maintainer.
[Issue #68](https://github.com/jaharris87/crucible-astro/issues/68) ·
[PR #69](https://github.com/jaharris87/crucible-astro/pull/69) ·
[Protocol and frozen screens](../../experiments/rate_informed_basis/PROTOCOL.md)

All arms used the same 17,659 training and 3,220 validation states and paired
signed D-019 instantaneous rates for all 160 native-Y species. A is frozen
PCA32 with the affine decoder, B adds the baryon-simplex decoder, C uses the
rate-informed basis and the affine decoder, and D combines the rate-informed
basis and the baryon-simplex decoder. B and D carry an explicit inventory
scalar in addition to 32 learned coordinates. Their derivatives include the
signed input inventory rate. The [full aggregates](../../experiments/rate_informed_basis/results.json)
include both splits, all species and abundance strata, signed moment errors,
group-balanced summaries and paired effects.

## Snapshot error and physical validity

| Validation arm | Pooled Y RMS | Equal-history Y RMS | Equal-group Y RMS | Rows with negative Y | Max abs ΔB | Max abs ΔQ | Max abs ΔYe | Physical screen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| A | 9.22228e−6 | 8.76632e−6 | 9.05028e−6 | 3,220 | 1.44549e−7 | 0.00132767 | 0.00132767 | Fail |
| B | 8.21137e−6 | 7.78660e−6 | 8.03011e−6 | 0 | 5.55112e−16 | 0.00096623 | 0.00096623 | Pass |
| C | 2.51637e−4 | 2.43925e−4 | 2.32111e−4 | 3,220 | 1.35970e−7 | 0.0133661 | 0.0133661 | Fail |
| D | 1.64528e−4 | 1.59174e−4 | 1.49751e−4 | 0 | 4.44089e−16 | 0.00951882 | 0.00951882 | Fail |

The projection eliminated negative abundances in both B and D. All B and D
rows passed numerical feasibility and derivative checks. D's validation
maximum electron-fraction error exceeded the 0.001 scientific limit despite
satisfying the carried inventory constraint. D's pooled and equal-group
snapshot RMS were 20.0× and 18.6× B respectively. Both limits were 1.10× B.

## Signed rate error

Native RMS is in molar Y/s. L is relative vector error on nonzero F, and M is
the equal-group reduction of the within-group equal-history mean L. All
3,220 validation rates were nonzero.

| Validation arm | Pooled native RMS | Equal-group native RMS | M | p90 L | p99 L | Worst group mean L | Cosine ≥0.8 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 223,080 | 214,896 | 0.339720 | 0.906183 | 0.998699 | 0.572640 | 2,393/3,220 |
| B | 222,995 | 214,792 | 0.356752 | 0.960055 | 1.01005 | 0.585772 | 2,371/3,220 |
| C | 83,694 | 75,175 | 0.264504 | 0.897869 | 0.973054 | 0.407930 | 2,550/3,220 |
| D | 246,051 | 237,127 | 0.406784 | 0.953260 | 1.01618 | 0.605563 | 2,243/3,220 |

C lowered M by 22.1% and pooled native RMS by 62.5% from A. D missed the
90% cosine target and had higher M, p99 L, and worst-group L than both A and B.
Its validation equal-group RMS errors for Qdot and Yedot were each about
1.246e6 in their respective units, below B's 1.557e6. Both moment-rate checks
passed. These results use the corresponding state in the Ye quotient.

The four contrasts below are signed differences of per-row errors, reduced
over the same validation histories and groups. Negative values indicate lower
error for the first arm. The positive interaction in relative error quantifies
how the projection removed the rate benefit of the new affine map.

| Validation contrast | Snapshot RMS | Native-rate RMS | L | Absolute Ye error |
| --- | ---: | ---: | ---: | ---: |
| B−A | −9.45089e−7 | −25.0 | +0.0170321 | −4.10391e−5 |
| D−C | −7.80196e−5 | +19,327 | +0.142280 | −0.00206482 |
| C−A | +1.89982e−4 | −16,929 | −0.0752158 | +0.00450581 |
| D−B | +1.12907e−4 | +2,423 | +0.0500324 | +0.00248203 |
| (D−C)−(B−A) interaction | −7.70745e−5 | +19,352 | +0.125248 | −0.00202378 |

### Cooler and lower-density tails

| Validation marginal | Arm | Nonzero F rows | p90 L | p99 L | Native RMS | Cosine ≥0.8 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| T9 <1 GK | A | 999 | 0.972466 | 0.999988 | 7.66681e−6 | 450/999 |
| T9 <1 GK | B | 999 | 1.00656 | 1.01857 | 7.66573e−6 | 435/999 |
| T9 <1 GK | C | 999 | 0.959411 | 0.999181 | 3.76592e−6 | 471/999 |
| T9 <1 GK | D | 999 | 1.01007 | 1.03529 | 6.07740e−6 | 395/999 |
| ρ <1e6 g/cm³ | A | 1,803 | 0.936756 | 0.999933 | 0.00175122 | 1,078/1,803 |
| ρ <1e6 g/cm³ | B | 1,803 | 0.998176 | 1.01721 | 0.00167104 | 1,055/1,803 |
| ρ <1e6 g/cm³ | C | 1,803 | 0.958096 | 0.996597 | 0.00178281 | 1,140/1,803 |
| ρ <1e6 g/cm³ | D | 1,803 | 1.00168 | 1.01678 | 0.00250176 | 979/1,803 |

The intersection contains the same 999 validation rows as the cooler marginal.
D missed both p90 tail gates against both A and B. C improved cooler p90
relative to A and had higher p90 in the lower-density marginal.

## Conditioned near-neighbor disagreement

Each basis chose one set of validation-to-training pairs for both decoders.
The Native F, Latent u, Affine H and Constrained H columns count pairs above
the frozen disagreement threshold d>0.5.

| Basis arms | Matches | Validation groups | Native F | Latent u | Affine H | Constrained H | Median abs ΔB₀ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A/B | 2,909/3,220 | 14/14 | 709 | 716 | 716 | 717 | 8.30942e−9 |
| C/D | 3,102/3,220 | 14/14 | 839 | 831 | 831 | 855 | 4.71835e−9 |

C/D matched 96.34% of validation queries, with material latent disagreement in
26.79% of matches against the 10% limit. A/B had 24.61%. On the 2,877 common
matched queries, the fractions were 24.78% for A/B and 24.26% for C/D. The
selected training reference was identical on 1,804 of those queries. The full
comparison and the common-query comparison therefore answer different support
questions. The neighbor diagnostic conditions on T9 and density and compares
the 32 latent axes. The carried inventory enters the decoder.

## Execution and reproducibility

The checked loader matched the D-049 paired input fingerprints, and A
reconciled against D-049 snapshot, physical and rate evidence on both splits,
plus the validation-to-training neighbor evidence, before the new fit.
The executed source was `2b1a083a2e019bf05122344fdb358b75dcc4cb69`, tree
`d234e74371a2881fa42f7a473273a139d7da3ba7`, and base
`c1f0d256844b4e289f099b40f120e46bba8b8f73`. The independently reviewed
pre-run gate passed 861 required tests.
[Gate and dispositions](https://github.com/jaharris87/crucible-astro/pull/69#issuecomment-7521893614)

One primary and one fresh-process verification completed on the same host.
The primary fit one basis, and verification loaded it with zero fits.
Both roles matched deterministic outputs and per-array fingerprints. All
41,758 B/D row projections and signed tangent checks completed. There were
no exact ties in these data. The protocol's nearest non-tie audit ran in both
directions for each constrained arm and split at two step sizes. All scaled
secant errors were below 1.93e−16. The largest basis Gram error was 2.00e−15
and the s32−s33 gap was 0.00145178.

The [execution record](../../experiments/rate_informed_basis/execution.json)
contains the attempt receipts' SHA-256, the locked CPU environment and thread
settings, timing and peak memory, the saved basis fingerprint, the aggregate
fingerprint and the deterministic array manifest fingerprint. The executed
runner, map, metrics, dependencies and protocol are carried unchanged into the
evidence candidate. Private arrays, basis and identified row diagnostics remain
local.

The result covers finite development states from one within-parent benchmark.
Earlier representation work used this validation split. The measurements are
pointwise at original saved states. Physical accuracy, latent closure, energy,
rollout and astrophysical application remain unqualified. Final test stays
sealed and Phase 2D stays paused.
