"""Complete Phase 3A reporting from retained arrays and checked snapshots."""

import argparse
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from crucible import pca_reconstruction as p

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def report(directory, role, rank, data, output):
    stem = f"{role}-rank{rank}"
    with np.load(directory / f"{stem}.npz", allow_pickle=False) as saved:
        yhat = saved["Yhat"]
    y = data["Y"]
    p.need(yhat.shape == y.shape and np.isfinite(yhat).all(), "saved Yhat shape/domain")
    original = json.loads((directory / f"{stem}.json").read_text())

    started = time.perf_counter()
    metrics = p.mass_fraction_errors(y, yhat, data["species_Z_A"][:, 1])
    reporting_seconds = time.perf_counter() - started
    for field in ("A_weighted_rms", "A_weighted_state_L1"):
        p.need(metrics[field] == original["constraints"][field], "retained " + field)
    state_rms = metrics["A_weighted_state_rms"]
    original["constraints"]["A_weighted_state_rms"] = state_rms

    saved_report = output / f"{stem}.json"
    started = time.perf_counter()
    p.write_json(saved_report, original)
    json_persistence_seconds = time.perf_counter() - started
    return dict(
        A_weighted_state_rms=state_rms,
        A_weighted_reporting_seconds=reporting_seconds,
        full_supplemented_report_json_persistence_seconds=json_persistence_seconds,
        supplemented_report=p.file_binding(saved_report),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("access", "primary", "reload", "reproduction", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    p.need(all(os.environ.get(k) == "1" for k in p.THREAD_VARS), "BLAS thread settings")
    source = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    tracked_changes = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, text=True
    )
    p.need(not tracked_changes, "tracked source must be clean")
    module = p.file_binding(p.__file__)
    p.need(
        module == p.file_binding(ROOT / "src/crucible/pca_reconstruction.py"),
        "installed module source",
    )
    p.need(
        p.file_binding(HERE / "PROTOCOL.md")["sha256"] == p.PROTOCOL_SHA256,
        "protocol bytes",
    )
    aggregate_path = HERE / "results.json"
    original = json.loads(aggregate_path.read_text())
    p.need(
        original["protocol_sha256"] == p.PROTOCOL_SHA256, "retained results protocol"
    )

    snapshots = {
        role: p.load_benchmark(
            p.NAME, p.VERSION, use="state_training", split=role, config=args.access
        )
        for role in p.ROLES
    }
    contract = p.data_contract(snapshots)
    for key in ("shared", "roles"):
        p.need(contract[key] == original["inputs"][key], "retained input " + key)
    retained = {
        "primary": args.primary,
        "reload": args.reload,
        "reproduction": args.reproduction,
    }
    for mode, directory in retained.items():
        record = original["records"][mode]
        p.need(
            p.file_binding(directory / "result.json") == record["result_file"],
            "retained " + mode,
        )
        p.verify_run(directory, contract)

    args.output.mkdir(parents=True)
    ranks = {role: {} for role in p.ROLES}
    for role in p.ROLES:
        for rank in p.RANKS:
            for suffix in ("npz", "json"):
                name = f"{role}-rank{rank}.{suffix}"
                binding = original["records"]["primary"]["artifacts"][name]
                for mode in ("reload", "reproduction"):
                    p.need(
                        binding == original["records"][mode]["artifacts"][name],
                        "retained " + mode + " " + name,
                    )
            ranks[role][str(rank)] = report(
                args.primary, role, rank, snapshots[role], args.output
            )
    p.write_json(
        args.output / "supplement.json",
        dict(
            protocol_sha256=p.PROTOCOL_SHA256,
            source=source,
            script=p.file_binding(__file__),
            installed_module=module,
            lock=p.file_binding(ROOT / "uv.lock"),
            environment=dict(
                python=sys.version.split()[0],
                numpy=np.__version__,
                platform=platform.platform(),
                threads={k: os.environ[k] for k in p.THREAD_VARS},
            ),
            retained_public_results=p.file_binding(aggregate_path),
            retained_results={
                mode: original["records"][mode]["result_file"] for mode in retained
            },
            checked_input_contract_sha256=p.digest(p.json_bytes(contract)),
            scope="Saved train/validation reconstructions. Times cover A-weighted statistics and full supplemented JSON serialization/write only.",
            ranks=ranks,
        ),
    )


if __name__ == "__main__":
    main()
