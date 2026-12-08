"""Weighted low-rank offset-log reconstruction for the extension of #62."""

import argparse
import gzip
import json
import resource
import sys
import time
from pathlib import Path

import numpy as np
from scipy.linalg import svd

from crucible import pca_reconstruction as pca
from crucible import pca_transforms as frozen

PROTOCOL = Path("experiments/pca_transforms/WEIGHTED_PROTOCOL.md")
REFERENCE = Path("experiments/pca_transforms/results.json.gz")
REFERENCE_SHA256 = "0660a68e36b7143582c48c821df047c4cdc09952159eaef74b0ca913b7801c54"
THRESHOLD = 1e-6
HIGH_WEIGHT = 100.0
MAX_SWEEPS = 64


def abundance_weights(y):
    return np.where(y >= THRESHOLD, HIGH_WEIGHT, 1.0)


def weighted_projection(centered, weights, basis):
    """Solve each snapshot's positive-weight least squares problem using QR."""
    scores = np.empty((len(centered), len(basis)), dtype=np.float64)
    for start in range(0, len(centered), 256):
        block = slice(start, start + 256)
        root = np.sqrt(weights[block])
        design = root[:, :, None] * basis.T
        q, r = np.linalg.qr(design, mode="reduced")
        rhs = q.transpose(0, 2, 1) @ (root * centered[block])[:, :, None]
        scores[block] = np.linalg.solve(r, rhs)[:, :, 0]
    return pca.coordinate_matrix(scores)


def log_metrics(centered, estimate, weights):
    squared = (centered - estimate) ** 2
    metrics = dict(
        weighted_mse=float(np.sum(weights * squared) / np.sum(weights)),
        unweighted_mse=float(np.mean(squared)),
    )
    pca.json_bytes(metrics)
    return metrics


def check_basis(basis, rank, width):
    pca.coordinate_matrix(basis)
    pca.need(basis.shape == (rank, width), "weighted basis dimensions")
    pca.need(
        np.max(abs(basis @ basis.T - np.eye(rank))) <= 1e-12,
        "weighted basis orthogonality",
    )


def fit_subspace(centered, weights, initial):
    rank, width = initial.shape
    check_basis(initial, rank, width)
    estimate = weighted_projection(centered, weights, initial) @ initial
    trace = [log_metrics(centered, estimate, weights)["weighted_mse"]]
    step = weights / weights.max()
    status = "SWEEP_CAP"
    for _ in range(MAX_SWEEPS):
        surrogate = estimate + step * (centered - estimate)
        _, _, components = svd(
            surrogate, full_matrices=False, lapack_driver="gesdd", check_finite=True
        )
        basis = components[:rank].copy()
        estimate = (surrogate @ basis.T) @ basis
        loss = log_metrics(centered, estimate, weights)["weighted_mse"]
        previous = trace[-1]
        scale = max(1.0, previous)
        pca.need(loss <= previous + 1e-12 * scale, "weighted objective increased")
        trace.append(loss)
        if previous - loss <= 1e-7 * scale:
            status = "IMPROVEMENT_TOLERANCE"
            break
    check_basis(basis, rank, width)
    projected = weighted_projection(centered, weights, basis) @ basis
    reprojection = log_metrics(centered, projected, weights)["weighted_mse"]
    pca.need(
        reprojection <= trace[-1] + 1e-12 * max(1.0, trace[-1]),
        "final weighted projection increased objective",
    )
    return basis, dict(objective=trace, final_projection=reprojection, status=status)


def load_frozen_basis(path):
    payload = REFERENCE.read_bytes()
    pca.need(pca.digest(payload) == REFERENCE_SHA256, "frozen PCA aggregate digest")
    aggregate = json.loads(gzip.decompress(payload))
    primary = aggregate["primary"]
    reload = aggregate["reload"]
    pca.need(
        primary["status"] == reload["status"] == "PASS"
        and primary["fit_starts"] == 3
        and reload["fit_starts"] == 0,
        "incomplete frozen PCA campaign",
    )
    run = primary["arms"]["offset_log"]
    pca.need(
        pca.file_binding(path) == run["basis_file"],
        "frozen offset-log basis file identity",
    )
    with np.load(path, allow_pickle=False) as archive:
        basis = {key: archive[key] for key in archive.files}
    pca.validate_basis(basis)
    pca.need(
        {key: pca.array_hash(value) for key, value in basis.items()}
        == run["basis_arrays"],
        "frozen offset-log basis array identity",
    )
    return basis, run


