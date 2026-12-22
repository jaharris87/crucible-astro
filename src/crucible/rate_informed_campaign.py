"""Execute the bounded D-051 representation diagnostic and zero-fit verification."""

import argparse
import json
import os
import platform
import resource
import subprocess
import time
import traceback
from io import BytesIO
from pathlib import Path

import h5py
import numpy as np
import scipy

from crucible import pca_reconstruction as pca
from crucible import rate_direction_campaign as d049
from crucible import rate_informed_map as maps
from crucible import rate_informed_metrics as metrics
from crucible.rate_directions import require

EXPERIMENT = Path("experiments/rate_informed_basis")
PROTOCOL_SHA256 = "bf185dad8b824247876c1aad104b035e13db77287fb4df0737212e3298db442f"
APPROVED_HEAD = "073b2c08217ce5c0a5f0eadf0f81d536ea7d4a7a"
APPROVED_BASE = "c1f0d256844b4e289f099b40f120e46bba8b8f73"
D049_SHA256 = "4869158b9d0e1ee3505b58e5f01d4f223d5e1b5bcb5ae6c54fa1a25be33ed2f9"
ROLES = d049.ROLES
RECEIPT = "result.json"
BASIS = "rate-informed-basis.npz"


def _environment(source, base):
    require(
        d049._git("rev-parse", "HEAD") == source
        and not d049._git("status", "--porcelain", "--untracked-files=all"),
        "checkout must be clean at the reviewed head",
    )
    require(
        d049._git("merge-base", base, source) == base
        and d049._git("merge-base", APPROVED_BASE, base) == APPROVED_BASE
        and d049._git("merge-base", APPROVED_HEAD, source) == APPROVED_HEAD,
        "wrong approved or live candidate ancestry",
    )
    d049._checked_bytes(EXPERIMENT / "PROTOCOL.md", PROTOCOL_SHA256)
    d049._checked_bytes(Path("uv.lock"), d049.LOCK_SHA256)
    # Include the transitive checked data and reduction modules in the source check.
    installed = Path(__file__).resolve().parent
    src = Path("src/crucible")
    require(installed != src.resolve(), "noneditable locked installation required")
    for path in sorted(src.rglob("*.py")):
        require(
            pca.file_binding(installed / path.relative_to(src))
            == pca.file_binding(path),
            f"installed module differs from source: {path.name}",
        )
    packages = dict(
        python=platform.python_version(),
        numpy=np.__version__,
        scipy=scipy.__version__,
        h5py=h5py.__version__,
    )
    require(
        packages == dict(python="3.12.9", numpy="2.5.5", scipy="1.18.1", h5py="3.15.1"),
        "software versions differ from the locked CPU path",
    )
    threads = {key: os.environ.get(key) for key in pca.THREAD_VARS}
    require(set(threads.values()) == {"1"}, "all BLAS thread settings must be one")
    return dict(
        source=source,
        base=base,
        tree=d049._git("rev-parse", "HEAD^{tree}"),
        protocol_sha256=PROTOCOL_SHA256,
        lock_sha256=d049.LOCK_SHA256,
        platform=platform.platform(),
        machine=platform.machine(),
        host=platform.node(),
        threads=threads,
        packages=packages,
        numpy_build=np.show_config(mode="dicts"),
        scipy_build=scipy.show_config(mode="dicts"),
        batch_policy="whole split in membership order, CPU binary64",
    )


