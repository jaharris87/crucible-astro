"""Run the bounded D-049 diagnostic and its same-host recomputation."""

import argparse
import json
import os
import platform
import resource
import subprocess
import sys
import time
import traceback
from pathlib import Path
from tempfile import TemporaryDirectory

import h5py
import numpy as np
import scipy
import torch

from crucible import ae_reconstruction as ae
from crucible import benchmark
from crucible import pca_reconstruction as pca
from crucible import rate_direction_metrics as metrics
from crucible import rate_directions as directions
from crucible.rate_directions import require

PROTOCOL = Path("experiments/rate_directions/PROTOCOL.md")
PROTOCOL_SHA256 = "674ae841ba4c47586b1a3d8e130d20b1f18224b8805eb1405df4cd45b454564e"
APPROVED_BASE = "40752f2f265cf9a3f24eb7274dd485149ad31b39"
APPROVED_HEAD = "3f437ac43fd187d75649367f762f0d891a455c3e"
LOCK_SHA256 = "c60980e138177d0e964fdfab69977030fece08bd476534083467ccb1cf73f9b3"
PCA_RESULTS_SHA256 = "562e1cbbdf2628a17b5ef4ee8e5d0e46e1ed876bbcd7f4ebc0bcb3af0d976200"
AE_RESULTS_SHA256 = "48c2bad11fd2f8660ed706f139f59451e5143f07d8c9c7f496326666d21fa29b"
PCA_FILES = {
    "basis.npz": "eba5260d575f765fe0669a9736b2074a56459a34bc3e6b8ed1926ea3439271fc",
    "basis.json": "38505878004c78bb5726c339423254dad9ef2bd4a44192098603a77ec329dd46",
}
AE_FILES = {
    "representation.npz": "7d4484fb18ba16f389bbdd4caf82e63a7cdb2191ded268af4d2972be0ed31a1d",
    "representation.json": "0c939142227745358b8550507ade744bacb958c7a6f365ed38d3b7d0585ce309",
}
ROLES = ("train", "validation")
CONDITIONS = ("T9", "rho", "time", "native_EOS_Ye")
ROW_BINDINGS = (
    "record_id",
    "particle0",
    "group",
    "raw_ordinal",
    "category",
    "physical_input_sha256",
    "source_input_sha256",
    "source_packet",
    "source_call_sequence",
)
UNITS = dict(
    Y="molar_abundance_Y",
    fresh_rhs="molar_abundance_Y/s",
    T9="GK",
    rho="g/cm^3",
    time="s",
    native_EOS_Ye="dimensionless",
)


def _checked_bytes(path, expected):
    raw = path.read_bytes()
    require(pca.digest(raw) == expected, f"digest mismatch for {path.name}")
    return raw


def load_role(role, access):
    require(role in ROLES, "sealed or unknown role")
    return benchmark.load_benchmark(
        benchmark.NAME, benchmark.VERSION, use="rhs_training", split=role, config=access
    )