def evaluate_mode(data, centered, weights, basis, mean, mass, bounds, path):
    start = time.perf_counter()
    scores = weighted_projection(centered, weights, basis)
    estimate = scores @ basis
    decoded = frozen.inverse(estimate + mean, mass, "offset_log")
    decode_seconds = time.perf_counter() - start
    start = time.perf_counter()
    detailed = frozen.score(data, decoded, mass, bounds, "offset_log")
    log = log_metrics(centered, estimate, weights)
    pca.write_json(path, detailed)
    return (
        dict(log=log, physical=frozen.public_report(detailed)),
        dict(
            latent=pca.array_hash(scores),
            reconstruction=pca.array_hash(decoded),
            detailed_report=pca.file_binding(path),
        ),
        dict(
            project_and_decode=decode_seconds,
            report_and_save=time.perf_counter() - start,
        ),
    )


def evaluate_rank(data, coordinates, weights, initial, basis, rank, reference, output):
    mean = initial["mean"]
    mass = data["train"]["species_Z_A"][:, 1]
    train = data["train"]["Y"]
    bounds = train.min(axis=0), train.max(axis=0)
    result, verified, costs = {}, {}, {}
    for role in pca.ROLES:
        u = coordinates[role]
        centered = u - mean
        z = pca.encode_coordinates(u, initial, rank)
        ordinary = pca.decode(z, initial, rank)
        yhat = frozen.inverse(ordinary, mass, "offset_log")
        old = reference["verified"][role]["ranks"][str(rank)]
        pca.need(
            pca.array_hash(z) == old["latent"]
            and pca.array_hash(yhat) == old["reconstruction"],
            "frozen ordinary projection differs from D-047",
        )
        result[role] = dict(
            high_weight_entries=int((weights[role] == HIGH_WEIGHT).sum()),
            ordinary_log=log_metrics(centered, ordinary - mean, weights[role]),
        )
        verified[role] = dict(
            ordinary_latent=old["latent"], ordinary_reconstruction=old["reconstruction"]
        )
        costs[role] = {}
        for mode, v in (
            ("projection_only", initial["components"][:rank]),
            ("weighted_fit", basis),
        ):
            r, fingerprints, timings = evaluate_mode(
                data[role],
                centered,
                weights[role],
                v,
                mean,
                mass,
                bounds,
                output / f"{role}-{mode}.json",
            )
            result[role][mode] = r
            verified[role][mode] = fingerprints
            costs[role][mode] = timings
    return result, verified, costs


def save_or_reload_rank(centered, weights, initial, rank, output, original):
    start = time.perf_counter()
    if original is None:
        pca.write_json(output / "fit-start.json", dict(rank=rank, status="STARTED"))
        basis, trace = fit_subspace(centered, weights, initial[:rank])
        with (output / "basis.npz").open("xb") as stream:
            np.savez(stream, basis=basis)
        binding = pca.file_binding(output / "basis.npz")
        pca.write_json(output / "trace.json", trace)
    else:
        expected, location = original
        path = location / "basis.npz"
        binding = pca.file_binding(path)
        pca.need(binding == expected["basis_file"], "weighted basis file identity")
        with np.load(path, allow_pickle=False) as archive:
            pca.need(archive.files == ["basis"], "weighted basis archive fields")
            basis = archive["basis"]
        check_basis(basis, rank, initial.shape[1])
        trace = frozen.read_json(location / "trace.json")
        pca.need(trace == expected["trace"], "weighted fit trace identity")
        pca.need(
            pca.array_hash(basis) == expected["basis_array"],
            "weighted basis array identity",
        )
    return basis, dict(
        basis_file=binding,
        basis_array=pca.array_hash(basis),
        trace=trace,
        basis_seconds=time.perf_counter() - start,
    )