def _begin(campaign, role, source, base):
    require(role in ("primary", "verify"), "unknown attempt role")
    root = campaign.resolve()
    checkout = Path(d049._git("rev-parse", "--show-toplevel")).resolve()
    if root.is_relative_to(checkout):
        require(
            subprocess.run(
                ["git", "check-ignore", "--quiet", "--", str(root)],
                cwd=checkout,
                check=False,
            ).returncode
            == 0,
            "campaign directory must be outside the checkout or ignored",
        )
    if role == "primary":
        root.mkdir(mode=0o700, parents=True, exist_ok=False)
    else:
        require((root / "primary" / RECEIPT).is_file(), "primary is incomplete")
    output = root / role
    output.mkdir(mode=0o700, exist_ok=False)
    pca.write_json(
        output / "attempt.json",
        dict(
            status="STARTED",
            role=role,
            source=source,
            base=base,
            pid=os.getpid(),
            timestamp_unix=time.time(),
            protocol_sha256=PROTOCOL_SHA256,
        ),
    )
    return output


def _retained(output):
    receipts = {RECEIPT, "failure.json"}
    paths = [p for p in sorted(output.iterdir()) if p.name not in receipts]
    require(
        all(p.is_file() and not p.is_symlink() for p in paths),
        "unexpected retained entry",
    )
    return {path.name: pca.file_binding(path) for path in paths}


def _authenticate_primary(previous, digest, environment):
    require(not (previous / "failure.json").exists(), "primary failed")
    receipt = json.loads(d049._checked_bytes(previous / RECEIPT, digest))
    require(
        receipt["status"] == "COMPLETE"
        and receipt["role"] == "primary"
        and receipt["fits"] == 1
        and receipt["source"] == environment["source"]
        and receipt["base"] == environment["base"]
        and receipt["tree"] == environment["tree"]
        and receipt["protocol_sha256"] == PROTOCOL_SHA256,
        "primary receipt scope or accounting mismatch",
    )
    require(
        receipt["files"] == _retained(previous), "primary artifact integrity failure"
    )
    require(
        environment == json.loads((previous / "environment.json").read_bytes())
        and os.getpid() != json.loads((previous / "attempt.json").read_bytes())["pid"],
        "verification requires a fresh process in the same environment and host",
    )
    return receipt


def _load_inputs(access):
    published_3a = json.loads(
        d049._checked_bytes(
            Path("experiments/pca_reconstruction/results.json"), d049.PCA_RESULTS_SHA256
        )
    )
    published_d049 = json.loads(
        d049._checked_bytes(
            Path("experiments/rate_directions/results.json"), D049_SHA256
        )
    )
    data = {role: d049.load_role(role, access) for role in ROLES}
    contract, inputs = d049.verify_inputs(data, published_3a["inputs"])
    require(
        inputs == published_d049["bindings"]["inputs"],
        "D-049 paired input identity mismatch",
    )
    return data, contract, inputs, published_3a, published_d049


def _summarize_audit(arrays):
    result = dict(
        original_outward_rows=int(arrays["outward_mask"].any(axis=1).sum()),
        original_outward_components=int(arrays["outward_mask"].sum()),
        max_abs_baryon_rate_residual=float(np.max(abs(arrays["baryon_rate_residual"]))),
    )
    if "slack_sign" in arrays:
        ties = arrays["slack_sign"] == 0
        result.update(
            rows_audited_KKT=len(ties),
            exact_tie_rows=int(ties.any(axis=1).sum()),
            exact_tie_components=int(ties.sum()),
            kink_rows=int(arrays["kink_mask"].any(axis=1).sum()),
            kink_components=int(arrays["kink_mask"].sum()),
            secant_paths_verified=int(np.count_nonzero(arrays["secant_status"] == 1)),
            secant_zero_directions=int(np.count_nonzero(arrays["secant_status"] == 2)),
        )
        for name in (
            "projection_mass_residual",
            "projection_kkt_residual",
            "forward_mass_residual",
            "forward_kkt_residual",
            "backward_mass_residual",
            "backward_kkt_residual",
        ):
            result[f"max_abs_{name}"] = float(np.max(abs(arrays[name])))
        verified = arrays["secant_status"] == 1
        result["largest_secant_error"] = (
            float(np.max(arrays["secant_errors"][verified])) if verified.any() else None
        )
    return result