def verify_inputs(data, published):
    """Bind the checked loader's paired rows to the 3A artifact's state contract."""
    require(set(data) == set(ROLES), "sealed or missing benchmark role")
    state_view = {}
    fingerprints = {}
    seen_calls = set()
    references = data["train"]["metadata"]["reference_identities"]
    require(bool(references), "missing D-019 reference packets")
    for role in ROLES:
        d = data[role]
        meta = d["metadata"]
        y, f = d["Y"], d["fresh_rhs"]
        rows = len(y)
        require(
            meta["use"] == "rhs_training" and meta["split"] == role, "wrong role/use"
        )
        require(
            meta["qualification_scope"]["qualified_uses"]
            == ["state_training", "rhs_training"],
            "state/RHS eligibility mismatch",
        )
        require(
            meta["reference_identities"] == references,
            "D-019 reference identity mismatch",
        )
        require(
            all(meta["units"].get(k) == v for k, v in UNITS.items()),
            "native units mismatch",
        )
        require(
            meta["row_order"] == "exact accepted membership list",
            "row order contract mismatch",
        )
        require(
            f.shape == y.shape == (rows, 160)
            and f.dtype == y.dtype == np.float64
            and np.isfinite(f).all()
            and np.isfinite(y).all(),
            "native Y/F matrix mismatch",
        )
        require(
            all(d[k].shape == (rows,) for k in (*CONDITIONS, *ROW_BINDINGS)),
            "row binding shape mismatch",
        )
        require(
            all(
                d[k].dtype == np.float64 and np.isfinite(d[k]).all() for k in CONDITIONS
            )
            and (d["T9"] >= 0).all()
            and (d["rho"] > 0).all(),
            "invalid original conditions",
        )
        require(len(set(d["record_id"])) == rows, "duplicate record ID")
        calls = set(zip(d["source_packet"], d["source_call_sequence"], strict=True))
        require(
            set(d["source_packet"]) <= set(references)
            and (d["source_call_sequence"] > 0).all()
            and len(calls) == rows
            and not seen_calls & calls,
            "D-019 packet/call join mismatch",
        )
        seen_calls.update(calls)
        za = d["species_Z_A"]
        require(
            za.shape == (160, 2)
            and za.tolist() == [[s["Z"], s["A"]] for s in meta["ordered_species"]],
            "ordered native species columns mismatch",
        )
        z, a = za.T
        b, q = y @ a, y @ z
        require(
            (y >= 0).all() and np.isfinite(b).all() and (b > 0).all(),
            "invalid native inventory",
        )
        ye = q / b
        # The checked loader pins the bits. This check permits summation-order
        # roundoff in an independent reduction of 160 nonnegative terms.
        require(
            ((ye >= 0) & (ye <= 1)).all()
            and np.allclose(ye, d["native_EOS_Ye"], rtol=4e-14, atol=0),
            "native composition Ye mismatch",
        )
        fingerprints[role] = {
            k: (
                pca.digest(pca.json_bytes(d[k].tolist()))
                if d[k].dtype.kind in "OUS"
                else pca.array_hash(d[k])
            )
            for k in ("Y", "fresh_rhs", *CONDITIONS, *ROW_BINDINGS)
        }
        # Frozen manifests describe state-only use. This view reuses their verifier
        # without reloading the data or altering the actual rhs_training result.
        state_view[role] = {**d, "metadata": {**meta, "use": "state_training"}}
    validation = data["validation"]
    nonzero = (validation["fresh_rhs"] != 0).any(axis=1)
    require(
        set(validation["group"][nonzero]) == set(validation["group"]),
        "validation group has no nonzero reference rate",
    )
    state_contract = pca.data_contract(state_view)
    ae.check_contract(state_contract)
    require(
        {k: state_contract[k] for k in ("shared", "roles")} == published,
        "exact 3A state/membership contract mismatch",
    )
    return state_contract, fingerprints


def _load_frozen(directory, bindings, load, contract, output):
    # Verify and load the same bytes, even if a source locator is changed during the run.
    with TemporaryDirectory(dir=output) as temporary:
        destination = Path(temporary)
        for name, digest in bindings.items():
            (destination / name).write_bytes(_checked_bytes(directory / name, digest))
        return load(destination, contract)


