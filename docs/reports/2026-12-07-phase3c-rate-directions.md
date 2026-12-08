# D-049 zero-fit rate directions

**Reproduced finite diagnostic, 2026-12-07. Neither rank-16 map advances.**
PCA16 captured much of the typical reference rate norm but lost direction in
a material fraction of validation rows. AE16 amplified rates and had substantially
larger native-Y/s errors. Relative to PCA16, PCA32 reduced aggregate rate error
and improved the cosine attainment fraction. It remains the development reference.
All three maps failed the
frozen physical, directional, and near-neighbor screens on validation.
[Approved protocol](../../experiments/rate_directions/PROTOCOL.md) ·
[Machine-readable aggregates](../../experiments/rate_directions/results.json) ·
[Governing issue #64](https://github.com/jaharris87/crucible-astro/issues/64)

The runner evaluated the latent tangent `u=J_E(Y)F` and the decoded tangent
`H=J_D(E(Y))u` at 17,659 train and 3,220 validation states, with the original
paired D-019 rates `F` and conditions. Each arm used the same 160 ordered native-Y
species and exact 3A train and validation memberships. This single-parent
validation split already informed the AE checkpoint. The comparison describes
these frozen maps and their original objectives at saved states. Dynamics,
rollout, energy accuracy and speedup remain unevaluated.

## Snapshot reconstruction

Native-Y RMS measures the raw decoded snapshot. Each table row used the published
3A or raw 3B reduction on the identical split. The checked counts matched exactly,
and the maximum observed difference across checked snapshot reductions was zero.
Separate per-species and zero, tiny, small and large reference-abundance summaries
are in the aggregates.

| Map | Train pooled RMS | Validation pooled RMS | Validation equal-history RMS | Validation equal-group RMS |
| --- | ---: | ---: | ---: | ---: |
| PCA16 | 7.9675e−5 | 1.0247e−4 | 9.7396e−5 | 9.3687e−5 |
| AE16 | 2.3795e−3 | 1.9369e−3 | 1.9414e−3 | 2.0718e−3 |
| PCA32 | 9.3312e−6 | 9.2223e−6 | 8.7663e−6 | 9.0503e−6 |

## Physical validity of the raw decode

All 3,220 validation states had at least one decoded abundance below −1e−12 in
every map. Each raw decode had positive baryon inventory and finite Ye within
[0,1]. The physical-state veto also requires max |ΔB| and max |ΔYe| ≤1e−3 and no
abundance below −1e−12. Q is reported as a signed residual in the aggregates.

| Map | Minimum Yhat | Components Yhat<0 | Components Yhat<−1e−12 | Max \|ΔB\| | Max \|ΔQ\| | Max \|ΔYe\| | Screen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| PCA16 | −2.5730e−3 | 203,844 | 198,695 | 1.3967e−7 | 0.012142 | 0.012142 | Fail |
| AE16 | −9.2254e−11 | 141,392 | 121,595 | 1.7255 | 0.71828 | 0.066212 | Fail |
| PCA32 | −1.9182e−4 | 214,638 | 208,981 | 1.4455e−7 | 0.0013277 | 0.0013277 | Fail |

## Native-Y/s rate errors

`L` is the residual norm divided by the reference norm. `M` averages L by history,
then within operational group, then equally across groups. All 14 validation
groups contributed for each map. All 20,879 input rate vectors were nonzero and no
decoded tangent was completely zero. No state had a negative F component at an
exact-zero input Y for the same component. The absolute rate RMS below is pooled
in `molar_abundance_Y/s`.

| Map | Train RMS | Validation RMS | Validation M | Validation p90 L | Validation p99 L | Worst validation group mean L | Validation cosine ≥0.8 | Screen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| PCA16 | 4.0253e5 | 3.3049e5 | 0.45457 | 0.99199 | 0.99998 | 0.69493 | 2,093/3,220 (65.00%) | Fail |
| AE16 | 7.9198e8 | 9.4420e8 | 9.7914e4 | 3.8900e4 | 3.1278e6 | 5.1361e5 | 205/3,220 (6.37%) | Fail |
| PCA32 | 2.7154e5 | 2.2308e5 | 0.33972 | 0.90618 | 0.99870 | 0.57264 | 2,393/3,220 (74.32%) | Fail |

The PCA arms met the frozen M, p90 and worst-group limits and missed the 90% angle
requirement. Their median retained squared norm fractions on validation were
0.87963 (PCA16) and 0.95666 (PCA32). The AE missed all four rate cutoffs and had
median decoded-to-native norm gain of 1.333e3 and maximum gain of 6.890e6. This gain
quantifies the amplification of the rate by the composed differential. In each
arm, 43,755 validation components went from zero reference rate to nonzero decoded
rate. Sign reversals numbered 206,201 (PCA16), 193,485 (AE16) and 213,534 (PCA32).
The largest species RMS was `Z25A54` for both PCA ranks and `Z2A4` for AE16. The
aggregates include per-species reference RMS, signed residual bias and extreme
history and group summaries.

### Condition tails

Validation p90 L in the fixed marginal bins. Low T9 and low density gave the
largest PCA tails. AE16 had its largest T9 tail between 1 and 3 GK.

| Condition bin | Rows | PCA16 | AE16 | PCA32 |
| --- | ---: | ---: | ---: | ---: |
| T9 <1 GK | 999 | 0.99956 | 3.8107e4 | 0.97247 |
| T9 [1,3) GK | 738 | 0.93853 | 1.3301e5 | 0.87811 |
| T9 [3,5) GK | 644 | 0.87982 | 9.7235e3 | 0.54800 |
| T9 ≥5 GK | 839 | 0.51694 | 7.2148e4 | 0.36884 |
| ρ <1e6 g/cm³ | 1,803 | 0.99932 | 4.3137e4 | 0.93676 |
| ρ [1e6,1e8) g/cm³ | 1,274 | 0.85875 | 3.2256e4 | 0.52898 |
| ρ ≥1e8 g/cm³ | 143 | 0.29264 | 1.0488e3 | 0.19222 |

## Conditioned near-neighbor disagreement

All three maps cleared the support requirement of at least half of validation rows
and at least one match in every validation group. All 3,220 queries had training
condition support and zero-temperature exclusions numbered zero. Every map missed
the ≤10% threshold for material latent-rate disagreement. Each map defines its
own matches, so even the native F disagreement uses a map-specific paired sample.
The result describes approximate neighbors at the frozen condition windows.

| Map | Matched validation queries | Groups with matches | Native F disagreement >0.5 | Latent u disagreement >0.5 | Screen |
| --- | ---: | ---: | ---: | ---: | --- |
| PCA16 | 2,946/3,220 (91.49%) | 14/14 | 755 (25.63%) | 772 (26.21%) | Fail |
| AE16 | 3,220/3,220 (100%) | 14/14 | 629 (19.53%) | 509 (15.81%) | Fail |
| PCA32 | 2,909/3,220 (90.34%) | 14/14 | 709 (24.37%) | 716 (24.61%) | Fail |

## Verification and maintainer decision

One zero-fit primary and one same-host fresh-process recomputation passed. The
11 numeric archives, all deterministic report fields and all array fingerprints
matched. PCA Gram max absolute error was 3.33e−15. The largest PCA residual
orthogonality ratio was 3.61e−15 and the nesting excess was zero. The executed
implementation head was `deac8484196b0ebf2184aae92655b681b7233cc3`, live base
`e75dcac5e64382981adb1a888614caf934f331e7`. The approved protocol SHA-256 stays
`674ae841ba4c47586b1a3d8e130d20b1f18224b8805eb1405df4cd45b454564e`.
[Exact-source review and CI](https://github.com/jaharris87/crucible-astro/pull/65#issuecomment-7505353278)

- Aggregate SHA-256 `4869158b9d0e1ee3505b58e5f01d4f223d5e1b5bcb5ae6c54fa1a25be33ed2f9`.
- Repeated array fingerprint receipt SHA-256 `a8256269abb3c222df80948638755c90074fe90d7f2e5ebee1e3760a4e712349`.
- Primary completion receipt SHA-256 `3b82158254a0cae0d3cfdfde5638d0b2fa4ba1ab29f4b18c470eeab0d85e3a36`.
- Recompute completion receipt SHA-256 `24e8cb199e811c324592a05cde12a6bd75964172851d96a8a20416929eaa8db3`.

Recommend accepting the reproduced negative diagnostic and keeping both rank-16
maps out of learned fitting under D-049. PCA32 remains the development reference.
Human interpretation and the concrete merge decision belong to the maintainer.
The final test stays sealed and 2D stays paused. Private arrays, weights, identifiers
and locators stay local. [Draft PR #65](https://github.com/jaharris87/crucible-astro/pull/65)