def _measure(output, data, arms, audit, basis, reconciled, bindings):
    report, detail = metrics.evaluate(data, arms, audit=audit)
    report.update(
        units={field: d049.UNITS[field] for field in ("Y", "fresh_rhs", "T9", "rho")},
        baseline_reconciliation=reconciled,
        derivative_checks={
            name: {role: _summarize_audit(arrays) for role, arrays in splits.items()}
            for name, splits in audit.items()
        },
        bindings=bindings,
        fit_summary=dict(
            rate_cap=float(basis["rate_cap"]),
            state_energy=float(basis["state_energy"]),
            rate_energy=float(basis["rate_energy"]),
            rank=32,
            largest_singular_value=float(basis["singular_values"][0]),
            singular_values_at_cut=basis["singular_values"][31:33].tolist(),
            max_gram_error=float(
                np.max(abs(basis["components"] @ basis["components"].T - np.eye(32)))
            ),
        ),
    )
    pca.write_json(output / "measurements-detail.json", detail)
    pca.write_json(output / "aggregates.json", report)


class ArmCheckError(ValueError):
    """Carry private attempted-case accounting into the terminal receipt."""

    def __init__(self, error, case):
        super().__init__(f"{case['arm']}/{case['split']}: {error}")
        self.case = case


def _evaluate_arm(output, arm, data, center, vectors, *, constrained):
    values, audit, fingerprints = {}, {}, {}
    for role in ROLES:
        stem = f"{arm}-{role}"
        case = dict(arm=arm, split=role, planned_rows=len(data[role]["Y"]))
        pca.write_json(output / f"{stem}-started.json", case)
        try:
            direction, arrays = maps.direction(
                data[role], center, vectors, constrained=constrained
            )
        except maps.RowCheckError as error:
            raise ArmCheckError(error, {**case, **error.progress}) from error
        except (ArithmeticError, ValueError) as error:
            raise ArmCheckError(error, {**case, "check": "whole-split map"}) from error
        values[role], audit[role] = direction, arrays
        fingerprints[role] = d049._save_arrays(
            output / f"{stem}.npz",
            dict(
                z=direction.z,
                Yhat=direction.Yhat,
                u=direction.u,
                H=direction.H,
                **arrays,
            ),
        )
    return values, audit, fingerprints


def _reproduce(files, earlier):
    nondeterministic = {"environment.json", "attempt.json", "fit-started.json"}
    actual = files.keys() - nondeterministic
    expected = earlier["files"].keys() - nondeterministic
    require(
        actual == expected and all(files[k] == earlier["files"][k] for k in actual),
        "fresh-process deterministic reports or array fingerprints differ",
    )