def _snapshot(data, yhat, expected):
    error = yhat - data["Y"]
    weighted = pca.weighted_errors(error, data["particle0"], data["group"])
    physical = pca.constraint_errors(data["Y"], yhat, data["species_Z_A"])
    require(not physical["nonfinite_B"], "nonfinite decoded baryon inventory")
    species = [
        dict(id=s["id"], rms=float(np.sqrt(np.mean(e * e))))
        for s, e in zip(data["metadata"]["ordered_species"], error.T, strict=True)
    ]
    bins = {
        name: pca.scalar_errors(error[mask])
        for name, mask in pca.reference_abundance_masks(data["Y"])
    }
    counts = ("rows", "components", "histories", "groups")
    require(
        all(weighted[key] == expected[key] for key in counts),
        "published reconstruction counts differ",
    )
    comparisons = [
        (weighted[k]["rms"], expected[k]["rms"])
        for k in ("pooled", "equal_history", "equal_group")
    ]
    comparisons.extend(
        (row["rms"], ref["rms"])
        for row, ref in zip(species, expected["per_species"], strict=True)
    )
    for name, row in bins.items():
        ref = expected["abundance_bins"][name]["error"]
        require(row["count"] == ref["count"], "published abundance-bin counts differ")
        if row["count"]:
            comparisons.extend((row[key], ref[key]) for key in ("bias", "mae", "rms"))
    require(
        all(
            np.isclose(actual, ref, atol=1e-15, rtol=1e-10)
            for actual, ref in comparisons
        ),
        "published native-Y reconstruction reconciliation failure",
    )
    z, a = data["species_Z_A"].T
    inventories = {}
    for name, values in (("input", data["Y"]), ("decoded", yhat)):
        baryon, charge = values @ a, values @ z
        require(np.isfinite(charge).all(), "nonfinite charge inventory")
        valid = baryon > 0
        with np.errstate(over="ignore", invalid="ignore"):
            ye = charge[valid] / baryon[valid]
        inventories[name] = dict(
            B=pca.quantiles(baryon),
            Q=pca.quantiles(charge),
            Ye=pca.quantiles(ye[np.isfinite(ye)]),
        )
    physical["inventory"] = inventories
    physical["pass"] = (
        physical["minimum"] >= -1e-12
        and not physical["invalid_B"]
        and not physical["invalid_Ye"]
        and not physical["out_of_range_Ye"]
        and physical["B"]["absolute"]["quantiles"]["max"] <= 1e-3
        and physical["Ye"]["absolute"]["quantiles"]["max"] <= 1e-3
    )
    snapshot = dict(
        weighted=weighted,
        species=species,
        abundance_bins=bins,
        reconciled=True,
        maximum_reconciliation_difference_Y=float(
            max(abs(actual - ref) for actual, ref in comparisons)
        ),
    )
    return snapshot, physical


def _screens(maps):
    result = {}
    for name, arm in maps.items():
        val = arm["validation"]
        r = val["rate"]["pooled"]
        neighbors = arm["neighbors"]
        rel_q = r["L"]["quantiles"] or {}
        mean_l = r["M"]["value"]
        worst = r["worst_group_mean_L"]["value"]
        p90 = rel_q.get("p90")
        angle_fraction = (
            r["cosine_ge_0_8"] / r["directional_eligible"]
            if r["directional_eligible"]
            else None
        )
        rate_limits = dict(
            group_coverage=r["contributing_groups"] == r["eligible_groups"],
            bounded_relative=r["L"].get("unbounded", 0) == 0
            and r["gain"].get("unbounded", 0) == 0,
            M=mean_l is not None and mean_l <= 0.5,
            p90=p90 is not None and p90 <= 1,
            worst_group=worst is not None and worst <= 1,
            cosine=angle_fraction is not None and angle_fraction >= 0.9,
        )
        different = neighbors["latent"]["materially_different_fraction"]
        neighbor_limits = dict(
            matched_fraction=neighbors["matched_fraction"] >= 0.5,
            group_coverage=neighbors["groups_with_matches"]
            == neighbors["eligible_groups"],
            latent_disagreement=different is not None and different <= 0.1,
        )
        rate = all(rate_limits.values())
        neighbor = all(neighbor_limits.values())
        physical = val["physical"]["pass"]
        result[name] = dict(
            physical=physical,
            rate=rate,
            near_neighbor=neighbor,
            rate_limits=rate_limits,
            neighbor_limits=neighbor_limits,
            neighbor_support="SUFFICIENT"
            if (
                neighbor_limits["matched_fraction"]
                and neighbor_limits["group_coverage"]
            )
            else "INCONCLUSIVE",
            cosine_fraction=angle_fraction,
            rank16_eligible=name != "PCA32" and physical and rate and neighbor,
        )
    p, a = (maps[name]["validation"]["rate"]["pooled"] for name in ("PCA16", "AE16"))
    p_mean, a_mean = p["M"]["value"], a["M"]["value"]
    p_worst, a_worst = (
        p["worst_group_mean_L"]["value"],
        a["worst_group_mean_L"]["value"],
    )
    p_tail, a_tail = ((r["L"]["quantiles"] or {}).get("p99") for r in (p, a))
    advantage = (
        None not in (p_mean, a_mean, p_worst, a_worst, p_tail, a_tail)
        and a_mean < p_mean
        and a_mean <= 0.8 * p_mean
        and a_worst <= p_worst
        and a_tail <= p_tail
    )
    recommendation = "NEITHER"
    if result["AE16"]["rank16_eligible"] and advantage:
        recommendation = "AE16"
    elif result["PCA16"]["rank16_eligible"]:
        recommendation = "PCA16"
    return dict(
        validation=result,
        AE_material_advantage=advantage,
        recommendation=recommendation,
    )


