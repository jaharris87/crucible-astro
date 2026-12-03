# PCA reconstruction artifact card 0.1

**Phase 3A, 2026-11-30; private artifact, no model/data release.**
This is a fixed affine representation with a linear decoder, not kinetics or a
learned dynamics model. The [report](../reports/2026-11-30-phase3a.md),
[aggregate artifact inventories](../../experiments/pca_reconstruction/results.json)
and [guide](../../experiments/pca_reconstruction/README.md) give the runnable
contract, complete diagnostics and limits. This small narrative card claims no
external template/schema conformance.

| Binding | Identity |
| --- | --- |
| Governing issue / authority | [#54 / D-044 acceptance](https://github.com/jaharris87/crucible-astro/issues/54#issuecomment-7289825196), 3A-only state use/dependency exception |
| Exact accepted protocol SHA256 | `49a7f78fa7416a4ab94f8f4a71e58cfc029a1034fd86ddbb17dd753bc111b3a1` |
| Private numeric basis NPZ SHA256 | `eba5260d575f765fe0669a9736b2074a56459a34bc3e6b8ed1926ea3439271fc` |
| Basis JSON SHA256 | `38505878004c78bb5726c339423254dad9ef2bd4a44192098603a77ec329dd46` |
| Fitted source | `a74d5a9b189acd6c1d167af0d76432d0b1b852ac` |
| Recovery/reproduction/check source | `d60ca8f200bd78f578f3f2e5853c38797f2ce7ac` |
| Benchmark | `ccsn-primary-native-rhs-pointwise` 0.1.0; checked `state_training` train/validation only |
| Overlay / memberships / species / Y hashes | Exact loader-bound identities in protocol and aggregates; no replacement trust roots |

The artifact stores training mean, 160×160 full right-singular basis, 160 singular
values, constant mask and training count, using numeric NPZ with pickle disabled.
Its JSON binds ordered species, units, exact memberships/data and hashes. Every
rank is a truncation: `z=(Y-mu)@V_k.T`, `Yhat=z@V_k+mu`. Scale is one; no logs,
clipping, normalization, imposition of Ye or constraint projection. T9/rho remain
external conditions. No species is constant in the real training pool.

One pooled CPU binary64 gesdd fit uses 17,659 states /274 histories /66 groups.
Validation 3,220 /51 /14 is descriptive only. Ranks are 0/2/4/8/16/32/64/160;
rank 16 first reaches 0.999 training variance (actual 0.9998574263421509).
That rank has validation RMS 1.02469e−4 native Y and maximum 5.09801e−3 Y;
all validation states contain negative outputs and 198,695 components are below
−1e−12. Rare/zero contamination, Q/Ye and A-weighted errors remain substantial
under the separate reported metrics. This is no claim of physically useful
compression. Numerical rank 157 and full-rank recovery do not provide closure.

Fresh-process reload and clean locked same-host reproduction pass with zero
reconstruction/report/projector differences; held-out mutation leaves fitting
unchanged. All source/array/file identities and numerical tolerances are distinct.
One environment failure after initial evaluation is retained. Its sole allowed
retry reused that basis; three total fits cover primary/refit/leakage. Original
failed-process stage timings/RSS are unavailable; total failed wall time and all
partial outputs/exception are preserved. No further retry or fit is authorized.

The [supplemental report](../../experiments/pca_reconstruction/supplement.json)
binds the per-state A-weighted RMS tails and separately measured JSON save costs
to the retained evaluation arrays, checked inputs and reporting source. The guide
records how to verify the supplement alongside the original campaign.

Public synthetic tests/CI require no private data. Local custodian access is
required for actual snapshots, histories, reconstructions and detailed reports;
redistribution rights remain unresolved. Intended use is only this finite
within-parent reconstruction diagnostic. It establishes no RHS, energy,
integration, physical trajectory accuracy, broader generalization or speedup.
Keep the frozen 2B MLP unchanged. No AE fitting or automatic 3B continuation.
Human diagnostic interpretation/merge acceptance and merged verification remain
pending; protocol review is not implementation review or merge approval.
