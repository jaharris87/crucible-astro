# Phase 3A protocol v2 — centered native-Y PCA diagnostic

**Proposed for one decision, 2026-11-30; governing issue [#54](https://github.com/jaharris87/crucible-astro/issues/54). No fit authorized yet.**
Accept this exact protocol and its representation-only snapshot-use/dependency
exception together after independent review. Planning structure is already
accepted through [PR #53](https://github.com/jaharris87/crucible-astro/pull/53)
at `853a0075ba6070844711bf4784401403ad736ead` and its
[closeout](https://github.com/jaharris87/crucible-astro/issues/52#issuecomment-7289487307).

## Question, scope and grounding

How well does one pooled, centered, Euclidean PCA basis preserve the 160 native
molar abundances in these finite training/validation snapshots, and which species,
histories and constraints does truncation damage? This is an affine reconstruction
diagnostic in physical Y, not kinetics learning, trajectory qualification or
proof of scientifically adequate compression. Explained variance depends on the
chosen coordinates. Poor reconstruction is a valid descriptive outcome.

Recommend **no species scaling or logarithm**: optimize ordinary squared native-Y
error with the smallest map, exposing its dominant-abundance bias through explicit
rare-species reporting. This does not claim that small species are unimportant.
No preprocessing comparison, AE, learned decoder, RHS target/use, integration,
producer evaluation, final-test outcome, data/model release or Phase 2E.

[Qiosk grounding](../integration/GROUNDING.md) separates representation, one
vector kinetics source and integration. Targeted source checks confirm Qiosk
`autoencoder.py:130–140` uses full-SVD training-input PCA, and
`chemsource_data_prepare.py:111–126` includes the mean in its affine map. Its
all-data min/max normalization and chemical heads/conversions are not adopted.
Pei Zhang, Ramanuj & Sankaran ([DOI](https://doi.org/10.1111/jace.70267)), PDF p.5
Eqs.4–5 and p.7 Eq.6, distinguish PCA coordinates, nonlinear reconstruction and
source learning; their normalized score selects no nuclear threshold. Pei Zhang &
Sankaran ([DOI](https://doi.org/10.1615/JMachLearnModelComput.2022045133)), PDF
pp.6–7, distinguish encoding/decoding from reduced evolution. Xiaoyu Zhang et al.
([DOI](https://doi.org/10.3847/1538-4357/adf331)), PDF p.3, instead predict fixed-step
mass-fraction increments with Box–Cox preprocessing. These are distinct groups
and targets, not prescriptions for 3A. Original PDFs were selectively checked;
private extraction/source identities stay local. Existing historical reviews
are not relabeled as reviews of this protocol.

## Permitted inputs and roles

Use only `load_benchmark("ccsn-primary-native-rhs-pointwise", "0.1.0",
use="state_training", split=..., config=local_access)` for train/validation.
The immutable loader checks all roles structurally; no test split is returned,
transformed, scored or inspected for performance. Ignore returned RHS values.
Do not alter loader identities, eligibility, original masks, membership or inputs.
Snapshot reconstruction ahead of unfinished 2D/2E is the requested **3A-only**
dependency exception; it qualifies no trajectory or new scientific application.

| Identity | SHA256 / count |
| --- | --- |
| Overlay | `e1bcd8b3cceabf252c1307ad008cdbc4a1da1cd556e84bf923d742ce3cf2ce0c` |
| Payload | `f4171d1600586f28b4a514071c8c029d1a84c7634f9f11ae8a6b4b25c6a0c980` |
| Membership | `f5a99420101fb7b73e94d481d64aab2c279a5f04915d76f20b84edd2b98bdd3a` |
| State/RHS eligibility | `9e135890f3ef34444a737475415b9e7d1d5fe861adbcda90c1297740bd2da2ad` |
| Ordered species, canonical compact sorted-key UTF-8 JSON | `762ae10a75a37493d279fd421a0c78ce71d322c4c2193a3ef883a1d8dfa4f3ad` |
| Train ordered record-list JSON, same encoding | `59148dfa608fd227ac1501371c11d0f7c0739c18160a130980ef5d8031d751ef` |
| Validation ordered record-list JSON | `7065b0b8731f4c5569df0ecfc68dd2d258f9e6c175895cf545e6beb7375ce543` |
| Train | 17,659 states / 274 histories / 66 operational groups |
| Validation | 3,220 states / 51 histories / 14 operational groups |

The complete qualified view has 24,314 states / 380 histories. Preserve all 160
species in exact native order, zeros and constants included. Units are
`molar_abundance_Y`. T9/rho are external conditions used only for reporting strata;
neither they nor Ye, time, IDs or groups enter the representation. Existing fixed
memberships only: no resplitting, history selection or successful-case filtering.
Train fits every parameter. Validation is descriptive only and cannot choose the
basis, preprocessing, ranks or recommendation. One parent, operational groups,
correlation and finite support limit inference. See the [qualified card](../../docs/data-cards/genesis_datacard_ccsn_native_pointwise_qualified_v0_1.md).

## Complete map, fit and ranks

For row vectors, training mean `mu = sum_rows(Y)/Ntrain`, preprocessing
`x = Y - mu`, inverse `Y = x + mu`; scale is identically one for every species.
Zeros need no offset. Preserve exactly constant columns without division or
removal; report their identities and held-out departures. Do not clip, floor,
normalize, project onto constraints or change species. Reject malformed shapes,
nonfinite inputs, negative input Y and nonpositive input baryon inventory; fail
the attempt rather than drop rows. Encoder supports finite nonnegative native-Y
states; latent coordinates and decoded outputs are unrestricted finite reals.
Numerical nonfiniteness is a mandatory failure; finite negative outputs are results.

Use pinned project NumPy/SciPy, CPU float64, `scipy.linalg.svd(x,
full_matrices=False, lapack_driver="gesdd", check_finite=True)`, single BLAS thread
via process environment before imports. No covariance normal equations, whitening,
randomization, batching approximation or stochastic seed. Ordinary pooled fitting
weights each training row equally. Save all 160 singular values and right singular
vectors from **one** fit; ranks are truncations of that basis, not separate fits.
Sign convention may make each component's largest-absolute loading positive
(lowest species index breaks exact ties); signs do not define equivalence.

**Fixed ranks: `[0, 2, 4, 8, 16, 32, 64, 160]`.** Zero is the training-mean control;
160 is the full-basis numerical control, not compression. With `V_k` the first k
right-singular-vector rows:

`z_k = E_k(Y) = (Y - mu) @ V_k.T`

`Yhat_k = D_k(z_k) = z_k @ V_k + mu`.

The encoder is affine in physical Y; the decoder spans the affine plane through
mu. No log-coordinate linearity claim. Explained variance is `sum(s[:k]^2) /
sum(s^2)` (report undefined if total variance is zero). Descriptive recommendation:
smallest listed k in 2–64 reaching **0.999 training explained variance**; otherwise
report no compressed rank reaching this rule. If total variance is zero recommend
rank 0. This is a native-Y variance heuristic for a future 3B proposal, not a
rare-species, physical-quality or dynamics acceptance threshold. Report all ranks
regardless. Flag numerical rank using `max(Ntrain,160)*eps*s[0]`, and relative
spectral gaps at declared cuts; no new rank may be inserted after outcomes.

## Reconstruction and constraint reporting

Let `e=Yhat-Y`, `M=160`, `q_r=mean_species(e_r^2)`. Report signed bias, MAE, MSE
and RMS in native Y, plus maximum absolute error. Pooled MSE is `mean_rows(q)`;
equal-history MSE averages each history's row-mean q equally; equal-group MSE
first averages histories within each group, then groups equally. RMS is sqrt of
these MSEs, never a mean of RMS values. MAE/bias use analogous weights. These
reporting weights do not change the PCA fit. Each stratum includes actual counts;
empty denominators give null plus an explicit reason, never zero. No inferred
independence or confidence interval claim.

For every rank/split retain per-species bias/MAE/RMS/max; per-state RMS/max;
all-history and all-group summaries; pooled component |e| and state RMS quantiles
50/90/99/100 using NumPy `method="linear"`; the five worst histories by RMS and
by max (numeric history ID tie-break). Private detailed tables keep exact IDs.
Report component errors by reference-Y bins: exact zero, `(0,1e-12)`,
`[1e-12,1e-6)`, `[1e-6,infinity)`; zero and tiny species remain visible.
Supplementary floored relative error is `abs(e)/max(Y,1e-12)` with this fixed
reporting-only denominator, including zeros; report RMS/quantiles/max and counts
at/below the floor. The floor stabilizes a descriptive ratio, is not a physical
allowance and never changes inputs or reconstructions. No log metric is used
because decoded negatives have no ordinary real log.

Report category and marginal regime summaries (no Cartesian matrix): T9 bins
`[0,1),[1,3),[3,5),[5,infinity)` GK; rho bins
`(0,1e6),[1e6,1e8),[1e8,infinity)` g/cm^3; and validation rows inside/outside any
training species' component envelope. These are descriptive strata, not qualified
physical boundaries; train envelopes do not filter inputs. Within each stratum
use the same pooled/history/group formulas on its contributing rows/histories.

Native source `xnet_abundances.f90:22–52`, SHA256
`68bb4ada6833dc1bac3e4479d180b000d1eeee413e085e08fef1b6d9ea3dbdd5`
(matches reference bindings), defines `B=sum(A*Y)`, `Q=sum(Z*Y)`, `Ye=Q/B`.
Compare every reconstructed B and Q with **its input**, not unit B or fixed Q.
Report signed/absolute B and Q residual means, RMS/tails/max; B relative residual
uses that input's strictly positive B. Report Ye residuals where reconstructed
B>0 and Q/B is finite, count B<=0/nonfinite denominators and Ye outside [0,1]
explicitly; include out-of-range finite Ye in residuals rather than exclude it.
Input invalid Ye is a failed input. Report exact `<0` component/state counts,
minimum Yhat and negative magnitude; also count values below `-1e-12` to separate
roundoff-sized from larger negatives without modifying either. Report input
negativity too. Supplementary `mean_species((A*e)^2)` RMS and `sum_species(abs(A*e))`
per-state distributions describe mass-fraction sensitivity under verified X=A*Y;
they do not replace native-Y headlines or assume normalized B. No constant charge,
energy, RHS or trajectory claim follows.

## Numerical acceptance, reproduction and bounded execution

Software gates, separate from descriptive quality: finite parameters/outputs;
max-absolute `V@V.T-I <= 1e-12`; rank-160 reconstruction max error
`<=1e-12*max(1,max(abs(Y)))` per split; training pooled squared residuals match
`sum(s[k:]^2)/(Ntrain*160)` within `rtol=1e-8, atol=1e-24`; training MSE is
nonincreasing with tolerance `1e-24`. On **training rows only**, features constant
in training decode to their training mean within the rank-160 bound. Held-out
departures use the ordinary rank-specific map, including full-rank recovery;
never replace them with training means. Report numerical exceptions/underflow counts
rather than erase tiny reference values. No reconstruction-quality pass threshold.

Run one primary fit/evaluation of all ranks, one fresh-process verified artifact
reload/evaluation, and one clean checkout/fresh locked noneditable same-host
refit/evaluation. Reload requires identical saved array dtypes/shapes/bytes;
NPZ archive/JSON file identity is separately SHA256-bound. Compare means/singular
values at `rtol=1e-10, atol=1e-14`, each retained projector at max error `1e-10`,
and every rank's reconstructions at max error `1e-12*max(1,max(abs(Y)))`.
Numerical metric fields use `rtol=1e-8, atol=1e-12`; exact identities/population
counts must match. Exact sign-sensitive component bytes are not a refit gate.
For near-degenerate cuts (adjacent singular-value gap <= `1e-10*s[0]`), report
ambiguity; rotations within the same retained space are equivalent. A changed
truncated projector cannot pass from matching singular values alone. Report
exact-negativity count differences caused solely by values within +/-1e-12 as
boundary-sensitive with both counts; larger-negativity and invalid-Ye counts must
match. Preserve all differences; a violated mandatory bound stops completion.
Cross-platform bit identity and cold-network reproduction are unclaimed.

Synthetic public checks: independently known affine mean/inverse, rank-one and
orthogonal spectra/subspace oracles, rank-0/full controls, constant features
(including a train-constant feature changed in validation and preserved at full rank),
invalid shapes/domains, no hidden projection, held-out mutation with training
fixed, sign/retained-degenerate-rotation invariance, persistence corruption/order
rejection and fresh-process reload. Actual held-out-independence probe changes
validation values only in memory and reuses fixed training to fit once more;
compare fitted mean/spectrum/projectors, not validation quality. This probe is
a third fit for leakage verification, not another scientific candidate.

**Bound:** three planned training-only fit roles (primary, clean reproduction,
leakage probe), with primary/reload/clean evaluation only at the eight fixed ranks.
Every invoked fit counts, including interrupted/failed invocations. One same-
configuration retry total may replace a failed primary, clean-refit or leakage
role solely after a documented implementation/environment cause is fixed and
synthetic checks pass: **at most four fit invocations overall, counting failures**.
A failed evaluation should reload an already valid saved basis rather than refit;
that retry consumes the same single allowance. A second failed invocation stops.
No retry for poor reconstruction, finite constraint violations or favorable rank
selection. Retain all attempts/exceptions/partial files/retry reasons. Any
scientific map/rank/input/metric/tolerance change, fit beyond these roles plus the
sole replacement, or further retry requires a new identified decision. Numerical
nonfiniteness or failed mandatory checks stop execution and diagnosis comes first;
only a demonstrated implementation/environment cause permits the one retry.
Missing/corrupt bindings, invalid inputs, unresolved reproduction differences or
authority ambiguity stop with the exact gap; they cannot be waived as quality.

## Artifacts, costs and delivery

Use ordinary functions, small records and one runner, no framework/registry.
Reuse the checked loader and simple numeric NPZ/JSON boundaries. New private
output directories are append-only per attempt; never overwrite accepted files.
Save numeric-only NPZ (allow_pickle=False on load) for mean, full basis/spectrum,
constants and each rank's latents/reconstructions; JSON for exact protocol/source/
lock/software/hardware, input/species/membership hashes, numerical settings,
metrics, failures and SHA256/size manifests. Full IDs, states, paths and detailed
history/reconstruction tables stay ignored/local. Publish sanitized aggregates,
artifact digests/sizes, reconstruction report, artifact card and runnable guide.
Pin the executed source commit and exact config before execution, then bind actual
artifact identities. Do not rewrite historical source/model/data cards as new evidence.

Measure wall time separately for checked loading, preprocessing/SVD, encoding,
decoding, reporting, saving and verified reload; record peak process RSS and actual
hardware/library/BLAS/thread settings. One batch timing per split/rank plus three
repeat timings of encode/decode on the same arrays for median/range; no extra fit
or selection. This is cost evidence, not speedup. Expected local CPU campaign:
minutes, roughly <4 GiB peak, <500 MiB artifacts including reproduction; these are
estimates, not replacement resource caps. Keep all failed attempt costs.

Finish via self-review, one draft PR, fresh exact-candidate independent Sol High
review/repairs, passing relevant project checks/CI, explicit human interpretation
acceptance and merge decision, and merged-result verification. Report what PCA
retains/loses and unresolved constraints; recommend the next bounded AE proposal
without fitting it. 2D stays paused; #44, PR #51 and milestone #3 remain open.