def _save_arrays(path, arrays):
    with path.open("xb") as stream:
        np.savez(stream, **arrays)
    expected = {key: pca.array_hash(array) for key, array in arrays.items()}
    with np.load(path, allow_pickle=False) as archive:
        saved = {key: pca.array_hash(archive[key]) for key in archive.files}
    require(saved == expected, "saved numerical arrays differ from evaluated arrays")
    return saved


def _evaluate(data, basis, model, fitted, pca_public, ae_public, output):
    gram_error = float(
        np.max(abs(basis["components"] @ basis["components"].T - np.eye(160)))
    )
    require(gram_error <= 1e-12, "PCA basis Gram matrix failure")
    reports, fingerprints = {}, {}
    pca_l16 = {}
    nesting = {}
    for name, rank in (("PCA16", 16), ("PCA32", 32), ("AE16", None)):
        reports[name], fingerprints[name] = {}, {}
        evaluated = {}
        for role in ROLES:
            d = data[role]
            y, f = d["Y"], d["fresh_rhs"]
            if rank is None:
                evaluated[role] = out = directions.ae_direction(y, f, model, fitted)
                expected = ae_public["results"][role]["raw"]
            else:
                evaluated[role] = out = directions.pca_direction(y, f, basis, rank)
                expected = pca_public["ranks"][role][str(rank)]
            rates = metrics.rate_measurements(f, out.H)
            require(
                not (out.u[~rates["nonzero"]] != 0).any(),
                "nonzero latent rate for zero target",
            )
            rate_report, detail = metrics.rate_report(
                d, out.H, rates, pca=rank is not None
            )
            if rank is not None:
                rate_report["max_PCA_orthogonality_residual_ratio"] = (
                    metrics.pca_checks(f, rates["residual"], basis["components"][:rank])
                )
                relative = rates["L"][rates["nonzero"]]
                if rank == 16:
                    pca_l16[role] = relative
                else:
                    require(
                        np.all(relative <= pca_l16[role] + 1e-12),
                        "PCA rank nesting failure",
                    )
                    nesting[role] = float(np.max(relative - pca_l16[role], initial=0))
            snapshot, physical = _snapshot(d, out.Yhat, expected)
            outward = (y == 0) & (f < 0)
            rate_report["original_outward_zero_components"] = int(outward.sum())
            rate_report["original_outward_zero_rows"] = int(outward.any(axis=1).sum())
            reports[name][role] = dict(
                snapshot=snapshot, physical=physical, rate=rate_report
            )
            stem = f"{name}-{role}"
            pca.write_json(output / f"{stem}-detail.json", detail)
            fingerprints[name][role] = _save_arrays(
                output / f"{stem}.npz",
                {
                    "z": out.z,
                    "Yhat": out.Yhat,
                    "u": out.u,
                    "H": out.H,
                    **rates,
                },
            )
        neighbors, by_group, match_arrays = metrics.neighbor_report(
            data["train"],
            data["validation"],
            evaluated["train"],
            evaluated["validation"],
        )
        reports[name]["neighbors"] = neighbors
        pca.write_json(output / f"{name}-neighbors-detail.json", by_group)
        fingerprints[name]["neighbors"] = _save_arrays(
            output / f"{name}-neighbors.npz", match_arrays
        )
    return dict(
        maps=reports,
        PCA_basis_max_gram_error=gram_error,
        PCA_max_nesting_excess=nesting,
        decision=_screens(reports),
    ), fingerprints


