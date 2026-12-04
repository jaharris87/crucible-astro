# Composition reconstruction survey

[Issue #58](https://github.com/jaharris87/crucible-astro/issues/58) · 2026-12-03 ·
Literature evidence and a proposed experiment for human review.

**Recommendation.** Compare a log-sensitive loss with the same loss plus a
component-wise A-weighted term, using a nonnegative decoder and a matched
offset-log versus small floor-log encoder comparison. Then test whether soft
per-snapshot B and Q penalties improve inventory tails without degrading the
isotopes. Start at rank 16 with the 3B hidden layers. The evidence supports
testing these changes separately. It supplies no optimal floor, loss weight,
bottleneck size or acceptance tolerance for this nuclear benchmark.

## CRUCIBLE evidence and scope

The survey started from merged main `5cd227b667a38618c9d56fdb1b17f1a3feab37cc`.
[PR #57](https://github.com/jaharris87/crucible-astro/pull/57) was human-merged.
The merged tree and reviewed head `01e0c0845fb8680cbc8244d223db3ce1e069af4c`
both resolve to tree `a90680c2b398865590dde330fc7345ba9245615c`.
The merged [fast-checks job](https://github.com/jaharris87/crucible-astro/actions/runs/47239638951/job/144727730535)
passed on that commit. [Issue #56](https://github.com/jaharris87/crucible-astro/issues/56)
was open and had no final closeout receipt in its issue record when checked.
This survey leaves that issue with its own closeout.
[3A artifact card](../model-cards/pca_reconstruction_v0_1.md) ·
[3A experiment guide](../../experiments/pca_reconstruction/README.md) ·
[3B artifact card](../model-cards/ae_reconstruction_v0_1.md) ·
[3B experiment guide](../../experiments/ae_reconstruction/README.md)

- The [reproduced 3B result](2026-12-03-phase3b.md) had validation pooled native-Y
  RMS `1.93686e-3`, 141,392 raw negatives across all 3,220 states, and maximum
  `|ΔB| = 1.72553`, `|ΔQ| = 0.718281` and `|ΔYe| = 0.0662116`.
  Clamping negatives to zero left the displayed pooled RMS and worst B error
  unchanged. Positivity by itself would leave the dominant error mechanism
  unaddressed.
- The [3A rank-16 PCA](2026-11-30-phase3a.md) gave pooled RMS `1.02469e-4`.
  Its absolute RMS on exact zeros was `1.40893e-5` versus `1.19189e-11` for
  the AE, and on `0 < Y < 1e-12` was `1.96161e-5` versus `1.91698e-11`.
  The AE and PCA used different architecture, preprocessing and objective.
  No single cause can be inferred. Rank-32 PCA improved pooled RMS to
  `9.22228e-6` while 208,981 components were below `-1e-12`. The rank curve
  speaks to the native-Y linear approximation and still leaves a positivity
  and trace-fidelity problem.
- The exact [3A](../../experiments/pca_reconstruction/PROTOCOL.md) and
  [3B](../../experiments/ae_reconstruction/PROTOCOL.md) memberships are
  17,659 training states / 274 histories / 66 groups and
  3,220 validation states / 51 histories / 14 groups. Keep all 160 ordered
  native Y components. T9 and density remain external reporting variables.
  The finite, within-parent grouped comparison can expose reconstruction
  tradeoffs and variation across its held-out groups. Repeated use of these
  groups for checkpoint or method selection makes them development evidence.
  Two seeds measure a little optimizer sensitivity on the same data. Neither
  the states nor the seeds sample new astrophysical parents. The final test
  stays sealed. The [2B RHS result](2026-11-20-phase2b.md) addresses a different
  target. Reconstruction supplies no evidence for RHS closure, energy,
  integration, rollout, broader astrophysical generalization or solver speedup.
  [Validation boundaries](../science/VALIDATION.md#evaluation-ladder) ·
  [D-043](../DECISIONS.md#decision-d-043-pause-incomplete-2d-prepare-reconstruction-proposal) ·
  [D-044 and D-045](../DECISIONS.md#decision-d-044-reviewed-3a-pca-experiment-and-snapshot-only-exception)

## Primary evidence

The target column distinguishes an input snapshot, a finite update and a
representation used to evolve dynamics. Reported performance belongs to each
paper's network, split, target and metrics.

| Primary source and target | Network, transform and split | Architecture, objective and evidence |
| --- | --- | --- |
| Hix et al. (2007), **nuclear reduced dynamics with algebraic composition recovery** | Silicon burning and freezeout. The large- and small-group variants evolve 82 and 119 independent abundances, respectively. They recover dependent isotopes from focal species, free nucleons and thermodynamic conditions. The map is algebraic and uses no fitted preprocessing or data split. | Eqs. 5–10 and §5 compare implicit evolution and recovered mass fractions with the full network. In one normal freezeout case most species agree within 10% at 4 GK, some near A≈47 differ by up to 25% by 3.5 GK, and at 3 GK only dominant group abundances remain accurate. This supports regime-specific reporting and shows why a successful group sum can conceal bad isotope estimates. QSE needs physical conditions and near-equilibrium assumptions beyond this composition-only comparison. [Paper](https://doi.org/10.1086/520672) |
| Xiaoyu Zhang et al. (2025), **nuclear fixed-step prediction** | 3- and 13-species white-dwarf burning networks, with T, density and X inputs. Box–Cox on X with λ=0.1, finite endpoint at zero. Positive log-sampled starts, normalized and evolved with an ODE solver, then filtered by temperature gradient. §III describes z-scores across inputs and labels before describing a 90/10 split. A train-only fit, group separation and exact-zero treatment in code could not be confirmed. | GELU FFN, widths 1600/800/400, predicts ΔX at a specified fixed step. MAE plus a soft unit mass-sum term. Adam with two training stages and validation selection. Appendix A tests single steps. In 2D, the continuously used DNN oscillated and a temperature gate improved stability. The solver comparison includes fallback. Motivates multiscale coordinates and physical residuals. The floor-log contrast and rank remain open. The paper reports training/deployment code unavailable and the targeted source search found no verified release. [Paper §§III–IV and Appendix A](https://arxiv.org/html/2504.14180v2#S3) |
| Fan et al. (2022), **nuclear fixed-step prediction** | Three-isotope carbon-fusion flames in MAESTROeX. Two independently predicted species, with the third fixed for this reaction. T, density and energy use maximum-based scaling. Inverse log `-1/log(X)` competes with specialized physical-X weights near 0 and 0.5. §3 gives a 90/10 split of extracted flame data. No verified train-only scaling or general zero policy. | Tanh ResNets with output ReLU, MSE plus mass-sum and energy-sign penalties. Separate composition/energy networks improved the flame result. Both full-network scaling variants had flame-front oscillations, more pronounced for the weighted variant, although energy peak underestimation was smaller there (~4% vs ~11%). Smooth CELU could converge faster with no consistent accuracy advantage. Supports holding network and optimizer fixed when testing weighting. Its endpoint weights and skips do not define a CCSN AE. [Paper §§3–4](https://doi.org/10.3847/1538-4357/ac9a4b) |
| Pei Zhang & Sankaran (2022), **chemical snapshot reconstruction followed by separately fitted reduced dynamics** | Syngas perfectly stirred reactor (PSR), 11 chemical mass fractions plus temperature. Linear per-feature min–max from train to [−1,1], without a log or a reported zero floor. Random 70/15/15 state split from 1.63M states. The [author loader](https://zenodo.org/records/7141561/files/load_data_h5.py?download=1) reads stored train extrema and split indices. | Tanh 12→12→2→12→12 with linear code and tanh output. Eq. 7 combines scaled squared error and a soft chemical elemental penalty. The [released model](https://zenodo.org/records/7141561/files/AE_model.py?download=1) adds a batch maximum of the per-state maximum elemental relative errors. The paper shows strong in-distribution reconstruction and elevated errors near ignition or spurious fixed points in reduced dynamics. Useful precedent for measuring per-input residuals and reporting closure separately. Chemical elemental balances and the rank-2 result belong to this PSR. [Paper, pp. 7–10, 14, 19–20](https://doi.org/10.1615/JMachLearnModelComput.2022045133) |
| Pei Zhang et al. (2022), **chemical snapshot reconstruction and OOD detection** | Same syngas state type, steady PSR train and in-distribution evaluation, 3D combustion DNS as OOD. Min–max to [−1,1] using the full PSR dataset before splitting, with no log or special zero floor reported. | 12→12→2→12→12 tanh AE with linear code, scaled MSE plus a soft elemental penalty. Uncertainty intervals distinguished these PSR/DNS distributions better than a small deep ensemble. The paper reports much larger elemental errors on DNS and limited ensemble error discrimination. This supports distribution-stratified reporting. CRUCIBLE retains training-only fitting and the study supplies no nuclear OOD detector. [Paper §4.2, Figs. 1, 6–8](https://doi.org/10.3934/dcdss.2021138) |
| Grassi et al. (2022), **astrochemical reconstruction and jointly trained reduced dynamics** | OSU 29 species / 224 reactions, fixed 50 K, density and ionization, randomized initial mixtures. Solves in log10 number densities, initializing most species positive rather than reconstructing exact zeros. The paper describes 500 training and 50 test models. The pinned loader defaults to whole-model 90/9/remainder after computing a single global min and max over all loaded models. Those source defaults and the paper's counts are distinct. | ReLU 32/16/8 encoder, tanh code of 5, symmetric decoder with tanh output. Log-space reconstruction plus chain-rule losses and a latent mass penalty. The authors report dependence on initialization and loss weights and physical-unit errors too large to replace their solver. Their 65× result times BDF integrations at the two sizes. It supports seed replication and native-space tests. [Paper §§2.4, 3–4](https://doi.org/10.1051/0004-6361/202039956) · [Author source at 83300a1](https://bitbucket.org/tgrassi/latent_ode_paper/src/83300a1539d48910000ab46980ecc8dff0783db9/) |

The Grassi source details come from `chemistry/main.py:25–53`,
`autoencoder_plus/load_data.py:19–64`, `dnn.py:44–63` and `loss.py:35–56`.
The generator's starting values for C/O and number of generated models also
differ from the paper's narrative. The source was inspected statically.
The local Qiosk SiC reference is a distinct chemistry implementation.
`run_reduction.py:69–123` selects a fixed PCA encoder with a nonlinear decoder,
`reduction_models/autoencoder.py:80–179` exposes tanh/linear options and separate
normalized output-group losses, and `data_utils.py:331–355` uses bounds from all
loaded rows before splitting. These files illustrate fixed-encoder nonlinear
decoding and objective weighting. Preserve CRUCIBLE's train-only fitting and
one composition output. The [SiC paper](https://doi.org/10.1111/jace.70267) and
[Qiosk grounding](../../experiments/integration/GROUNDING.md) distinguish this
variant from Pei Zhang & Sankaran's nonlinear PSR AE and from Xiaoyu Zhang's
fixed-step nuclear model. No implementation was run.

### Search and gaps

On 2026-12-03, searched the web and literature index using the strings below.
Used the local reference locator, the workspace nucleosynthesis guide, and the
bibliography routes for equilibrium/reduction, AI nuclear networks and adjacent
methods. Read available author papers, then followed author code links for
consequential implementation details. The cited Pei papers and Fan/Hix papers
were available as local original PDFs. Publisher or author copies and versioned
code links identify the evidence. No private CRUCIBLE arrays were inspected.

- `astrophysical nuclear reaction network composition reconstruction autoencoder nucleosynthesis abundances low dimensional XNet Xiaoyu Zhang floor log`
- `"nucleosynthesis" "autoencoder" abundance reconstruction nuclear reaction networks`
- `nuclear reaction network abundance dimensionality reduction autoencoder nuclear astrophysics composition PCA moments nucleosynthesis`
- `Hix Khokhlov Wheeler Thielemann quasi equilibrium reduced nuclear reaction network silicon burning alpha 1998 2007`
- `Pei Zhang autoencoder chemical kinetics model reduction conservation Qiosk logarithm scaling reconstruction autoencoder`
- `"Reducing the complexity of chemical networks via interpretable autoencoders" Grassi github arxiv`
- `Xiaoyu Zhang DeePODE astrophysical nuclear reacting flows GitHub code Fan MAESTROeX machine learning reaction github`
- `neural networks hard conservation chemical kinetics atom balance positivity projection softmax Sturm Wexler`
- `NuGNN Kim Chung nuclear reaction network abundance prediction NuGNN Kim 2026 nuclear nucleosynthesis arxiv`

Included methods with a documented composition map, a relevant transform or
objective comparison, or evidence about where reduction fails. Stopped after
checking the competing methods that could change the proposed controls.
[NuGNN §3.2](https://arxiv.org/html/2606.04491v1) is the closest nuclear input
floor precedent found: it clips X at `1e-20` before logging for a 690-isotope
X-ray-burst update surrogate. It learns signed relative increments in that
setting. It offers no evidence that its floor separates zeros or benefits
snapshot decoding. Screened out [skeletal reduction](https://arxiv.org/abs/2404.17447)
as a comparator because it changes the reaction/species system, and
[CCSN progenitor emulation](https://arxiv.org/abs/2503.00115) because it predicts
evolution, with evaluation of bulk quantities. For the hard-constraint design,
[Sturm & Wexler §2](https://gmd.copernicus.org/articles/15/3417/2022/)
demonstrates a fixed stoichiometric flux-to-tendency map for photochemical
time steps. That map requires reaction/flux information and addresses chemical
atom balance. A snapshot projection here has a different feasible set and
must handle positivity separately.

The targeted search found no matched nuclear 160-isotope snapshot AE study of
floor versus offset, global versus species scaling, precision, physical loss
weights or rank. Fan's paper identifies simulator versions, but its exact
training implementation and scaling constants were not verified. The OOD
results above come from the paper. This is a focused search, with no claim
that every relevant study or implementation was found.

## Transforms and numerical policy to compare

Let `X_j = A_j Y_j` with fixed positive A in the native order. A floor-log uses
`log(max(Y_j,f_Y))` or `log(max(X_j,f_X))`. Zero and positive values below the
floor map to the same number, with a kink at the floor and derivative zero
below it. Above it, sensitivity is proportional to `1/Y_j` in native Y.
The transform loses the exact magnitude and zero label for that component
below the floor. A decoder may still infer some trace information from other
components. Report floor collisions separately from arithmetic underflow.

- **Y versus X.** With `f_X,j = A_j f_Y`, the logged X coordinate is the logged
  Y coordinate plus `log(A_j)`. Training-only per-species centering and the
  same scale rule cancel the shift up to floating-point effects. The inverse
  must divide by A for X. A single scalar `f_X` generally changes censoring
  to the species-dependent Y threshold `f_X/A_j`. Global centering also
  keeps the species shifts. A useful later X contrast would vary that
  censoring policy deliberately. A native-X squared error weights native-Y
  squared error by `A_j²` regardless of the encoder transform.
- **Offset and power alternatives.** The 3B `log1p(Y/ε)` distinguishes zero
  mathematically and is smooth with slope `1/(Y+ε)`, finite at zero. The
  unrestricted 3B inverse `ε expm1(q)` gives negative Y for negative q, with
  a lower bound near `-ε`. `log1p` and `expm1` reduce cancellation near
  zero. Intermediate `Y/ε` or `expm1(q)` can overflow even when another
  evaluation of the final expression is finite. Positive-power Box–Cox on X
  has endpoint `-1/λ` at zero for λ>0, but for `0<λ<1` the slope
  `X^(λ-1)` still diverges there. Its inverse requires `1+λq >= 0`.
  Finite precision can round distinct tiny values to the same endpoint.
  The power transform warrants a follow-up if floor censoring or log tails
  dominate. The nuclear fixed-step evidence gives no AE advantage for it.
- **Scaling.** Keep train-only per-species means and `s_j=max(population SD,1)`
  as in 3B for the proposed comparisons. For log-coordinate MSE, `1/s_j²`
  is an implicit weight. Per-species scales temper high-variance features
  and can amplify noisy rare features without a lower scale bound.
  A shared scale preserves the unstandardized relative dispersion across
  species. If needed, isolate scale with the same floor and species centers,
  replacing only the individual divisors with a single training-derived
  divisor while keeping the loss fixed. Store unrounded extrema/moments,
  constant-column policy and any range exceedance. Report untransformed
  physical errors regardless of scale.
- **Precision and inverse domain.** Binary32 smallest normal/subnormal are
  about `1.17549e-38` / `1.40130e-45`. Binary64 values are
  `2.22507e-308` / `4.94066e-324`. A candidate Y floor of `1e-30`
  is normal in both and has binary32 headroom even when divided by typical
  nuclear A. The exact floor is open. A subnormal can lose precision or be
  flushed to zero by a device/kernel, and a positive binary64 input may become
  zero on casting to binary32. Count the latter before the cast. Choose
  operation dtypes explicitly for casting, `A*Y`, floor/log, centering,
  de-standardization, exp and inverse A scaling. For natural exp, the
  logarithms of the largest finite values are about 88.72 and 709.78.
  The logs of the smallest subnormals are about −103.28 and −744.44.
  These are range landmarks, with actual overflow/round-to-zero boundaries
  depending on rounding, device and the arithmetic sequence. An intermediate
  exp can overflow before division by A. Test the actual kernels and check
  finite intermediate values as well as the final result. Probe exact zero,
  both sides of the floor, underflow, overflow and cast order on public inputs.
  [NumPy floating-point limits](https://numpy.org/doc/1.25/reference/generated/numpy.finfo.html) ·
  [CUDA subnormal behavior](https://docs.nvidia.com/cuda/archive/13.2.2/cuda-programming-guide/05-appendices/mathematical-functions.html)
- **Output.** Use decoded `exp(u)` of an unrestricted finite log-Y coordinate
  for the first comparison, permitting positive decoded Y below the input
  floor. Exp gives strict positivity in real arithmetic. Underflow can
  produce numerical zero. Exact zeros cannot otherwise be represented with
  this head. Report underflow, subfloor positives and errors on exact-zero
  and tiny references. A positive log head can also have weak physical-loss
  gradients for severely underpredicted species and amplify positive errors.
  A scaled softplus is a smooth alternative with a linear high-end response
  and a small-output precision/gradient issue of its own. ReLU can emit an
  exact zero with a kink and a dead negative region. Adding a positive minimum
  changes the physical output range and biases zero/tiny reconstruction.
  Leave that choice open. Avoid silent clipping. Save/report any separately
  declared projection as a second output. Future derivative work would need
  its own checks for the floor kink, near-zero slopes, output-domain
  boundaries and saturation.

## Physical objectives and constraints

For each input, compare `ΔY = Yhat - Y`, `ΔX = A*ΔY`,
`ΔB = A·ΔY` and `ΔQ = Z·ΔY`. Compute `Ye=Q/B` for each state
when B is finite and positive. The exact change is
`ΔYe = (ΔQ - Ye*ΔB)/Bhat` when both denominators are valid.
Baryon and charge residuals can cancel across isotopes. A native-Y term
prioritizes absolute molar abundance, and an A-weighted term prioritizes
absolute mass contribution by component. A log or floored relative term
helps expose trace errors, with an explicit denominator or smooth scale at
zero. Each term induces a different weighting. Report physical diagnostics
independently of the objective and use the snapshot's B and Q as targets.
Nuclear weak reactions can change Q and Ye over time, and the inventory
convention controls what B means. Use no fixed unit B or constant Ye as a
time-evolution rule. [CRUCIBLE scientific contract](../science/DESIGN.md#scientific-contract-before-a-model)

A finite soft penalty can reduce residuals while permitting violations,
especially in tails. A hard B-only construction can map simplex fractions
`p` to `Yhat_j=B_ref p_j/A_j`, conditional on the reference B being
available. Hard B and Q together require a feasible nonnegative vector
satisfying both equalities. With positive A and `B_ref>0`, the target
`Q_ref/B_ref` must lie in the convex hull of the represented `Z_j/A_j`
ratios. At an extreme, species outside that extreme require exact zeros.
A simple equality projection can create negatives. A joint constrained
projection requires a distance/weight choice, explicit boundary/infeasibility
handling, finite precision tolerances and measured solve cost. Clamping
after balancing can break the equalities. Matching both moments still allows
wrong isotopes. Passing per-input B/Q directly to the decoder bypasses the
code unless those coordinates are explicitly counted in the representation.
Defer a hard guarantee unless there is an accepted side-information or
latent-coordinate contract. Diagnose residuals before and after any later
projection with the same physical metrics.

## Ranked controlled comparisons

Use four prespecified configurations, all with the same positive exp output,
rank-16 3B widths/activations, and matched seeds and batches. The historical
3B signed inverse and native-Y PCA remain reference results. The positive
readout is a shared design choice to avoid negative native abundances, and
this matrix has no paired estimate of its effect. For all four configurations
let `Llog` be squared error of `log1p(Y/1e-10)` divided by the squared 3B-style
training species scales of that target on both sides, then averaged across
species and rows. All arms use the same loss zero convention. This log term
intentionally softens distinctions far below the loss offset. Trace performance
there is an evaluation question. The contrasts are local to the specified
controls. The matrix omits the floor-by-loss interaction and leaves a full
factorial design for a separate decision if that interaction matters.

| Priority and comparison | What it isolates and what would count against it |
| --- | --- |
| **1. Physical component loss**, floor-log encoder with `Llog + LX` versus the same encoder with `Llog` (C vs B). | `LX` is row/species mean squared ΔX divided by a single squared training-only RMS of X (positive denominator checked). The large-component failures in 3B and the nuclear fixed-step weighting results motivate the comparison. Equal coefficients after this scaling are a testable judgment. Lack of recurrent pooled and groupwise native-Y/A-weighted improvement, or worsened trace or tail errors that exceed the predeclared margins, argues against that weighting. |
| **2. Small input floor**, floor-log(Y) versus offset-log(Y) with `ε=1e-10` (B vs A). Both use `Llog`. | Changes the input coordinate and its train-only recentering/rescaling alone. A tentative normal floor of `1e-30` exposes more decades. Nuclear floor use and astrochemical log coordinates support plausibility, with weak direct evidence at these settings. More error on positives near/below the floor, worse zero leakage or unreliable/expensive arithmetic counts against the tested policy. This compares each complete preprocessing choice, including its near-zero scale. It does not estimate a universal floor effect. |
| **3. Soft inventories**, add squared per-input ΔB and ΔQ terms to C (D vs C). | Normalize each residual by the corresponding positive training RMS of the reference moment, then average over rows. Start with coefficient one per normalized term. Report Ye with invalid denominators, and use B/Q terms without an additional correlated Ye penalty in this contrast. Fan and Pei Zhang motivate the idea of measuring balance errors in the objective. The weights and use of per-input nuclear moments are CRUCIBLE judgments. No consistent reduction in B/Q tails, worse Ye, or deterioration in isotope errors beyond margins counts against these penalties. |

Hold the 3B `160→64→32→16→32→64→160` widths and tanh hidden activations,
keeping the bottleneck and the final affine before exp linear. Start from
the same seeded affine weights across each paired comparison. A shared
training-derived log abundance intercept at the output can keep initial
predictions at plausible species scales. For example,
`u_j = log(mean_train(Y_j) + 1e-10) + v_j` with the same random initialization
of residual affine outputs `v_j` in every arm. This offset initializes and
centers the output, with no minimum. Smoothness is useful for later derivative
questions. Tanh can saturate, and the literature gives no settled advantage
over GELU or CELU here. Keep fixed Adam `1e-3` and the 3B batch size 256. Use
each training row once per epoch. Unequal history lengths then imply unequal
training mass across histories. Report equal-history and history-first
equal-group metrics. A future matched weighting contrast could give each
group equal mass, then each history in that group equal mass, then the
history's rows equal shares. No oversampling or adaptive stratum weights in
this matrix. Their effects on sparse/noisy tails remain open.

Defer extra widths/depths, smoother alternatives and residual blocks. The
3A rank curve makes 16 versus 32 the next capacity contrast if finite,
well-optimized rank-16 candidates plateau or leave consistent group errors.
Hold the transform, objective and non-latent widths fixed, and report the added
parameters and cost. Improvement only on training data or negligible gain
for both seeds would count against spending more latent coordinates. To test
decoder width instead, hold rank and encoder fixed. Same-width residual
blocks confined to an encoder or decoder may help a deeper model optimize.
An encoder-to-decoder shortcut from the input or a pre-bottleneck layer would
carry extra information. Fan's residual networks and Pei Zhang's capacity
exploration do not isolate these effects in a snapshot AE. If learning curves
remain steep at the cap, compare a predeclared schedule or longer same-config
budget in a separate decision before diagnosing a capacity limit.

## Decision packet for a separate follow-up

**Recommended option.** Review a concrete four-configuration snapshot-only
protocol using the matrix above. Freeze one floor, the output domain and
underflow policy, train-derived denominators and loss weights, comparisons,
and physical screening margins before fitting. Accept exact train/validation
state use and a new purpose-specific representation-only dependency exception
explicitly with that protocol. D-044 and D-045 apply to their original runs.
An alternative is to review a smaller A/B-only protocol if transform
uncertainty takes precedence. Deferral preserves the survey and all frozen
evidence. The exact floor, coefficients and margins remain proposed choices.

- **Budget.** Four configurations × two fixed paired seed sets (for example
  initialization/shuffle `20261203/20261204` and `20261205/20261206`) gives
  eight planned fits. Train in locked deterministic CPU float64 for a fixed
  300 epochs, with epoch 300 evaluated for every arm and training traces
  retained. Use public float32/float64 arithmetic probes before any fit.
  Record divergence or nonfinite failure and stop for disposition rather
  than continuing from a different checkpoint. Use one fresh-process reload
  per fit with no training and one same-host clean locked refit of a
  predeclared arm/seed (D, first seed). Adopt the 3B reload/refit tolerances
  where applicable and bind identical preprocessing, source, species, ordered
  inputs, environment and epoch. A sole documented implementation/environment
  replacement would cap fit starts at ten including failures. Poor results
  trigger interpretation, with no extra fits. Refitting one configuration
  establishes numerical reproduction for that configuration.
- **Evidence and decision rule.** Compare paired seed deltas with the unchanged
  3A/3B definitions and populations. Report pooled/history/group native-Y,
  A-weighted errors, species and sign diagnostics, p50/p90/p99/max tails,
  zero/tiny reference bins and floor collisions, underflow, B/Q/Ye residuals
  and undefined values, and T9/density/training-envelope strata. Keep per-history
  identities local. As a proposed development screen, look for at least 10%
  improvement on both seeds in history-first equal-group native-Y RMS for C
  versus B and in p99 absolute B and Q residuals for D versus C, with no more
  than 10% regression in the other bulk RMS and inventory-tail metrics.
  Also set absolute trace-error and worst-group allowances in the accepted
  protocol, informed by the frozen 3A/3B errors. Require finite outputs and
  positive decoded B on every checked state. For B versus A use the full
  species/trace and bulk tradeoff and prefer the floor only if it consistently
  improves a preregistered trace or bulk outcome within those safeguards.
  Treat opposing seed effects or competing metrics as inconclusive with
  explicit tradeoffs. These screens are proposed development judgments and
  carry no physical tolerance or qualification.
- **Cost.** Record parameter count, train and reconstruction timings including
  transform/inverse, same batch sizes and threads, reload and refit time,
  peak memory and artifact size. The 3B primary/refit training costs were
  21.88/21.62 s on its recorded host, with primary validation encode and
  decode/inverse medians 2.14/3.86 ms for 3,220 states. These are planning
  context and this survey predicts no matched-accuracy speedup.

This packet ends at a human decision on a later protocol. Issue #58 authorizes
the literature and documentation work. A new fit, producer call, final-test
evaluation, data/model release, reduced RHS, integration or rollout requires
separate authority. 2D remains paused.
