"""Bounded, snapshot-only reconstruction comparison for issue #62."""

import argparse
import json
import os
import platform
import resource
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import scipy

from crucible import benchmark
from crucible import pca_reconstruction as pca

ARMS = ("mass_fraction", "offset_log", "floor_log")
RANKS = (16, 32)
OFFSET = 1e-10
FLOOR = 1e-30
PROTOCOL = Path("experiments/pca_transforms/PROTOCOL.md")
BASELINE = Path("experiments/pca_reconstruction/results.json")
BASELINE_SHA256 = "562e1cbbdf2628a17b5ef4ee8e5d0e46e1ed876bbcd7f4ebc0bcb3af0d976200"


def forward(values, mass_numbers, arm):
    y = pca.physical_y(values)
    a = np.asarray(mass_numbers)
    pca.need(
        a.shape == (y.shape[1],) and a.dtype.kind in "iu" and (a > 0).all(),
        "invalid ordered mass numbers",
    )
    with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
        if arm == "mass_fraction":
            return y * a
        if arm == "offset_log":
            return np.log(y + OFFSET)
        if arm == "floor_log":
            return np.log(np.maximum(y, FLOOR))
    raise ValueError(f"unknown PCA transform {arm!r}")


def inverse(coordinates, mass_numbers, arm):
    u = pca.coordinate_matrix(coordinates)
    with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
        if arm == "mass_fraction":
            y = u / mass_numbers
        elif arm == "offset_log":
            shift = u - np.log(OFFSET)
            near_or_below = shift <= 1.0
            y = np.empty_like(u)
            y[near_or_below] = OFFSET * np.expm1(shift[near_or_below])
            y[~near_or_below] = np.exp(u[~near_or_below]) - OFFSET
        elif arm == "floor_log":
            y = np.exp(u)
            pca.need((y > 0).all(), "floor-log inverse underflowed to zero")
        else:
            raise ValueError(f"unknown PCA transform {arm!r}")
    return pca.coordinate_matrix(y)


def resolve_inputs(access, expected):
    data = {
        role: benchmark.load_benchmark(
            benchmark.NAME,
            benchmark.VERSION,
            use="state_training",
            split=role,
            config=access,
        )
        for role in pca.ROLES
    }
    contract = pca.data_contract(data)
    pca.need(
        {key: contract[key] for key in ("roles", "shared")} == expected,
        "inputs differ from frozen 3A roles/species/abundances",
    )
    return data, contract


def full_basis_check(coordinates, basis, mass_numbers, arm):
    width = coordinates.shape[1]
    restored = pca.decode(
        pca.encode_coordinates(coordinates, basis, width), basis, width
    )
    error = float(np.max(abs(coordinates - restored)))
    pca.need(
        error <= 2e-12 * max(1.0, float(np.max(abs(coordinates)))),
        "full-rank coordinate identity",
    )
    physical = inverse(restored, mass_numbers, arm)
    reference = inverse(coordinates, mass_numbers, arm)
    pca.need(
        np.allclose(physical, reference, rtol=2e-10, atol=2e-12),
        "full-rank inverse differs from direct inverse",
    )
    return dict(
        max_coordinate_error=error,
        max_physical_error=float(np.max(abs(physical - reference))),
    )


def score(data, decoded, mass_numbers, bounds, arm):
    y = data["Y"]
    with np.errstate(over="raise", invalid="raise", under="ignore"):
        report = pca.reconstruction_metrics(data, decoded, *bounds)
        error = decoded - y
        x_error = error * mass_numbers
        for name, mask in pca.reference_abundance_masks(y):
            report["abundance_bins"][name]["mass_fraction_error"] = pca.scalar_errors(
                x_error[mask]
            )
        if arm in ("offset_log", "floor_log"):
            report["floor_diagnostic"] = dict(
                input_errors={
                    name: pca.scalar_errors(error[mask])
                    for name, mask in (
                        ("zero", y == 0),
                        ("positive_below", (0 < y) & (y < FLOOR)),
                        ("equal", y == FLOOR),
                        ("above", y > FLOOR),
                    )
                },
                decoded_zero=int((decoded == 0).sum()),
                decoded_positive_below=int(((0 < decoded) & (decoded < FLOOR)).sum()),
                decoded_positive_subnormal=int(
                    ((0 < decoded) & (decoded < np.finfo(np.float64).tiny)).sum()
                ),
            )
        pca.json_bytes(report)  # Reject nonfinite values anywhere in the report.
    return report


