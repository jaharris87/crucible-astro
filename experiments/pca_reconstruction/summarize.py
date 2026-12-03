"""Publish only aggregates/digests from the four declared private run records."""

import argparse
import json
from pathlib import Path

from crucible import pca_reconstruction as p


def read(directory, name):
    return json.loads((directory / name).read_text())


def sanitized_rank(report):
    omitted = {"by_history", "by_group", "worst_histories_rms", "worst_histories_max"}
    result = {k: v for k, v in report.items() if k not in omitted}
    result["worst_history_RMS_values"] = [
        report["by_history"][h]["pooled"]["rms"] for h in report["worst_histories_rms"]
    ]
    result["worst_history_maximum_values"] = [
        report["by_history"][h]["maximum"] for h in report["worst_histories_max"]
    ]
    return result


def summarize(primary, reload, reproduction, leakage, failed_attempts=()):
    contract = read(primary, "contract.json")
    records = {}
    for mode, directory in (
        ("primary", primary),
        ("reload", reload),
        ("reproduction", reproduction),
        ("leakage", leakage),
    ):
        p.verify_run(directory, contract)
        result = read(directory, "result.json")
        p.need(result["mode"] == mode, "summary run mode")
        records[mode] = dict(
            result=result,
            result_file=p.file_binding(directory / "result.json"),
            artifacts=read(directory, "manifest.json"),
            costs=read(directory, "costs.json"),
        )
        if mode in ("reload", "reproduction"):
            records[mode]["comparison"] = read(directory, "reproduction.json")
            records[mode]["projector_comparison"] = read(
                directory, "basis-comparison.json"
            )
        if mode == "leakage":
            records[mode]["projector_comparison"] = read(
                directory, "leakage-check.json"
            )
    environment = read(primary, "environment.json")
    failures = []
    for directory in failed_attempts:
        failure = read(directory, "failure.json")
        failures.append(
            dict(
                failure_file=p.file_binding(directory / "failure.json"),
                basis_file=p.file_binding(directory / "basis.npz"),
                artifacts={
                    f.name: p.file_binding(f)
                    for f in sorted(directory.iterdir())
                    if f.is_file()
                },
                **{
                    k: failure[k]
                    for k in ("exception", "elapsed", "fit_invocations", "status")
                },
            )
        )
    return dict(
        protocol_sha256=p.PROTOCOL_SHA256,
        acceptance="https://github.com/jaharris87/crucible-astro/issues/54#issuecomment-7289825196",
        interpretation="descriptive native-Y reconstruction only; human acceptance pending",
        inputs={"shared": contract["shared"], "roles": contract["roles"]},
        records=records,
        environment={
            k: environment[k]
            for k in (
                "python",
                "numpy",
                "scipy",
                "machine",
                "processor",
                "threads",
                "hardware",
                "lock",
                "installed_module",
            )
        },
        numerical_backend={
            k: environment["blas"]["Build Dependencies"][k]["name"]
            for k in ("blas", "lapack")
        },
        ranks={
            role: {
                str(k): sanitized_rank(read(primary, f"{role}-rank{k}.json"))
                for k in p.RANKS
            }
            for role in p.ROLES
        },
        fit_invocations=sum(r["result"]["fit_invocations"] for r in records.values())
        + sum(r["fit_invocations"] for r in failures),
        failures=failures,
        supplied_successful_runs=len(records),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("primary", "reload", "reproduction", "leakage", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--failed-attempt", action="append", type=Path, default=[])
    args = parser.parse_args()
    p.write_json(
        args.output,
        summarize(
            args.primary,
            args.reload,
            args.reproduction,
            args.leakage,
            args.failed_attempt,
        ),
    )
