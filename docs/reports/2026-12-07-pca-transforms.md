# PCA on mass fractions and logged abundances

**2026-12-07.** All three fits and their fresh-process reload completed under
[D-047](https://github.com/jaharris87/crucible-astro/issues/62#issuecomment-7504149294).
For accurate reconstruction of abundant isotopes on this validation split,
centered native-Y PCA at rank 32 remains the development reference. The log
variants reduced trace error by orders of magnitude, with large increases in
bulk and inventory errors. Mass-fraction PCA had a narrower gain at rank 16.
This is a finite, within-parent snapshot comparison. Interpretation and merge
remain human decisions in [PR #63](https://github.com/jaharris87/crucible-astro/pull/63).

## Comparison

Use the exact 3A train and validation memberships (17,659 and 3,220 snapshots)
and all 160 ordered native molar abundances Y. Fit one centered, unscaled PCA
basis per map on training rows. Keep 16 or 32 coordinates from the same basis
and apply the map's raw inverse. The three maps are mass fraction `X_i=A_iY_i`,
offset log `log(Y+1e-10)`, and floor log `log(max(Y,1e-30))`. The comparator is
the [frozen native-Y PCA](2026-11-30-phase3a.md) at each matching rank.
[Exact protocol](../../experiments/pca_transforms/PROTOCOL.md)

RMS is the square root of the mean squared reconstruction error over the stated
population. The X column pools errors in mass fractions over all 515,200
validation entries. Other columns use native Y with populations defined by the
true abundance. There are 70,496 abundant entries (`Y >= 1e-6`), 131,639 trace
entries (`0 < Y < 1e-12`) and 127,122 exact zeros. Pooled Y also includes the
185,943 intermediate entries. These cutoffs define reporting populations. Each
fit minimizes ordinary squared error in its own coordinates, without any
additional loss weighting at the abundance cutoffs. The last column counts raw
decoded entries below `-1e-12`. No postprocessing was applied.

| PCA input | Rank | Pooled RMS X | Pooled RMS Y | Abundant RMS Y | Trace RMS Y | Zero RMS Y | Below `-1e-12` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Native Y | 16 | 4.452e-3 | 1.025e-4 | 2.529e-4 | 1.962e-5 | 1.409e-5 | 198,695 |
| Mass fraction X | 16 | 3.864e-3 | 1.529e-3 | 3.793e-3 | 4.923e-4 | 5.357e-4 | 204,077 |
| Offset log | 16 | 5.755e-2 | 6.796e-3 | 1.837e-2 | 1.087e-10 | 4.403e-11 | 144,342 |
| Floor log | 16 | 1.657e+0 | 8.294e-2 | 2.242e-1 | 1.173e-10 | 1.683e-15 | 0 |
| Native Y | 32 | 4.843e-4 | 9.222e-6 | 2.202e-5 | 2.599e-6 | 1.731e-6 | 208,981 |
| Mass fraction X | 32 | 5.482e-4 | 2.300e-5 | 4.707e-5 | 1.193e-5 | 1.886e-5 | 203,671 |
| Offset log | 32 | 1.709e-2 | 1.781e-3 | 4.815e-3 | 2.921e-11 | 1.733e-11 | 133,925 |
| Floor log | 32 | 1.731e-1 | 1.600e-2 | 4.325e-2 | 4.418e-12 | 7.166e-21 | 0 |

- **Mass fraction.** Training RMS in X decreased at both ranks. Validation RMS
  in X fell by 13.2% at rank 16 and rose by 13.2% at rank 32. The abundant-Y
  error increased 15.0-fold and 2.14-fold, respectively. Rank 16's largest
  species RMS was for free neutrons, at `1.64e-2` in Y. In the X objective, a
  squared native-Y error is multiplied by the isotope's mass number squared,
  `A_i²`. An isotope gets the same factor at every abundance. Explicit weights
  that vary with the true abundance are a separate experiment in PR #63.
- **Offset log.** Trace RMS fell by about 180,000-fold at rank 16 and 89,000-fold
  at rank 32 relative to native-Y PCA. Abundant-Y RMS grew by about 73-fold and
  219-fold. Both ranks still had at least one negative component in every
  validation snapshot, as did mass-fraction and native-Y PCA.
- **Floor log.** Every decoded component was positive. No positive validation
  reference value was at or below `1e-30`, so the floor's observed input
  collisions involve exact zeros. The decoder still emitted 54,048 and 58,143
  positive values below `1e-30` at ranks 16 and 32. Floor log had the lowest
  exact-zero RMS at both ranks and lowest trace RMS at rank 32. Abundant-Y RMS
  rose by about 886-fold and 1,964-fold relative to native-Y PCA. The positive
  exponential inverse turns log-coordinate overshoots into multiplicative
  abundance errors and does not enforce inventory.

## History, species, and inventory checks

The history-first equal-group RMS Y for every new map exceeded the same-rank
native-Y value. At rank 32 the ratios were 2.36 for mass fraction, 220 for offset
log, and 1,954 for floor log. The worst history RMS and worst species RMS also
increased for each new map at both ranks. The new aggregates include worst-group
tails. The frozen baseline provides equal-group and worst-history comparisons.

`B=sum(A_iY_i)` and `Q=sum(Z_iY_i)` compare each reconstruction with its own
input. `Ye=Q/B` is reported separately. Each entry below is the 99th percentile
of absolute per-snapshot error over validation. Rank-32 mass-fraction PCA reduced
both charge and electron-fraction tails by about 21% while losing bulk accuracy.
The valid decoded denominators and in-range Ye did not prevent large B errors
for the log variants.

| PCA input | Rank | p99 absolute ΔB | p99 absolute ΔQ | p99 absolute ΔYe |
| --- | ---: | ---: | ---: | ---: |
| Native Y | 16 | 1.281e-7 | 7.616e-3 | 7.616e-3 |
| Mass fraction X | 16 | 1.335e-7 | 3.790e-2 | 3.790e-2 |
| Offset log | 16 | 2.712e+0 | 1.369e+0 | 8.331e-2 |
| Floor log | 16 | 1.221e+2 | 6.107e+1 | 3.747e-1 |
| Native Y | 32 | 1.370e-7 | 7.373e-4 | 7.373e-4 |
| Mass fraction X | 32 | 1.371e-7 | 5.837e-4 | 5.837e-4 |
| Offset log | 32 | 7.589e-1 | 3.663e-1 | 1.936e-2 |
| Floor log | 32 | 1.102e+1 | 5.151e+0 | 1.529e-1 |

The original rank-32 native-Y decoder still generates negatives in every
validation snapshot. Its recommendation is for bulk reconstruction comparison
only. No tested map establishes a valid reduced physical state or accuracy for
reaction rates, integration, or rollouts. The transforms used fixed cutoffs with
one parent and one validation split. The final test remains sealed.

## Execution receipt

Source `ea32ed9a82a06918cb1667ad5ae608af107766a2`, protocol SHA-256
`73bf3eaec51fafb3563dfe63d4e36dde77d88599b70779e49d85c1084f7aba37`.
Three fit starts completed without failures or retries. The one fresh-process
reload made zero fits and reproduced all latent, native-Y reconstruction, and
detailed report fingerprints exactly. The maximum full-basis coordinate error
across both splits and all maps was `3.02e-13`. The maximum native-Y difference
against the uncompressed inverse was `1.63e-14`.

The local arm64 macOS run used Python 3.12.9, NumPy 2.5.5, SciPy 1.18.1 and
Accelerate with the five declared thread variables set to one. Primary and
reload took 6.45 s and 6.18 s respectively, each including about 3.4 s of checked
loading. Each SVD took 0.067–0.070 s. Peak RSS was 817 MiB for primary and
774 MiB for reload. The aggregates distinguish transforms, projection, inverse,
scoring and basis I/O. These are single-host batch measurements.

[Sanitized aggregate and receipts](../../experiments/pca_transforms/results.json.gz)
have SHA-256 `0660a68e36b7143582c48c821df047c4cdc09952159eaef74b0ca913b7801c54`.
They contain both splits, both ranks, the species and strata summaries, timing,
and artifact fingerprints. Fitted bases, local paths, and detailed history/group
rows remain on the authorized local host. Read the JSON with `gzip -dc`.