def public_report(report):
    """Exclude all history/group identities and detailed per-history/group rows."""
    fields = (
        "pooled",
        "equal_history",
        "equal_group",
        "maximum",
        "component_absolute",
        "state_rms",
        "abundance_bins",
        "per_species",
        "strata",
        "constraints",
        "squared_error_underflows",
        "floor_diagnostic",
    )
    public = {key: report[key] for key in fields if key in report}
    for kind in ("history", "group"):
        rms = [value["pooled"]["rms"] for value in report[f"by_{kind}"].values()]
        public[f"{kind}_rms"] = pca.quantiles(np.array(rms))
    return public


def evaluate_role(data, coordinates, basis, mass_numbers, bounds, arm, role, output):
    control = full_basis_check(coordinates, basis, mass_numbers, arm)
    published, verified, timings = {}, {}, {}
    for rank in RANKS:
        start = time.perf_counter()
        latent = pca.encode_coordinates(coordinates, basis, rank)
        uhat = pca.decode(latent, basis, rank)
        projection = time.perf_counter() - start
        start = time.perf_counter()
        yhat = inverse(uhat, mass_numbers, arm)
        inversion = time.perf_counter() - start
        start = time.perf_counter()
        report = score(data, yhat, mass_numbers, bounds, arm)
        if role == "train":
            mse = float(np.mean((uhat - coordinates) ** 2))
            residual = float(np.sum(basis["singular_values"][rank:] ** 2))
            expected = residual / coordinates.size
            pca.need(np.isclose(mse, expected, rtol=1e-8, atol=1e-24), "SVD residual")
            report["train_coordinate_mse"] = mse
        reporting = time.perf_counter() - start
        path = output / f"{role}-{rank}.json"
        pca.write_json(path, report)
        key = str(rank)
        published[key] = public_report(report)
        if role == "train":
            published[key]["train_coordinate_mse"] = report["train_coordinate_mse"]
        verified[key] = dict(
            latent=pca.array_hash(latent),
            reconstruction=pca.array_hash(yhat),
            report=pca.file_binding(path),
        )
        timings[key] = dict(
            projection=projection, inverse=inversion, reporting=reporting
        )
    return published, dict(full_basis=control, ranks=verified), timings


def read_json(path):
    return json.loads(path.read_text())


def run_arm(data, arm, output, *, reference=None, expected=None):
    output.mkdir()
    mass_numbers = data["train"]["species_Z_A"][:, 1]
    train = data["train"]["Y"]
    bounds = (train.min(axis=0), train.max(axis=0))
    start = time.perf_counter()
    train_coordinates = forward(train, mass_numbers, arm)
    train_mapping = time.perf_counter() - start
    timing = {}
    if reference is None:
        pca.write_json(output / "fit-start.json", dict(arm=arm, status="STARTED"))
        basis = pca.fit_coordinate_pca(train_coordinates, timing=timing)
        start = time.perf_counter()
        with (output / "basis.npz").open("xb") as stream:
            np.savez(stream, **basis)
        basis_file = pca.file_binding(output / "basis.npz")
        persistence = time.perf_counter() - start
    else:
        start = time.perf_counter()
        pca.need(
            read_json(reference / "result.json") == expected and expected["arm"] == arm,
            "reference arm record identity",
        )
        basis_path = reference / "basis.npz"
        basis_file = pca.file_binding(basis_path)
        pca.need(basis_file == expected["basis_file"], "reference basis file identity")
        with np.load(basis_path, allow_pickle=False) as stored:
            basis = {name: stored[name] for name in stored.files}
        pca.validate_basis(basis)
        persistence = time.perf_counter() - start
    basis_arrays = {name: pca.array_hash(value) for name, value in basis.items()}
    if reference is not None:
        pca.need(
            basis_arrays == expected["basis_arrays"], "reference basis array identity"
        )
    # No held-out coordinate is mapped before the training-only fit and save.
    start = time.perf_counter()
    validation_coordinates = forward(data["validation"]["Y"], mass_numbers, arm)
    validation_mapping = time.perf_counter() - start
    reports, verified, role_timing = {}, {}, {}
    for role, coordinates in zip(
        pca.ROLES, (train_coordinates, validation_coordinates), strict=True
    ):
        reports[role], verified[role], role_timing[role] = evaluate_role(
            data[role], coordinates, basis, mass_numbers, bounds, arm, role, output
        )
    if reference is not None:
        pca.need(
            verified == expected["verified"], "reload differs from primary outputs"
        )
        for role, result in verified.items():
            for rank, checks in result["ranks"].items():
                pca.need(
                    pca.file_binding(reference / f"{role}-{rank}.json")
                    == checks["report"],
                    "retained report identity",
                )
    record = dict(
        arm=arm,
        basis_file=basis_file,
        basis_arrays=basis_arrays,
        verified=verified,
        seconds=dict(
            fit=timing,
            basis_io=persistence,
            train_mapping=train_mapping,
            validation_mapping=validation_mapping,
            ranks=role_timing,
        ),
    )
    pca.write_json(output / "result.json", record)
    pca.write_json(output / "aggregates.json", reports)
    return record, reports