def run(args):
    start = time.perf_counter()
    output = _begin(args.campaign, args.role, args.source, args.base)
    stage, fits = "source and locked environment", 0
    try:
        env = _environment(args.source, args.base)
        pca.write_json(output / "environment.json", env)
        previous = output.parent / "primary"
        receipt = None
        if args.role == "verify":
            stage = "primary receipt and artifact authentication"
            receipt = _authenticate_primary(previous, args.primary_receipt_sha256, env)
        stage = "checked original input identities"
        data, contract, inputs, published_3a, published_d049 = _load_inputs(args.access)
        pca.write_json(output / "inputs.json", dict(contract=contract, ordered=inputs))
        pca.write_json(
            output / "row-bindings.json",
            {
                role: {field: dataset[field].tolist() for field in d049.ROW_BINDINGS}
                for role, dataset in data.items()
            },
        )
        original = {
            role: d049._save_arrays(
                output / f"{role}-original.npz",
                {k: d[k] for k in ("Y", "fresh_rhs", *d049.CONDITIONS)},
            )
            for role, d in data.items()
        }

        stage = "frozen PCA32 baseline reconciliation"
        pca_basis = d049._load_frozen(
            args.pca, d049.PCA_FILES, pca.load_basis, contract, output
        )
        require(
            pca_basis["components"].shape == (160, 160)
            and int(pca_basis["n_train"]) == len(data["train"]["Y"]),
            "PCA archive dimensions or training count",
        )
        center, pca32 = pca_basis["mean"], pca_basis["components"][:32]
        arms, audit, outputs = {}, {}, {}
        arms["A"], audit["A"], outputs["A"] = _evaluate_arm(
            output, "A", data, center, pca32, constrained=False
        )
        reconciled = metrics.reconcile_baseline(
            data, arms["A"], published_3a, published_d049, basis=pca_basis
        )
        pca.write_json(output / "baseline.json", reconciled)

        stage = "training-only block scales"
        blocks = maps.training_blocks(data["train"], center)
        if args.role == "primary":
            stage = "one new basis fit"
            pca.write_json(output / "fit-started.json", {"starts": 1})
            fits = 1
            basis = maps.fit_basis(blocks)
        else:
            stage = "saved basis reload and scale validation"
            raw_basis = d049._checked_bytes(
                previous / BASIS, receipt["files"][BASIS]["sha256"]
            )
            with np.load(BytesIO(raw_basis), allow_pickle=False) as archive:
                basis = {key: archive[key] for key in archive.files}
        maps.validate_basis(basis, blocks)
        basis_arrays = d049._save_arrays(output / BASIS, basis)

        stage = "four-arm measurements and mandatory derivative checks"
        vectors = basis["components"]
        arms["B"], audit["B"], outputs["B"] = _evaluate_arm(
            output, "B", data, center, pca32, constrained=True
        )
        arms["C"], audit["C"], outputs["C"] = _evaluate_arm(
            output, "C", data, center, vectors, constrained=False
        )
        arms["D"], audit["D"], outputs["D"] = _evaluate_arm(
            output, "D", data, center, vectors, constrained=True
        )
        bindings = dict(
            source=args.source,
            base=args.base,
            tree=env["tree"],
            protocol_sha256=PROTOCOL_SHA256,
            lock_sha256=d049.LOCK_SHA256,
            published_D049=D049_SHA256,
            published_3A=d049.PCA_RESULTS_SHA256,
            frozen_PCA=d049.PCA_FILES,
            original_inputs=inputs,
        )
        _measure(output, data, arms, audit, basis, reconciled, bindings)
        pca.write_json(
            output / "deterministic.json",
            dict(original=original, basis=basis_arrays, maps=outputs),
        )

        stage = "fresh-process reproduction"
        files = _retained(output)
        if receipt is not None:
            _reproduce(files, receipt)
        pca.write_json(
            output / RECEIPT,
            dict(
                status="COMPLETE",
                role=args.role,
                source=args.source,
                base=args.base,
                tree=env["tree"],
                protocol_sha256=PROTOCOL_SHA256,
                primary_receipt_sha256=args.primary_receipt_sha256,
                fits=fits,
                files=files,
                elapsed_seconds=time.perf_counter() - start,
                peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                peak_rss_units="bytes" if platform.system() == "Darwin" else "KiB",
            ),
        )
    except BaseException as error:
        pca.write_json(
            output / "failure.json",
            dict(
                status="STOPPED",
                stage=stage,
                role=args.role,
                source=args.source,
                base=args.base,
                fits=fits,
                elapsed_seconds=time.perf_counter() - start,
                message=str(error),
                attempted_case=error.case if isinstance(error, ArmCheckError) else None,
                traceback=traceback.format_exc(),
            ),
        )
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("primary", "verify"))
    parser.add_argument("--source", required=True)
    parser.add_argument("--base", required=True)
    for key in ("campaign", "access", "pca"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--primary-receipt-sha256")
    args = parser.parse_args()
    if (args.role == "verify") != bool(args.primary_receipt_sha256):
        parser.error("--primary-receipt-sha256 is required only for the verify role")
    run(args)


if __name__ == "__main__":
    main()
