# D-040 correction-controlled trajectory guide

The maintainer [accepted the protocol and conditional producer scope](https://github.com/jaharris87/crucible-astro/issues/44#issuecomment-7140960473)
on 2026-11-24. The [frozen protocol](CORRECTION_PROTOCOL.md), SHA256
`a7eac47716dc710780469b4f107adec59e3fd6e60d435cd62ef60560f13be0a8`,
is controlling. Fresh exact-candidate implementation review must pass before any
native build, compiled fixture or physical evaluation. This guide records the
procedure; implementation and public synthetic tests establish no trajectory
result or reference acceptance. Human reference/final acceptance and merge remain
separate. Stop before Phase 2E.

The numerical RHS remains `native-XNet-b64-productsum113-b64-v1`; binary64 Y,
forcing, physics, inputs and global convergence gates stay fixed. Only the local
nonlinear stopping rule changes: two consecutive **raw** A-weighted corrections
must pass under the same current weights, with all other gates passing. Standard
correction controls are `(1e-15,1e-13)`; tight controls are `(1e-16,1e-14)`.
Residual reporting always uses the original `(1e-13,1e-11)` weights. A large raw
residual remains visible and does not retrospectively change D-036/D-039 outcomes.
There is no local truncation-error controller, training or physical-accuracy claim.

## Accepted D-041 human-pause continuation

The maintainer [accepted D-041](https://github.com/jaharris87/crucible-astro/issues/44#issuecomment-7282128878)
after [independent protocol review](https://github.com/jaharris87/crucible-astro/issues/44#issuecomment-7282118622).
The exact [addendum](PAUSE_RESUMPTION.md), SHA256
`175b75366ce81bc74f54440e150492a3c3843cba1925a888d568dff10acb21e0`,
controls this continuation. The later sections retain D-040's original procedure;
**do not rebuild A, rerun its compiled fixtures or use its infrastructure restart**.
The human replacement consumes A's restart allowance. Further A interruption
requires a new decision. B retains one infrastructure restart and its original
conditional fresh-build sequence. Exact host implementation review precedes any
producer execution.

Use a clean committed host checkout at the exact independently reviewed revision.
Keep that checkout/revision available for B staging: both builds must use the
identical host-extension receipt, including commit, tree, diff and file hashes.
These host identities do not replace frozen physical commit
`dd07cc1194ffe4771e900678f1de636152876bfd`. All 148 original immutable files and
original prepared/campaign/attempt receipt bytes stay preserved. The new host
extension runs separately from the staged old scripts.

First independently establish terminal producer/controller state and collect a
fresh read-only actual-execution-host proof with the original frozen collector.
The existing historical pause proof remains preserved. Keep the new proof's
explicit SHA256. Staging can run on the analysis host: it verifies saved actual-host
evidence without remapping vendor paths, compiling or calling the producer.
Execution independently rechecks all live build/library identities before a call.

```sh
.venv/bin/python -B experiments/trajectory_reference/correction_continuation.py stage-A \
  /absolute/reviewed-host-checkout /absolute/private/unchanged-paused-A \
  /absolute/private/new-continuation-A \
  --archive /absolute/private/unchanged-paused-raw-archive.tar.gz \
  --host-proof /absolute/private/fresh-actual-host-proof.json \
  --host-proof-sha EXACT_PROOF_SHA256 --quiescent
sha256sum /absolute/private/new-continuation-A/human-pause.json
```

The destination must not exist. This copies the full original campaign with
relative runtime symlinks preserved; no hard links or original-directory writes.
`continuation-original/` retains original preparation/campaign/pending receipts
and the pre-resumption host proof, plus an unchanged copy of the approved archive.
Staging verifies its exact SHA256 and compares every archived partial-process file
and symlink with the supplied original, including completed attempt metadata.
Final verification repeats this archive
binding. `human-pause.json` binds the actual acceptance,
pause/archive identity, original native executable/path, receipts, partial bytes
and reviewed extension. `host-extension.json` binds the exact enumerated host file
closure under `host-extension/`; original staged host files remain unchanged.
The public entry refuses any checkpoint other than the approved one.

Within the accepted allocation and unchanged original module/thread environment,
run the separately staged host controller. No A build command belongs here:

```sh
python3 -S -B /absolute/private/new-continuation-A/host-extension/experiments/trajectory_reference/correction_campaign.py \
  execute /absolute/private/new-continuation-A --srun \
  --human-pause-sha EXACT_HUMAN_PAUSE_RECEIPT_SHA256
```

The runner verifies saved prerequisite evidence through the unchanged precision
gate without executing fixtures. It reuses both completed controls and development
L0, preserves validation's stale RUNNING attempt byte-for-byte under `interrupted/`,
and starts validation L0 from its identical original t0 input in a fresh directory.
At most seventeen A processes remain. Every original joint numerical gate applies.
A second run or infrastructure-restart request refuses rather than repeating work.

Missing interrupted final counter JSON remains missing. The retained native
counter stream supplies a separately labelled last-complete-row lower bound;
probe/RHS counts also provide a lower bound on guarded requests. Partial trailing
bytes, unavailable guarded totals and unknown unflushed work remain explicit.
The original stale `call_accounting_complete` value stays in the original receipt;
new accounting is incomplete for the interruption even if replacement qualifies.

After the campaign stops and producer/controller quiescence is independently
verified, collect a new terminal proof with the external collector. The old proof
binds the old campaign and cannot stand in for this receipt:

```sh
python3 -S -B /absolute/private/new-continuation-A/host-extension/experiments/trajectory_reference/correction_host_identities.py \
  /absolute/private/new-continuation-A \
  /absolute/private/new-continuation-A/host-identity-verification.json --quiescent
```

For portable analysis, set `PYTHONPATH` to the staged host extension's `src`
directory (or use an installed package with exactly matching source digests).
The reporter checks imported artifact/metric source identities. Use an environment
with the locked numerical dependencies; save and reload are separate processes:

```sh
PYTHONPATH=/absolute/private/new-continuation-A/host-extension/src .venv/bin/python -B \
  /absolute/private/new-continuation-A/host-extension/experiments/trajectory_reference/correction_report.py \
  analyze /absolute/private/new-continuation-A /absolute/private/A-verification.json \
  --host-identity-sha EXACT_TERMINAL_HOST_PROOF_SHA256
PYTHONPATH=/absolute/private/new-continuation-A/host-extension/src .venv/bin/python -B \
  /absolute/private/new-continuation-A/host-extension/experiments/trajectory_reference/correction_report.py \
  reload /absolute/private/new-continuation-A /absolute/private/A-verification.json \
  --host-identity-sha EXACT_TERMINAL_HOST_PROOF_SHA256
```

Only a qualifying A release permits B. Run the unchanged B preparation command
below **from a separate clean frozen `dd07cc1` checkout using its original helper**,
with `--source-root` pointing to that frozen checkout and `--build-a` pointing to
the new completed A copy. Do not prepare B from the newer host-extension commit.
Then stage the same external host revision before its fresh build:

```sh
.venv/bin/python -B experiments/trajectory_reference/correction_continuation.py stage-B \
  /absolute/reviewed-host-checkout /absolute/private/fresh-B \
  --build-a /absolute/private/new-continuation-A
```

B's original preparation and frozen native closure remain unchanged. Its host
receipt must equal A's exactly; A-only pause provenance is not copied into B.
Build B once through its original recipe, then use B's external controller,
collector and reporter paths for execution/analysis/reload. Omit `--human-pause-sha`
for B. Its optional infrastructure restart keeps the original reason argument.
The final comparison uses either staged external reporter with A and B roots and
their respective terminal proof hashes. Host, native, input and numerical
reproduction checks remain exact. No new source, model, reference acceptance,
merge or Phase 2E authority follows from staging or successful serialization.

## Offline preparation

Use the locked noneditable installation in [Contributing](../../CONTRIBUTING.md)
and a clean, committed implementation checkout. Keep private configurations and
artifacts outside Git. The D-040 preparation config has exactly:

```json
{
  "trajectory_prepare_config": "/absolute/private/original-prepare-config.json",
  "assembly_root": "/absolute/private/completed-d039-directory"
}
```

The first file is the unchanged original resolver with `annex`, `benchmark_access`
and `source_config`. The second locates completed D-039 raw evidence with the
accepted preparation/campaign hashes, not a new evaluation. The qualified loader
checks the exact original development/validation initial records, species and
D-019 F. Original annex, both input NPZs, producer sources/tables and retained
D-039 initial original/variant workspaces are hash-bound. No final-test input is
selected or inspected.

```sh
.venv/bin/python -B experiments/trajectory_reference/correction_campaign.py prepare \
  /absolute/private/correction-prepare-config.json \
  /absolute/private/correction-build-A --source-root "$PWD"
```

Preparation never builds or evaluates a producer. It stages original sources
read-only, separate adaptations/diffs, committed source/tree identity, a diff from
D-039 physical source `245ed9525ee9877653beab80eaf91bdd5493800c`, original private
annex/inputs and the complete host checker dependency closure. The reused original
helper plan is retained under `preparation-history/` as an offline-only receipt;
it grants no historical process authority. New wire inputs change only the two
correction-control fields relative to the corresponding original wires.

The actual plan has twenty processes per build: two initial controls, twelve
trajectories and six diagnostics. The 5 ms/10 ms diagnostic inputs do not exist
at preparation. The runner extracts their exact Y bytes only from a successful
L3 standard trajectory, records the source accepted-stream hash, attempt identity,
row, time bits, Y hash and new input hash, then invokes the diagnostic process.
It neither extrapolates nor makes an extra physical call to freeze these states.

Retain every failed preparation/build and its reason. Transfer complete staged
directories to new private execution-host locations; do not reuse old objects or
executables. The two planned fresh builds and at most two total prephysical
replacement builds are a lead-owned audited allowance, not an automatic loop.
A successful build stopped by preflight consumes a build attempt. No source
repair/rebuild after physical work in that build is authorized.

## Reviewed host execution

After the exact implementation review, use the pinned Intel 2025.3,
PrgEnv-intel 8.7.0, Cray parallel HDF5 1.14.3.9 environment and sequential MKL.
The build records source/compiler/module/environment/executable/library identities.
Only the 113-bit assembly module adds `-fp-model strict`; the native source flags
remain `-g -O0 -traceback -qopenmp-stubs -real-size 64 -integer-size 32`.

Within the accepted allocation:

```sh
module load cpu intel/2025.3 PrgEnv-intel/8.7.0 cray-hdf5-parallel/1.14.3.9
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
bash /absolute/private/correction-build-A/bundle/build.sh
python3 -S -B /absolute/private/correction-build-A/correction_campaign.py \
  execute /absolute/private/correction-build-A --srun
```

The caller runs the build separately. The runner never starts a compiler. All
sixteen prior compiled prerequisites and eight focused correction fixtures must
pass before the two initial controls. Controls require original D-019 and retained
D-039 original/variant bits, coefficients, moments, static maps, IEEE evidence and
exact-arithmetic checks; native `SUCCESS` alone cannot pass them.

The fixed sequence is both L0 standards; both L0 tights and their joint pilot
separation gate; both L1 standards; both L2 standards; both L3 standards; both L3
tights and four-level/global separation gates; then six frozen-state diagnostics.
An ordinary numerical failure completes the other case in that stage and stops
dependent stages. Identity, corruption, nonfinite or forensic failures stop
immediately. Every dependent plan remains explicitly conditionally unattempted.
No failed case is excluded, and no mesh/tolerance/factor change is an automatic
repair. Each completed named process needs complete consistent counters.

The ten native attempts and thirty Newton iterations apply per step call. They
are algorithm limits, not a cap on actual accepted substeps, total Newton work
or RHS calls. There is no inherited D-039 `MAX_RHS` or D-013 resource cap. Retain
actual accepted/attempted steps, Newton iterations and guarded/kernel counters,
including refusals, as well as CPU/wall/RSS/storage and unavailable scopes.

One audited infrastructure-interrupted process restart per build is permitted:

```sh
python3 -S -B /absolute/private/correction-build-A/correction_campaign.py \
  execute /absolute/private/correction-build-A --srun \
  --infrastructure-restart 'specific infrastructure reason; retained scheduler evidence'
```

Independently verify the old producer and controller are terminal before this
restart. If the controller itself was killed, the runner preserves the original
campaign/attempt receipts before recovering the single stale active record.
Native terminal `SUCCESS`/`FAILURE` records cannot be relabelled or repeated.

The runner preserves the partial attempt under `interrupted/`, verifies completed
artifacts and resumes only the interrupted named process from its identical
original input in a new process. It refuses completed-process repeats, numerical
failure restarts, changed source/build/input identities and a second interruption
restart. Native numerical retries remain part of the original process. An
interruption retains its last flushed artifacts/counter checkpoints and declares
unavailable in-flight diagnostics and the unknown unflushed-call interval.
Observed counters are lower bounds when that interval is unknown; it is never
silently counted as zero. Complete attempt accounting and passing completed named
processes remain necessary. Unknown in-flight counters alone do not waive or fail
the separate numerical trajectory gates allowed by the protocol.

## Preserve, analyze and release Build B

Keep the full raw directory, scheduler/build receipts, configurations, source
diffs, exceptions and failures. [Wire and retention details](CORRECTION_WIRE.md)
define the compact ordinary stream and retained first-step/failure/diagnostic
workspaces. Forensic capture must use buffered values, never new physical calls.
Derived JSON/NPZ artifacts remain separate, versioned and loaded without pickle.

For retained first-step, diagnostic and failing-iteration probes, keep exact
inputs and original/variant F. Complete coefficient/113-bit polynomial workspaces
are retained at the named initial, Newton baseline/post and terminal evaluations.
This does **not** provide per-probe coefficient/quad retention or verification.
Ordinary successful-step probe F and matrices are unavailable retrospectively;
their declared compact/attempt/IEEE/branch records remain. Implementation review
confirmed this granularity under the protocol's explicit schema delegation.

On the execution host, collect a fresh read-only identity receipt:

```sh
python3 -S -B /absolute/private/correction-build-A/correction_host_identities.py \
  /absolute/private/correction-build-A \
  /absolute/private/correction-build-A/host-identity-verification.json --quiescent
sha256sum /absolute/private/correction-build-A/host-identity-verification.json
```

The `--quiescent` flag records the lead’s independently verified terminal
producer/controller state; do not collect while a process can still write outputs.
A failed or incomplete terminal snapshot may also be collected, with incomplete
accounting explicit and no inferred qualification. Changed campaign/artifact bytes
refuse collection. The collector hashes actual recorded execution-host runtime libraries and retained
build files. It does not remap vendor paths onto the analysis machine or invoke
any executable. Retain its explicit SHA256 for portable offline verification.

On the analysis machine, with the complete raw archive and host receipt:

```sh
.venv/bin/python -B experiments/trajectory_reference/correction_report.py analyze \
  /absolute/private/correction-build-A /absolute/private/A-verification.json \
  --host-identity-sha EXACT_HOST_RECEIPT_SHA256
.venv/bin/python -B experiments/trajectory_reference/correction_report.py reload \
  /absolute/private/correction-build-A /absolute/private/A-verification.json \
  --host-identity-sha EXACT_HOST_RECEIPT_SHA256
```

Fresh-process reload recomputes metrics and checks NPZ dtype, shape and array
bytes. Successful numerical qualification, provenance verification and reload
produce a separate `A-verification.release.json`, bound to the original report,
raw campaign/preparation and source. A report without that successful release
cannot release Build B. Failed analysis/reload artifacts remain retained.

Only after all twenty A processes and independent verification pass, prepare B
from the same clean committed source, using the A release receipt's exact hash:

```sh
.venv/bin/python -B experiments/trajectory_reference/correction_campaign.py prepare \
  /absolute/private/correction-prepare-config.json \
  /absolute/private/correction-build-B --source-root "$PWD" --build-label B \
  --build-a /absolute/private/correction-build-A \
  --build-a-verification /absolute/private/A-verification.release.json \
  --build-a-verification-sha EXACT_A_RELEASE_SHA256
```

B preparation copies and binds A's preparation, campaign and release receipts;
execution checks successful A qualification/reload and identical source/input
closure before any compiled prerequisite or physical call. Build B gets a fresh
isolated directory and follows the identical host build/execution/identity/
analysis/reload procedure. Both builds must independently pass. Then compare:

```sh
.venv/bin/python -B experiments/trajectory_reference/correction_report.py compare \
  /absolute/private/correction-build-A /absolute/private/correction-build-B \
  /absolute/private/AB-comparison.json \
  --a-host-identity-sha EXACT_A_HOST_RECEIPT_SHA256 \
  --b-host-identity-sha EXACT_B_HOST_RECEIPT_SHA256
```

Serialization identity, global numerical convergence and clean-build numerical
reproduction are separate checks. Preserve signed differences, masks/memberships,
all inventory/moment comparisons and mesh/counter differences. Passing these
fixed numerical gates still needs independent artifact assessment and the human
reference/merge/final decisions. Keep issue #44, the 2D goal and milestone #3 open
until their actual exits; no Phase 2E outcome is generated here.