def preflight(source, protocol_sha256, *, protocol=PROTOCOL):
    pca.need(sys.version_info[:3] == (3, 12, 9), "expected Python 3.12.9")
    threads = {key: os.environ.get(key) for key in pca.THREAD_VARS}
    pca.need(all(value == "1" for value in threads.values()), "BLAS thread settings")
    pca.need(
        subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        == source
        and not subprocess.check_output(["git", "status", "--porcelain"], text=True),
        "source mismatch or dirty checkout",
    )
    for module in (Path(__file__), Path(pca.__file__), Path(benchmark.__file__)):
        pca.need(
            pca.file_binding(module)
            == pca.file_binding(Path("src/crucible") / module.name),
            "installed source differs for " + module.name,
        )
    pca.need(pca.file_binding(protocol)["sha256"] == protocol_sha256, "protocol digest")
    pca.need(pca.file_binding(BASELINE)["sha256"] == BASELINE_SHA256, "baseline digest")
    return dict(
        source=source,
        protocol_sha256=protocol_sha256,
        baseline_sha256=BASELINE_SHA256,
        lock=pca.file_binding("uv.lock"),
        numpy=np.__version__,
        scipy=scipy.__version__,
        python=platform.python_version(),
        machine=platform.machine(),
        system=platform.system(),
        blas=scipy.show_config(mode="dicts")["Build Dependencies"]["blas"]["name"],
        threads=threads,
    )


def run(args):
    environment = preflight(args.source, args.protocol_sha256)
    campaign = args.campaign.resolve()
    pca.need(
        campaign.is_relative_to(Path(".local").resolve()),
        "use an ignored .local campaign directory",
    )
    reference = None
    if args.mode == "primary":
        campaign.mkdir()
    else:
        reference = campaign / "primary"
        prior = read_json(reference / "receipt.json")
        pca.need(
            prior["status"] == "PASS" and prior["environment"] == environment,
            "reload requires complete primary with identical provenance",
        )
    output = campaign / args.mode
    output.mkdir()
    start = time.perf_counter()
    pca.write_json(output / "start.json", dict(mode=args.mode, environment=environment))
    records = {}
    try:
        data, contract = resolve_inputs(args.access, read_json(BASELINE)["inputs"])
        loading = time.perf_counter() - start
        pca.write_json(output / "contract.json", contract)
        if reference is not None:
            pca.need(
                contract == read_json(reference / "contract.json"),
                "reload input contract",
            )
        reports = {}
        for arm in ARMS:
            records[arm], reports[arm] = run_arm(
                data,
                arm,
                output / arm,
                reference=None if reference is None else reference / arm,
                expected=None if reference is None else prior["arms"][arm],
            )
        receipt = dict(
            status="PASS",
            mode=args.mode,
            environment=environment,
            fit_starts=3 if reference is None else 0,
            seconds_loading=loading,
            seconds_total=time.perf_counter() - start,
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            * (1 if sys.platform == "darwin" else 1024),
            arms=records,
        )
        if reference is not None:
            pca.write_json(
                output / "public-summary.json",
                dict(
                    primary=prior,
                    reload=receipt,
                    aggregates=reports,
                ),
            )
        pca.write_json(output / "receipt.json", receipt)
    except BaseException as error:
        pca.write_json(
            output / "failure.json",
            dict(
                status="FAILED",
                error=type(error).__name__,
                detail=str(error),
                seconds_total=time.perf_counter() - start,
                fit_starts=sum(
                    (output / arm / "fit-start.json").exists() for arm in ARMS
                ),
                completed_arms=list(records),
            ),
        )
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("primary", "reload"))
    parser.add_argument("--source", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--access", required=True, type=Path)
    parser.add_argument("--campaign", required=True, type=Path)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