def _git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def _begin(campaign, role, source, base):
    root = campaign.resolve()
    checkout = Path(_git("rev-parse", "--show-toplevel")).resolve()
    if root.is_relative_to(checkout):
        require(
            subprocess.run(
                ["git", "check-ignore", "--quiet", "--", str(root)],
                cwd=checkout,
                check=False,
            ).returncode
            == 0,
            "private campaign directory must be ignored",
        )
    require(role in ("primary", "recompute"), "unknown attempt role")
    if role == "primary":
        root.mkdir(parents=True, exist_ok=False, mode=0o700)
    else:
        previous = json.loads((root / "primary" / "result.json").read_text())
        require(
            previous["status"] == "PASS"
            and previous["source"] == source
            and previous["base"] == base
            and not (root / "primary" / "failure.json").exists(),
            "recomputation requires the same-source successful primary",
        )
    output = root / role
    output.mkdir(exist_ok=False, mode=0o700)
    pca.write_json(
        output / "attempt.json",
        dict(
            role=role,
            status="STARTED",
            pid=os.getpid(),
            source=source,
            base=base,
            protocol_sha256=PROTOCOL_SHA256,
            fits=0,
        ),
    )
    return output


def _environment(source, base):
    require(
        _git("rev-parse", "HEAD") == source
        and not _git("status", "--porcelain", "--untracked-files=no"),
        "tracked checkout must be clean at the reviewed head",
    )
    require(
        _git("merge-base", base, source) == base
        and _git("merge-base", APPROVED_BASE, base) == APPROVED_BASE
        and _git("merge-base", APPROVED_HEAD, source) == APPROVED_HEAD,
        "wrong candidate ancestry",
    )
    _checked_bytes(PROTOCOL, PROTOCOL_SHA256)
    _checked_bytes(Path("uv.lock"), LOCK_SHA256)
    modules = (benchmark, pca, ae, directions, metrics)
    for installed in (__file__, *(module.__file__ for module in modules)):
        filename = Path(installed).name
        require(
            pca.file_binding(installed)
            == pca.file_binding(Path("src/crucible") / filename),
            f"installed module differs from source: {filename}",
        )
    packages = dict(
        python=platform.python_version(),
        numpy=np.__version__,
        scipy=scipy.__version__,
        torch=torch.__version__.split("+")[0],
        h5py=h5py.__version__,
    )
    require(
        packages
        == dict(
            python="3.12.9", numpy="2.5.5", scipy="1.18.1", torch="2.9.1", h5py="3.15.1"
        ),
        "software versions differ from lock and CI interpreter",
    )
    threads = {key: os.environ.get(key) for key in pca.THREAD_VARS}
    require(set(threads.values()) == {"1"}, "all BLAS thread settings must be one")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    return dict(
        source=source,
        base=base,
        protocol_sha256=PROTOCOL_SHA256,
        lock_sha256=LOCK_SHA256,
        platform=platform.platform(),
        host=platform.node(),
        threads=threads,
        torch_threads=1,
        torch_interop_threads=1,
        torch_build=torch.__version__,
        packages=packages,
        batch_policy="one full split per map, CPU binary64",
    )


def _retained_files(output):
    return {
        path.name: pca.file_binding(path)
        for path in sorted(output.iterdir())
        if path.is_file() and path.name not in ("result.json", "failure.json")
    }