def public_receipt(receipt):
    """Keep internal convergence traces out of the publication artifact."""
    public = {
        name: receipt[name]
        for name in (
            "status",
            "mode",
            "environment",
            "fit_starts",
            "seconds_loading",
            "seconds_mapping",
            "seconds_total",
            "peak_rss_bytes",
        )
    }
    public["ranks"] = {}
    for rank, record in receipt["ranks"].items():
        trace = record["trace"]
        objectives = trace["objective"]
        scalar_summary = dict(
            initial_weighted_mse=objectives[0],
            terminal_weighted_mse=objectives[-1],
            projected_weighted_mse=trace["final_projection"],
            sweeps=len(objectives) - 1,
            status=trace["status"],
            trace_sha256=pca.digest(pca.json_bytes(trace)),
        )
        public["ranks"][rank] = {
            name: record[name]
            for name in (
                "basis_file",
                "basis_array",
                "basis_seconds",
                "verified",
                "seconds",
            )
        }
        public["ranks"][rank]["optimization"] = scalar_summary
    return public


def run(args):
    environment = frozen.preflight(args.source, args.protocol_sha256, protocol=PROTOCOL)
    pca.need(
        pca.file_binding(__file__)
        == pca.file_binding(Path("src/crucible") / Path(__file__).name),
        "installed weighted solver source differs",
    )
    environment["reference_sha256"] = REFERENCE_SHA256
    campaign = args.campaign.resolve()
    pca.need(
        campaign.is_relative_to(Path(".local").resolve()),
        "use an ignored .local campaign directory",
    )
    primary = campaign / "primary"
    prior = None
    if args.mode == "primary":
        campaign.mkdir()
    else:
        prior = frozen.read_json(primary / "receipt.json")
        pca.need(
            prior["status"] == "PASS" and prior["environment"] == environment,
            "weighted reload requires a complete primary with identical provenance",
        )
    output = campaign / args.mode
    output.mkdir()
    started = time.perf_counter()
    pca.write_json(output / "start.json", dict(mode=args.mode, environment=environment))
    records, public = {}, {}
    try:
        basis, reference = load_frozen_basis(args.reference_basis)
        data, contract = frozen.resolve_inputs(
            args.access, frozen.read_json(frozen.BASELINE)["inputs"]
        )
        loading = time.perf_counter() - started
        pca.write_json(output / "contract.json", contract)
        if prior is not None:
            pca.need(
                contract == frozen.read_json(primary / "contract.json"),
                "weighted reload input contract",
            )
        mass = data["train"]["species_Z_A"][:, 1]
        start = time.perf_counter()
        coordinates = {
            role: frozen.forward(data[role]["Y"], mass, "offset_log")
            for role in pca.ROLES
        }
        weights = {role: abundance_weights(data[role]["Y"]) for role in pca.ROLES}
        center = coordinates["train"] - basis["mean"]
        mapping = time.perf_counter() - start
        for rank in frozen.RANKS:
            key = str(rank)
            location = output / key
            location.mkdir()
            original = None if prior is None else (prior["ranks"][key], primary / key)
            weighted, record = save_or_reload_rank(
                center, weights["train"], basis["components"], rank, location, original
            )
            public[key], signatures, timings = evaluate_rank(
                data, coordinates, weights, basis, weighted, rank, reference, location
            )
            if prior is not None:
                pca.need(
                    signatures == prior["ranks"][key]["verified"],
                    "weighted reload output mismatch",
                )
                for role in pca.ROLES:
                    for mode in ("projection_only", "weighted_fit"):
                        pca.need(
                            pca.file_binding(primary / key / f"{role}-{mode}.json")
                            == signatures[role][mode]["detailed_report"],
                            "weighted retained report identity",
                        )
            records[key] = dict(**record, verified=signatures, seconds=timings)
            pca.write_json(location / "result.json", records[key])
            pca.write_json(location / "aggregates.json", public[key])
        receipt = dict(
            status="PASS",
            mode=args.mode,
            environment=environment,
            fit_starts=len(records) if prior is None else 0,
            ranks=records,
            seconds_loading=loading,
            seconds_mapping=mapping,
            seconds_total=time.perf_counter() - started,
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            * (1 if sys.platform == "darwin" else 1024),
        )
        if prior is not None:
            pca.write_json(
                output / "public-summary.json",
                dict(
                    primary=public_receipt(prior),
                    reload=public_receipt(receipt),
                    aggregates=public,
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
                seconds_total=time.perf_counter() - started,
                fit_starts=sum(
                    (output / str(rank) / "fit-start.json").exists()
                    for rank in frozen.RANKS
                ),
                completed_ranks=list(records),
            ),
        )
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("primary", "reload"))
    parser.add_argument("--source", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--access", required=True, type=Path)
    parser.add_argument("--reference-basis", required=True, type=Path)
    parser.add_argument("--campaign", required=True, type=Path)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
