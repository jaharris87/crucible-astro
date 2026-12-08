# Abundance-weighted reconstruction in offset-log space

**2026-12-07.** Explicit abundance weighting improved physical reconstruction
over ordinary offset-log PCA on this validation split. At rank 32, RMS error on
abundant isotope entries fell from `4.815e-3` to `1.591e-4` in native Y. The
weighted fit still had 7.2 times the abundant-entry error of native-Y PCA at the
same rank. Its trace error was about 39,000 times lower than native-Y PCA's.
[D-048 acceptance](https://github.com/jaharris87/crucible-astro/issues/62#issuecomment-7504428646)

## What the weight changes

Ordinary PCA chooses the low-rank reconstruction that minimizes squared error
in its fitting coordinates. This extension fits offset-log coordinates
`log(Y+1e-10)` with weight 100 on each input entry where `Y >= 1e-6` and weight
1 otherwise. The weight multiplies squared log error. It varies by snapshot and
isotope. The training mean stays fixed. The D-047 basis supplies the starting
subspace and the projection-only control. The weight-aware projection uses the
full known input snapshot. It can change
abruptly at the threshold, so it is an input-dependent encoder for reconstruction.
[Exact weighted protocol](../../experiments/pca_transforms/WEIGHTED_PROTOCOL.md)

- **Ordinary offset-log PCA** uses the frozen D-047 basis and ordinary projection.
- **Weighted projection** uses the same frozen basis and weights each input entry
  when computing its coordinates. It adds zero fits.
- **Weighted fit** uses the same weighted projection with a newly fitted subspace.
  Rank 16 and rank 32 each use one training-only fit.

All cases used the same ordered 160 components and 3A memberships from one
parent simulation (17,659 training and 3,220 validation snapshots). The high
weight applies to 407,231 training entries and 70,496 validation entries. The
cutoff and multiplier were fixed in advance. There is no adjustment for mass
number in the log-space objective, and raw decoded outputs are retained.

## Validation results

Weighted log MSE is the sum of weighted squared errors in offset-log space divided
by the sum of weights. X RMS pools mass-fraction error over all entries.
Abundant, trace and zero RMS use native Y and the corresponding true-input bins
`Y >= 1e-6`, `0 < Y < 1e-12` and `Y = 0`. Native-Y PCA is the frozen bulk
reference and has no weighted log score here. All scores use the same observed
validation snapshot population for each metric.

| Representation | Rank | Weighted log MSE | Pooled RMS X | Abundant RMS Y | Trace RMS Y | Zero RMS Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Native-Y PCA | 16 | — | 4.452e-3 | 2.529e-4 | 1.962e-5 | 1.409e-5 |
| Ordinary offset-log PCA | 16 | 5.668e-1 | 5.755e-2 | 1.837e-2 | 1.087e-10 | 4.403e-11 |
| Weighted projection | 16 | 1.474e-1 | 1.139e-2 | 2.141e-3 | 1.407e-9 | 4.291e-10 |
| Weighted fit | 16 | 6.878e-2 | 5.047e-3 | 1.005e-3 | 9.578e-10 | 1.490e-10 |
| Native-Y PCA | 32 | — | 4.843e-4 | 2.202e-5 | 2.599e-6 | 1.731e-6 |
| Ordinary offset-log PCA | 32 | 9.516e-2 | 1.709e-2 | 4.815e-3 | 2.921e-11 | 1.733e-11 |
| Weighted projection | 32 | 1.796e-2 | 2.699e-3 | 3.063e-4 | 8.617e-11 | 5.565e-11 |
| Weighted fit | 32 | 1.148e-2 | 1.708e-3 | 1.591e-4 | 6.671e-11 | 3.612e-11 |

Much of the gain over ordinary offset-log PCA came from changing the projection
alone. The fitted subspace further reduced abundant RMS by 53% at rank 16
and 48% at rank 32 versus weighted projection, and reduced the worst-group
RMS from `2.10e-3` to `8.16e-4` and `2.01e-4` to `1.04e-4`, respectively.
At rank 32 the weighted fit's history-first equal-group RMS Y was `6.10e-5`,
compared with `1.99e-3` for ordinary offset-log PCA and `9.05e-6` for native-Y PCA.
The weighted fit increased trace RMS versus ordinary offset-log PCA by 8.8-fold
at rank 16 and 2.3-fold at rank 32. It retained much lower trace RMS than native-Y
PCA. Both new weighted fits reached the 64-sweep cap.

Inventory errors compare each decoded snapshot with its input. `B=sum(A_iY_i)`,
`Q=sum(Z_iY_i)`, and `Ye=Q/B`. The table shows the 99th percentile of absolute
error. The last column counts validation snapshots with any negative Y.

| Representation | Rank | p99 absolute ΔB | p99 absolute ΔQ | p99 absolute ΔYe | Snapshots with negatives |
| --- | ---: | ---: | ---: | ---: | ---: |
| Native-Y PCA | 16 | 1.281e-7 | 7.616e-3 | 7.616e-3 | 3,220 |
| Ordinary offset-log PCA | 16 | 2.712e+0 | 1.369e+0 | 8.331e-2 | 3,220 |
| Weighted projection | 16 | 4.943e-1 | 2.358e-1 | 1.287e-2 | 3,219 |
| Weighted fit | 16 | 2.301e-1 | 1.006e-1 | 5.798e-3 | 3,220 |
| Native-Y PCA | 32 | 1.370e-7 | 7.373e-4 | 7.373e-4 | 3,220 |
| Ordinary offset-log PCA | 32 | 7.589e-1 | 3.663e-1 | 1.936e-2 | 3,220 |
| Weighted projection | 32 | 1.284e-1 | 6.141e-2 | 1.389e-3 | 3,214 |
| Weighted fit | 32 | 1.062e-1 | 5.145e-2 | 7.912e-4 | 3,216 |

The rank-32 weighted fit is the strongest tested offset-log PCA option for bulk
reconstruction. Native-Y rank 32 remains the bulk reference across both
campaigns. The weight reduced the log models' inventory errors relative to the
ordinary log fit, but sizable B and Q errors and frequent negative decodes remain.
These experiments establish a reconstruction tradeoff on this development split.
The final test stays sealed. Rates, integration and rollout accuracy remain
unevaluated.

## Execution receipt

Executed source `5fbada3d110e22ab5563a3974585d4f13fc5a3ed`, protocol SHA-256
`0907c13b334be7aa271c1dd0fcf0a37953a78b288f418297077b06add82e5a4f`.
Two fits completed and the fresh same-host reload performed zero fits. Frozen
ordinary reconstructions and all newly computed latents, decoded states and
detailed report fingerprints matched their saved references exactly. The two
fit traces decreased within the declared tolerance. Final weighted training
MSE moved from `0.1393` to `0.05854` at rank 16, and `0.01716` to `0.01011`
at rank 32, relative to the initial weighted projection.

The arm64 macOS primary and reload took 22.44 s and 9.75 s with about 3.5 s of
checked loading apiece. Rank-specific fit and basis I/O took 5.48 s and 7.28 s
for ranks 16 and 32. Process peak RSS was 808 MiB for primary and 909 MiB for
reload. The retained timers distinguish basis work, projections and scoring.
These are single-host batch times.

[Sanitized metrics and receipts](../../experiments/pca_transforms/weighted-results.json.gz)
have SHA-256 `a1c33a92587225dcf6c7c42d83e808d8030c50c553c3e037fe10eab8e96c8642`.
Full sweep traces, fitted bases, detailed history/group reports and local input
paths remain private. [PR #63](https://github.com/jaharris87/crucible-astro/pull/63)
records review, scientific interpretation and the human merge decision.
