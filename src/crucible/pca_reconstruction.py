"""The bounded D-044 native-Y reconstruction diagnostic; no kinetics calls."""

import argparse
import hashlib
import json
import os
import platform
import resource
import subprocess
import sys
import time
import traceback
from pathlib import Path

import numpy as np
import scipy
from scipy.linalg import svd

from crucible.benchmark import NAME, VERSION, load_benchmark

PROTOCOL_SHA256 = "49a7f78fa7416a4ab94f8f4a71e58cfc029a1034fd86ddbb17dd753bc111b3a1"
RANKS = (0, 2, 4, 8, 16, 32, 64, 160)
ROLES = ("train", "validation")
THREAD_VARS = (
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "BLIS_NUM_THREADS",
)


def need(ok, message):
    if not ok:
        raise ValueError("PCA: " + message)


def json_bytes(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def file_binding(path):
    raw = Path(path).read_bytes()
    return {"sha256": digest(raw), "bytes": len(raw)}


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def array_hash(array):
    return digest(json_bytes([array.dtype.str, list(array.shape)]) + array.tobytes())


def physical_y(values):
    y = np.asarray(values)
    need(
        y.dtype == np.float64 and y.ndim == 2 and min(y.shape) > 0,
        "Y must be a nonempty binary64 matrix",
    )
    need(np.isfinite(y).all(), "nonfinite input Y")
    need((y >= 0).all(), "negative input Y")
    need((y.sum(axis=1) > 0).all(), "nonpositive input inventory")
    return y


def fit_pca(values, *, timing=None):
    """Fit one pooled centered basis. No held-out argument or mutable fit state."""
    start = time.perf_counter()
    return _fit_pca(physical_y(values), start, timing)


def coordinate_matrix(values):
    """Validate finite binary64 coordinates, which may be signed."""
    coordinates = np.asarray(values)
    need(
        coordinates.dtype == np.float64
        and coordinates.ndim == 2
        and min(coordinates.shape) > 0
        and np.isfinite(coordinates).all(),
        "coordinates must be a nonempty finite binary64 matrix",
    )
    return coordinates


def fit_coordinate_pca(values, *, timing=None):
    """Fit the native PCA algorithm to coordinates already mapped from Y."""
    start = time.perf_counter()
    return _fit_pca(coordinate_matrix(values), start, timing)


def _fit_pca(y, start, timing):
    need(y.shape[0] >= y.shape[1], "full basis requires rows >= features")
    mean = y.sum(axis=0) / len(y)
    centered = y - mean
    prepared = time.perf_counter()
    _, singular, components = svd(
        centered, full_matrices=False, lapack_driver="gesdd", check_finite=True
    )
    decomposed = time.perf_counter()
    signs = np.sign(
        components[np.arange(len(components)), np.argmax(abs(components), axis=1)]
    )
    components *= signs[:, None]
    basis = dict(
        mean=mean,
        components=components,
        singular_values=singular,
        constant_mask=np.all(y == y[0], axis=0),
        n_train=np.array(len(y)),
    )
    validate_basis(basis)
    if timing is not None:
        timing.update(
            preprocessing=prepared - start,
            SVD=decomposed - prepared,
            total=time.perf_counter() - start,
        )
    return basis


def validate_basis(basis):
    need(
        set(basis)
        == {"mean", "components", "singular_values", "constant_mask", "n_train"},
        "basis fields",
    )
    m = len(basis["mean"])
    for key, shape in (
        ("mean", (m,)),
        ("components", (m, m)),
        ("singular_values", (m,)),
    ):
        a = basis[key]
        need(
            a.dtype == np.float64 and a.shape == shape and np.isfinite(a).all(),
            "invalid basis " + key,
        )
    need(
        basis["constant_mask"].dtype == np.bool_
        and basis["constant_mask"].shape == (m,),
        "constant mask",
    )
    need(
        basis["n_train"].shape == ()
        and basis["n_train"].dtype.kind in "iu"
        and int(basis["n_train"]) >= m,
        "training count",
    )
    s = basis["singular_values"]
    need((s >= 0).all() and (np.diff(s) <= 0).all(), "singular value order/domain")
    v = basis["components"]
    need(np.max(abs(v @ v.T - np.eye(m))) <= 1e-12, "orthogonality")


def encode(values, basis, rank):
    return _encode(physical_y(values), basis, rank)


def encode_coordinates(values, basis, rank):
    return _encode(coordinate_matrix(values), basis, rank)


def _encode(y, basis, rank):
    need(type(rank) is int and 0 <= rank <= len(basis["mean"]), "rank")
    need(y.shape[1] == len(basis["mean"]), "species dimension")
    z = (y - basis["mean"]) @ basis["components"][:rank].T
    need(np.isfinite(z).all(), "nonfinite encoded state")
    return z


def decode(z, basis, rank):
    need(type(rank) is int and 0 <= rank <= len(basis["mean"]), "rank")
    z = np.asarray(z)
    need(
        z.dtype == np.float64
        and z.ndim == 2
        and z.shape[1] == rank
        and len(z) > 0
        and np.isfinite(z).all(),
        "latent shape/domain",
    )
    yhat = z @ basis["components"][:rank] + basis["mean"]
    need(np.isfinite(yhat).all(), "nonfinite decoded state")
    return yhat


def save_basis(directory, basis, contract):
    validate_basis(basis)
    directory = Path(directory)
    with (directory / "basis.npz").open("xb") as stream:
        np.savez(stream, **basis)
    manifest = dict(
        schema="crucible.pca-reconstruction.v1",
        protocol_sha256=PROTOCOL_SHA256,
        contract=contract,
        payload=file_binding(directory / "basis.npz"),
        arrays={k: array_hash(v) for k, v in basis.items()},
    )
    write_json(directory / "basis.json", manifest)


def load_basis(directory, contract):
    directory = Path(directory)
    manifest = json.loads((directory / "basis.json").read_text())
    need(
        manifest["schema"] == "crucible.pca-reconstruction.v1"
        and manifest["protocol_sha256"] == PROTOCOL_SHA256,
        "basis schema/protocol",
    )
    need(manifest["contract"] == contract, "basis data/species/membership contract")
    need(
        manifest["payload"] == file_binding(directory / "basis.npz"),
        "basis payload identity",
    )
    with np.load(directory / "basis.npz", allow_pickle=False) as archive:
        basis = {k: archive[k] for k in archive.files}
    validate_basis(basis)
    need(
        manifest["arrays"] == {k: array_hash(v) for k, v in basis.items()},
        "basis array identity",
    )
    return basis


def quantiles(values):
    a = np.asarray(values).ravel()
    if not len(a):
        return dict(count=0, status="EMPTY_POPULATION", quantiles=None)
    return dict(
        count=len(a),
        status="OK",
        quantiles=dict(
            zip(
                ("p50", "p90", "p99", "max"),
                np.quantile(a, [0.5, 0.9, 0.99, 1], method="linear").tolist(),
                strict=True,
            )
        ),
    )


def scalar_errors(values):
    a = np.asarray(values).ravel()
    if not len(a):
        return dict(
            count=0,
            status="EMPTY_POPULATION",
            bias=None,
            mae=None,
            rms=None,
            absolute=quantiles(a),
        )
    return dict(
        count=len(a),
        status="OK",
        bias=float(a.mean()),
        mae=float(abs(a).mean()),
        rms=float(np.sqrt(np.mean(a * a))),
        absolute=quantiles(abs(a)),
    )


def weighted_errors(error, histories, groups):
    """Group weighting is history-first, including within each reporting stratum."""
    n, m = error.shape
    if n == 0:
        return dict(
            rows=0,
            components=0,
            histories=0,
            groups=0,
            status="EMPTY_POPULATION",
            pooled=None,
            equal_history=None,
            equal_group=None,
            maximum=None,
        )
    row = np.column_stack(
        (error.mean(axis=1), abs(error).mean(axis=1), np.mean(error * error, axis=1))
    )
    by_h, by_g = [], {}
    for h in np.unique(histories):
        mask = histories == h
        unique_g = np.unique(groups[mask])
        need(len(unique_g) == 1, "history crosses groups")
        value = row[mask].mean(axis=0)
        by_h.append(value)
        by_g.setdefault(int(unique_g[0]), []).append(value)

    def describe(value):
        return dict(
            bias=float(value[0]),
            mae=float(value[1]),
            mse=float(value[2]),
            rms=float(np.sqrt(value[2])),
        )

    return dict(
        rows=n,
        components=n * m,
        histories=len(by_h),
        groups=len(by_g),
        status="OK",
        pooled=describe(row.mean(axis=0)),
        equal_history=describe(np.mean(by_h, axis=0)),
        equal_group=describe(
            np.mean([np.mean(v, axis=0) for v in by_g.values()], axis=0)
        ),
        maximum=float(abs(error).max()),
    )


def constraint_errors(y, yhat, za):
    z, a = za.T
    b, q = y @ a, y @ z
    bhat, qhat = yhat @ a, yhat @ z
    need(np.isfinite(b).all() and (b > 0).all(), "invalid input B")
    ye = q / b
    need(np.isfinite(ye).all() and ((ye >= 0) & (ye <= 1)).all(), "invalid input Ye")
    valid = np.isfinite(bhat) & (bhat > 0)
    yehat = np.full(len(y), np.nan)
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        yehat[valid] = qhat[valid] / bhat[valid]
    valid &= np.isfinite(yehat)
    neg, large = yhat < 0, yhat < -1e-12
    return dict(
        B=scalar_errors(bhat - b),
        B_relative=scalar_errors((bhat - b) / b),
        Q=scalar_errors(qhat - q),
        Ye=scalar_errors(yehat[valid] - ye[valid]),
        invalid_B=int((bhat <= 0).sum()),
        nonfinite_B=int((~np.isfinite(bhat)).sum()),
        invalid_Ye=int((~valid).sum()),
        out_of_range_Ye=int((valid & ((yehat < 0) | (yehat > 1))).sum()),
        input_negative_components=int((y < 0).sum()),
        negative_components=int(neg.sum()),
        negative_states=int(neg.any(axis=1).sum()),
        large_negative_components=int(large.sum()),
        large_negative_states=int(large.any(axis=1).sum()),
        minimum=float(yhat.min()),
        negative_magnitude=quantiles(-yhat[neg]),
        **mass_fraction_errors(y, yhat, a),
    )


def mass_fraction_errors(y, yhat, mass_numbers):
    """Supplementary errors in X=A*Y, retaining one RMS sample per state."""
    error = (yhat - y) * mass_numbers
    squared = error * error
    return dict(
        A_weighted_rms=float(np.sqrt(squared.mean())),
        A_weighted_state_rms=quantiles(np.sqrt(squared.mean(axis=1))),
        A_weighted_state_L1=quantiles(abs(error).sum(axis=1)),
    )


def reference_abundance_masks(y):
    return (
        ("zero", y == 0),
        ("tiny", (y > 0) & (y < 1e-12)),
        ("small", (y >= 1e-12) & (y < 1e-6)),
        ("large", y >= 1e-6),
    )


def reconstruction_metrics(data, yhat, train_min, train_max):
    y = physical_y(data["Y"])
    need(
        yhat.shape == y.shape and np.isfinite(yhat).all(), "reconstruction shape/domain"
    )
    error = yhat - y
    histories, groups = data["particle0"], data["group"]
    report = weighted_errors(error, histories, groups)
    report["component_absolute"] = quantiles(abs(error))
    report["state_rms"] = quantiles(np.sqrt(np.mean(error * error, axis=1)))
    report["per_species"] = [
        dict(
            index=i,
            bias=float(e.mean()),
            mae=float(abs(e).mean()),
            rms=float(np.sqrt(np.mean(e * e))),
            maximum=float(abs(e).max()),
        )
        for i, e in enumerate(error.T)
    ]
    detail = {}
    for key, ids in (("history", histories), ("group", groups)):
        detail[key] = {
            str(int(h)): weighted_errors(
                error[mask := ids == h], histories[mask], groups[mask]
            )
            for h in np.unique(ids)
        }
    report["by_history"], report["by_group"] = detail["history"], detail["group"]
    report["worst_histories_rms"] = sorted(
        detail["history"],
        key=lambda h: (-detail["history"][h]["pooled"]["rms"], int(h)),
    )[:5]
    report["worst_histories_max"] = sorted(
        detail["history"], key=lambda h: (-detail["history"][h]["maximum"], int(h))
    )[:5]
    relative = abs(error) / np.maximum(y, 1e-12)
    report["floored_relative"] = dict(
        rms=float(np.sqrt(np.mean(relative**2))),
        absolute=quantiles(relative),
        floor=1e-12,
        at_or_below_floor=int((y <= 1e-12).sum()),
    )
    report["abundance_bins"] = {}
    for name, mask in reference_abundance_masks(y):
        report["abundance_bins"][name] = dict(
            error=scalar_errors(error[mask]),
            absolute=quantiles(abs(error[mask])),
            relative=scalar_errors(relative[mask]),
        )
    strata = {
        "category:" + str(c): data["category"] == c for c in np.unique(data["category"])
    }
    for field, edges in (("T9", [0, 1, 3, 5, np.inf]), ("rho", [0, 1e6, 1e8, np.inf])):
        for lo, hi in zip(edges[:-1], edges[1:], strict=True):
            strata[f"{field}:[{lo},{hi})"] = (data[field] >= lo) & (data[field] < hi)
    outside = ((y < train_min) | (y > train_max)).any(axis=1)
    strata.update(envelope_inside=~outside, envelope_outside=outside)
    report["strata"] = {
        name: weighted_errors(error[mask], histories[mask], groups[mask])
        for name, mask in strata.items()
    }
    report["constraints"] = constraint_errors(y, yhat, data["species_Z_A"])
    with np.errstate(under="ignore"):
        report["squared_error_underflows"] = int(
            ((error != 0) & (error * error == 0)).sum()
        )
    return report


def data_contract(data):
    shared_keys = (
        "name",
        "version",
        "use",
        "ordered_species",
        "units",
        "overlay_sha256",
        "payload_sha256",
        "membership_sha256",
        "eligibility_sha256",
    )
    shared = {k: data["train"]["metadata"][k] for k in shared_keys}
    need(
        all({k: data[r]["metadata"][k] for k in shared_keys} == shared for r in ROLES),
        "role contract mismatch",
    )
    roles = {}
    for role in ROLES:
        d = data[role]
        physical_y(d["Y"])
        need(
            d["metadata"]["split"] == role and d["metadata"]["use"] == "state_training",
            "wrong role/use",
        )
        need(
            d["Y"].shape[1] == 160 and d["species_Z_A"].shape == (160, 2),
            "native dimensions",
        )
        need(
            np.array_equal(d["species_Z_A"], data["train"]["species_Z_A"]),
            "species order",
        )
        roles[role] = dict(
            rows=len(d["Y"]),
            record_order_sha256=digest(json_bytes(d["record_id"].tolist())),
            Y_sha256=array_hash(d["Y"]),
            histories=len(np.unique(d["particle0"])),
            groups=len(np.unique(d["group"])),
        )
        constraint_errors(d["Y"], d["Y"], d["species_Z_A"])
    for key in ("record_id", "particle0", "group"):
        need(
            not set(data["train"][key].tolist())
            & set(data["validation"][key].tolist()),
            "role overlap",
        )
    return dict(
        shared=shared,
        roles=roles,
        species_Z_A_sha256=array_hash(data["train"]["species_Z_A"]),
    )


def spectrum_report(basis):
    s = basis["singular_values"]
    ranks = tuple(k for k in RANKS if k <= len(s))
    squared = s * s
    total = squared.sum()
    variance = {
        str(k): float(squared[:k].sum() / total) if total else None for k in ranks
    }
    recommended = (
        next(
            (
                k
                for k in ranks
                if 0 < k < len(s) and k <= 64 and variance[str(k)] >= 0.999
            ),
            None,
        )
        if total
        else 0
    )
    return dict(
        explained_variance=variance,
        recommended_rank=recommended,
        numerical_rank=int(
            (s > max(int(basis["n_train"]), len(s)) * np.finfo(float).eps * s[0]).sum()
        ),
        variance_status="OK" if total else "ZERO_TRAINING_VARIANCE",
        relative_cut_gaps={
            str(k): float((s[k - 1] - s[k]) / s[0]) if s[0] else None
            for k in ranks
            if 0 < k < len(s)
        },
        ambiguous_cuts=[
            k for k in ranks if 0 < k < len(s) and (s[k - 1] - s[k] <= 1e-10 * s[0])
        ],
        singular_square_underflows=int(((s != 0) & (squared == 0)).sum()),
        constant_species=np.flatnonzero(basis["constant_mask"]).tolist(),
    )


def evaluate(data, basis, output):
    train = data["train"]["Y"]
    low, high = train.min(axis=0), train.max(axis=0)
    results, costs = {}, {}
    for role in ROLES:
        d = data[role]
        results[role], costs[role] = {}, {}
        previous = np.inf
        for k in RANKS:
            start = time.perf_counter()
            z = encode(d["Y"], basis, k)
            encoding = time.perf_counter() - start
            start = time.perf_counter()
            yhat = decode(z, basis, k)
            decoding = time.perf_counter() - start
            repeated = []
            for _ in range(3):
                start = time.perf_counter()
                zr = encode(d["Y"], basis, k)
                middle = time.perf_counter()
                decode(zr, basis, k)
                repeated.append([middle - start, time.perf_counter() - middle])
            start = time.perf_counter()
            report = reconstruction_metrics(d, yhat, low, high)
            report["constant_feature_departures"] = int(
                ((d["Y"] != train[0])[:, basis["constant_mask"]]).sum()
            )
            tolerance = 1e-12 * max(1.0, float(abs(d["Y"]).max()))
            if k == 160:
                need(report["maximum"] <= tolerance, "full-rank reconstruction")
            if role == "train":
                mse = report["pooled"]["mse"]
                expected = np.sum(basis["singular_values"][k:] ** 2) / train.size
                need(
                    np.isclose(mse, expected, rtol=1e-8, atol=1e-24),
                    "training SVD residual oracle",
                )
                need(mse <= previous + 1e-24, "nonmonotone training MSE")
                previous = mse
                mask = basis["constant_mask"]
                if mask.any():
                    need(
                        np.max(abs(yhat[:, mask] - basis["mean"][mask])) <= tolerance,
                        "training constants",
                    )
            reporting = time.perf_counter() - start
            start = time.perf_counter()
            with (output / f"{role}-rank{k}.npz").open("xb") as stream:
                residual = yhat - d["Y"]
                np.savez(
                    stream,
                    z=z,
                    Yhat=yhat,
                    state_rms=np.sqrt(np.mean(residual * residual, axis=1)),
                    state_max=abs(residual).max(axis=1),
                )
            write_json(output / f"{role}-rank{k}.json", report)
            persistence = time.perf_counter() - start
            results[role][str(k)] = report
            costs[role][str(k)] = dict(
                encoding=encoding,
                decoding=decoding,
                reporting=reporting,
                persistence=persistence,
                repeated_encode_decode=repeated,
                repeat_median=np.median(repeated, axis=0).tolist(),
                repeat_min=np.min(repeated, axis=0).tolist(),
                repeat_max=np.max(repeated, axis=0).tolist(),
            )
    return results, costs


def compare_bases(first, second):
    for key in ("mean", "singular_values"):
        need(
            np.allclose(first[key], second[key], rtol=1e-10, atol=1e-14),
            "reproduction " + key,
        )
    need(
        np.array_equal(first["constant_mask"], second["constant_mask"])
        and int(first["n_train"]) == int(second["n_train"]),
        "reproduction constants/count",
    )
    errors = {}
    for k in RANKS:
        a, b = first["components"][:k], second["components"][:k]
        errors[str(k)] = float(abs(a.T @ a - b.T @ b).max())
        need(errors[str(k)] <= 1e-10, "reproduction retained projector")
    return errors


def compare_results(first, second, data):
    """Compare saved reconstructions and every numerical report field."""
    differences = []

    def compare(a, b, path):
        if isinstance(a, dict):
            need(a.keys() == b.keys(), "report keys " + path)
            for key in a:
                compare(a[key], b[key], path + "/" + key)
        elif isinstance(a, list):
            need(len(a) == len(b), "report list " + path)
            for i, (x, y) in enumerate(zip(a, b, strict=True)):
                compare(x, y, path + "/" + str(i))
        elif isinstance(a, (int, float)) and not isinstance(a, bool):
            if a != b:
                differences.append(dict(field=path, first=a, second=b))
            if path.endswith(("/negative_components", "/negative_states")):
                return  # independently checked against near-zero outputs below
            need(
                a == b
                if isinstance(a, int)
                else np.isclose(a, b, rtol=1e-8, atol=1e-12),
                "report reproduction " + path,
            )
        else:
            need(a == b, "report reproduction " + path)

    reconstruction_errors = {}
    for role in ROLES:
        reconstruction_errors[role] = {}
        for k in RANKS:
            with (
                np.load(first / f"{role}-rank{k}.npz", allow_pickle=False) as aa,
                np.load(second / f"{role}-rank{k}.npz", allow_pickle=False) as bb,
            ):
                a, b = aa["Yhat"], bb["Yhat"]
            error = float(abs(a - b).max())
            need(
                error <= 1e-12 * max(1.0, float(abs(data[role]["Y"]).max())),
                "reproduction reconstruction",
            )
            changed = (a < 0) != (b < 0)
            need(
                not np.any(changed & ((abs(a) > 1e-12) | (abs(b) > 1e-12))),
                "non-boundary negativity difference",
            )
            ra = json.loads((first / f"{role}-rank{k}.json").read_text())
            rb = json.loads((second / f"{role}-rank{k}.json").read_text())
            compare(ra, rb, f"{role}/{k}")
            reconstruction_errors[role][str(k)] = error
    return dict(
        max_reconstruction_errors=reconstruction_errors, metric_differences=differences
    )


def verify_run(directory, contract):
    directory = Path(directory)
    result = json.loads((directory / "result.json").read_text())
    need(
        result["status"] == "PASS" and result["protocol_sha256"] == PROTOCOL_SHA256,
        "reference run status/protocol",
    )
    need(
        result["manifest"] == file_binding(directory / "manifest.json"),
        "run manifest identity",
    )
    manifest = json.loads((directory / "manifest.json").read_text())
    for name, binding in manifest.items():
        need(Path(name).name == name, "manifest filename")
        need(file_binding(directory / name) == binding, "run artifact identity " + name)
    need(
        json.loads((directory / "contract.json").read_text()) == contract,
        "run contract",
    )


def load_failed_basis(directory, contract, failure_sha256):
    """Recover the observed post-evaluation metadata failure, without SVD."""
    previous = Path(directory)
    need(
        file_binding(previous / "failure.json")["sha256"] == failure_sha256,
        "explicit failed-attempt identity",
    )
    failure = json.loads((previous / "failure.json").read_text())
    need(
        failure["exception"] == "CalledProcessError"
        and failure["fit_invocations"] == 1
        and "sysctl" in failure["message"],
        "only diagnosed hardware-query failure may recover",
    )
    need(not (previous / "result.json").exists(), "not a failed attempt")
    return load_basis(previous, contract)


def run(args):
    if args.mode in ("reproduction", "reload", "leakage"):
        need(args.reference, "reference directory required")
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    start_record = dict(
        mode=args.mode,
        source=args.source,
        protocol_sha256=PROTOCOL_SHA256,
        ranks=list(RANKS),
        status="STARTED",
        command=sys.argv,
        retry_failure_sha256=args.retry_failure_sha256,
        lock=file_binding("uv.lock"),
        installed_module=file_binding(__file__),
        python=sys.version,
        numpy=np.__version__,
        scipy=scipy.__version__,
        threads={k: os.environ.get(k) for k in THREAD_VARS},
    )
    write_json(output / "attempt.json", start_record)
    fit_invocations = 0
    fit_timing = {}
    try:
        need(
            all(os.environ.get(k) == "1" for k in THREAD_VARS),
            "set all documented BLAS thread variables to 1 before Python",
        )
        need(file_binding(args.protocol)["sha256"] == PROTOCOL_SHA256, "protocol bytes")
        need(
            subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
            == args.source,
            "executed source commit",
        )
        need(
            not subprocess.check_output(
                ["git", "status", "--porcelain", "--untracked-files=no"], text=True
            ).strip(),
            "tracked source must be clean",
        )
        data, loading = {}, {}
        for role in ROLES:
            start = time.perf_counter()
            data[role] = load_benchmark(
                NAME, VERSION, use="state_training", split=role, config=args.access
            )
            loading[role] = time.perf_counter() - start
        contract = data_contract(data)
        # Independent pins in accepted protocol, in addition to the checked loader.
        expected = {
            "train": (
                17659,
                274,
                66,
                "59148dfa608fd227ac1501371c11d0f7c0739c18160a130980ef5d8031d751ef",
            ),
            "validation": (
                3220,
                51,
                14,
                "7065b0b8731f4c5569df0ecfc68dd2d258f9e6c175895cf545e6beb7375ce543",
            ),
        }
        need(
            digest(json_bytes(contract["shared"]["ordered_species"]))
            == "762ae10a75a37493d279fd421a0c78ce71d322c4c2193a3ef883a1d8dfa4f3ad",
            "accepted species identity",
        )
        for role, (n, h, g, ids) in expected.items():
            c = contract["roles"][role]
            need(
                (c["rows"], c["histories"], c["groups"], c["record_order_sha256"])
                == (n, h, g, ids),
                "accepted membership identity",
            )
        write_json(output / "contract.json", contract)
        start = time.perf_counter()
        recovery = args.retry_failure_sha256 is not None
        if recovery:
            need(
                args.mode == "primary" and args.reference is not None,
                "failure recovery requires primary and its saved reference",
            )
            previous = Path(args.reference)
            original = load_failed_basis(previous, contract, args.retry_failure_sha256)
            write_json(
                output / "retry.json",
                dict(
                    reference_failure=file_binding(previous / "failure.json"),
                    reason="sandbox blocked hardware metadata after fit/evaluation; saved basis reused",
                    allowance_consumed=True,
                    additional_fit_invocations=0,
                ),
            )
        elif args.reference:
            verify_run(args.reference, contract)
        if args.mode in ("reload", "leakage"):
            original = load_basis(args.reference, contract)
        reference_verification = time.perf_counter() - start
        start = time.perf_counter()
        if args.mode == "reload" or recovery:
            basis = original
        elif args.mode == "leakage":
            # Change held-out values only; they cannot enter the fitting function.
            data["validation"]["Y"] = data["validation"]["Y"] * 2 + 0.125
            write_json(output / "fit-started.json", dict(role=args.mode, invocation=1))
            fit_invocations = 1
            basis = fit_pca(data["train"]["Y"], timing=fit_timing)
            write_json(output / "leakage-check.json", compare_bases(original, basis))
        else:
            write_json(output / "fit-started.json", dict(role=args.mode, invocation=1))
            fit_invocations = 1
            basis = fit_pca(data["train"]["Y"], timing=fit_timing)
        fit_or_reload = time.perf_counter() - start
        start = time.perf_counter()
        save_basis(output, basis, contract)
        basis_write = time.perf_counter() - start
        start = time.perf_counter()
        loaded = load_basis(output, contract)
        need(
            all(array_hash(loaded[k]) == array_hash(basis[k]) for k in basis),
            "serialization identity",
        )
        basis_reload = time.perf_counter() - start
        write_json(output / "spectrum.json", spectrum_report(basis))
        if args.mode == "leakage":
            reports, costs = {}, {}
        else:
            reports, costs = evaluate(data, basis, output)
        if args.reference and args.mode != "leakage":
            original = load_basis(args.reference, contract)
            write_json(output / "basis-comparison.json", compare_bases(original, basis))
            write_json(
                output / "reproduction.json",
                compare_results(Path(args.reference), output, data),
            )
        environment = dict(
            python=sys.version,
            numpy=np.__version__,
            scipy=scipy.__version__,
            platform=platform.platform(),
            machine=platform.machine(),
            processor=platform.processor(),
            threads={k: os.environ.get(k) for k in THREAD_VARS},
            blas=np.show_config(mode="dicts"),
            lock=file_binding("uv.lock"),
            installed_module=file_binding(__file__),
            hardware=(
                subprocess.check_output(
                    [
                        "sysctl",
                        "-n",
                        "hw.model",
                        "machdep.cpu.brand_string",
                        "hw.memsize",
                    ],
                    text=True,
                )
                .strip()
                .splitlines()
                if sys.platform == "darwin"
                else [platform.processor()]
            ),
        )
        write_json(output / "environment.json", environment)
        write_json(
            output / "costs.json",
            dict(
                loading=loading,
                reference_verification=reference_verification,
                fit_or_reload=fit_or_reload,
                fit_detail=fit_timing,
                basis_write=basis_write,
                basis_reload=basis_reload,
                ranks=costs,
                elapsed=time.perf_counter() - started,
                peak_RSS_native_units=resource.getrusage(
                    resource.RUSAGE_SELF
                ).ru_maxrss,
                RSS_unit="bytes" if sys.platform == "darwin" else "KiB",
            ),
        )
        write_json(
            output / "manifest.json",
            {p.name: file_binding(p) for p in sorted(output.iterdir()) if p.is_file()},
        )
        write_json(
            output / "result.json",
            dict(
                status="PASS",
                source=args.source,
                protocol_sha256=PROTOCOL_SHA256,
                mode=args.mode,
                fit_invocations=fit_invocations,
                retry_allowance_consumed=recovery,
                peak_RSS_native_units=resource.getrusage(
                    resource.RUSAGE_SELF
                ).ru_maxrss,
                spectrum=spectrum_report(basis),
                manifest=file_binding(output / "manifest.json"),
            ),
        )
    except BaseException as exc:
        write_json(
            output / "failure.json",
            dict(
                status="FAILED",
                exception=type(exc).__name__,
                message=str(exc),
                traceback=traceback.format_exc(),
                elapsed=time.perf_counter() - started,
                fit_invocations=fit_invocations,
                peak_RSS_native_units=resource.getrusage(
                    resource.RUSAGE_SELF
                ).ru_maxrss,
            ),
        )
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode", choices=("primary", "reload", "reproduction", "leakage")
    )
    parser.add_argument("--access", required=True)
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--reference")
    parser.add_argument("--retry-failure-sha256")
    run(parser.parse_args())


if __name__ == "__main__":
    main()