def run(args):
    start = time.perf_counter()
    output = _begin(args.campaign, args.role, args.source, args.base)
    stage = "environment"
    try:
        env = _environment(args.source, args.base)
        pca.write_json(output / "environment.json", env)
        if args.role == "recompute":
            previous = output.parent / "primary"
            receipt = json.loads((previous / "result.json").read_text())
            require(
                receipt["files"] == _retained_files(previous),
                "primary file integrity failure",
            )
            require(
                env == json.loads((previous / "environment.json").read_text())
                and os.getpid()
                != json.loads((previous / "attempt.json").read_text())["pid"],
                "recomputation requires a fresh process in the same environment/host",
            )
        stage = "checked input identities"
        pca_public = json.loads(
            _checked_bytes(
                Path("experiments/pca_reconstruction/results.json"), PCA_RESULTS_SHA256
            )
        )
        ae_public = json.loads(
            _checked_bytes(
                Path("experiments/ae_reconstruction/results.json"), AE_RESULTS_SHA256
            )
        )
        require(ae_public["fit"]["best_epoch"] == 292, "wrong AE checkpoint record")
        data = {role: load_role(role, args.access) for role in ROLES}
        contract, inputs = verify_inputs(data, pca_public["inputs"])
        require(
            contract == ae_public["input_contract"], "3B published contract mismatch"
        )
        pca.write_json(output / "inputs.json", inputs)
        pca.write_json(
            output / "row_bindings.json",
            {
                role: {key: d[key].tolist() for key in ROW_BINDINGS}
                for role, d in data.items()
            },
        )
        original_arrays = {}
        for role, d in data.items():
            original_arrays[role] = _save_arrays(
                output / f"{role}-original.npz",
                {k: d[k] for k in ("Y", "fresh_rhs", *CONDITIONS)},
            )
        stage = "frozen map verification"
        basis = _load_frozen(args.pca, PCA_FILES, pca.load_basis, contract, output)
        require(
            basis["components"].shape == (160, 160)
            and int(basis["n_train"]) == len(data["train"]["Y"]),
            "PCA archive dimensions/training count",
        )
        model, fitted = _load_frozen(
            args.ae, AE_FILES, ae.load_artifact, contract, output
        )
        stage = "measurements and frozen screens"
        report, arrays = _evaluate(
            data, basis, model, fitted, pca_public, ae_public, output
        )
        # Only saved aggregates and hashes enter this public-shaped record. All row
        # arrays, identified group tables, environments and failure text stay local.
        report["units"] = {
            "snapshot": UNITS["Y"],
            "native_rate": UNITS["fresh_rhs"],
            "T9": UNITS["T9"],
            "rho": UNITS["rho"],
            "angle": "radians",
        }
        report["bindings"] = dict(
            source=args.source,
            base=args.base,
            approved_protocol_base=APPROVED_BASE,
            protocol_sha256=PROTOCOL_SHA256,
            lock_sha256=LOCK_SHA256,
            inputs=inputs,
            PCA=PCA_FILES,
            AE=AE_FILES,
            published_3A=PCA_RESULTS_SHA256,
            published_3B=AE_RESULTS_SHA256,
        )
        pca.write_json(output / "aggregates.json", report)
        pca.write_json(
            output / "deterministic.json", dict(original=original_arrays, maps=arrays)
        )
        files = _retained_files(output)
        stage = "same-host exact reproduction"
        if args.role == "recompute":
            nondeterministic = {"environment.json", "attempt.json"}
            fields = files.keys() - nondeterministic
            require(
                files.keys() == receipt["files"].keys()
                and all(files[k] == receipt["files"][k] for k in fields),
                "deterministic reports or array fingerprints differ",
            )
        pca.write_json(
            output / "result.json",
            dict(
                status="PASS",
                source=args.source,
                base=args.base,
                role=args.role,
                files=files,
                fits=0,
                elapsed_seconds=time.perf_counter() - start,
                peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            ),
        )
    except BaseException as error:
        pca.write_json(
            output / "failure.json",
            dict(
                status="FAILED",
                stage=stage,
                exception=type(error).__name__,
                message=str(error),
                traceback=traceback.format_exc(),
                source=args.source,
                base=args.base,
                role=args.role,
                fits=0,
                elapsed_seconds=time.perf_counter() - start,
                peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            ),
        )
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("primary", "recompute"))
    parser.add_argument("--source", required=True)
    parser.add_argument("--base", required=True)
    for name in ("campaign", "access", "pca", "ae"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    sys.exit(run(args))


if __name__ == "__main__":
    main()
