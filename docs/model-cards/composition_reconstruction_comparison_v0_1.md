# Controlled composition reconstruction artifact card

**Partial D-046 result, 2026-12-04** ·
[Issue #60](https://github.com/jaharris87/crucible-astro/issues/60) ·
[Report](../reports/2026-12-04-composition-reconstruction.md) ·
[Protocol](../../experiments/composition_reconstruction/PROTOCOL.md)

## Representation and scope

The completed artifacts are A/seed 1, B/seed 1, C/seed 1, D/seed 1 and A/seed 2.
Each has 25,968 trainable affine parameters, a rank-16 bottleneck and a
shared exponential output contract. A uses a training-standardized offset log.
B/C/D use a training-standardized floor log at `1e-30`. C adds A-weighted
physical Y error to the common log-sensitive loss. D also penalizes per-input
B and Q residuals. T9 and density are external reporting metadata. Each fit
returns epoch 300. The report includes the partial seed-1 contrasts and the
three inconclusive two-seed screens. No artifact is designated the successor.

The qualified inputs are the specified state-training train/validation
populations from `ccsn-primary-native-rhs-pointwise` 0.1.0, with 17,659/3,220 rows
and 160 ordered native molar-Y columns. The canonical checked input-contract
SHA256 is `17a5fcca517d0bd4ad5d689294ae72474f4a6b4ecc273449e4b06fa0426dec08`.
Final test remains sealed. Snapshot reconstruction evidence is limited to
one finite within-parent population and these completed fits.

## Evidence and custody

- Numerical source `fbda172c0484842cc850578d7b9fd59eb9868578`.
  Accepted protocol SHA256
  `7a73d07f0dc156d813a99a2e8df49c56df04668eada3c4e5655d2122924cd834`.
  [Exact pre-fit receipt](https://github.com/jaharris87/crucible-astro/pull/61#issuecomment-7415078260).
- Each completed representation is a 226,466-byte numeric NPZ containing
  weights and training-only statistics. Manifest and representation digests
  are listed by attempt in the public aggregate. Private data, model arrays,
  latents, detailed histories/groups and partial attempt files stay on the
  authorized host. Loading the aggregate needs no private access.
- The [gzip aggregate](../../experiments/composition_reconstruction/results.json.gz)
  SHA256 is `e5ec36e9633764f5989afe7cdfab406e9a15032eddca427fd87fe8fa634ebe71`
  (9,855,126 bytes). Decompressed JSON SHA256 is
  `150fea34a1fe37c5b6dae138749aca4c3e06db65ee4a3d34bc362e5507d5e5e7`
  (75,333,076 bytes). It includes sanitized errors, distributions, attempt
  receipts, costs and verification differences.
- Five fresh-process reloads passed. D1 clean refit was never started after
  the second failure. The artifact record supports reload reproduction for
  the completed fits. Clean-fit reproduction remains unevaluated.
  [Verification guide](../../experiments/composition_reconstruction/README.md).
