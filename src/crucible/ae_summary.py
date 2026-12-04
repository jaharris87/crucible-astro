"""Sanitized aggregate reporting for the bounded Phase 3B experiment."""

import argparse
import json
from pathlib import Path

import numpy as np

from crucible import ae_campaign as campaign
from crucible import ae_reconstruction as ae
from crucible import pca_reconstruction as pca


def sanitize_report(report):
    """Remove detailed history/group identities while retaining worst values."""
    omitted = {"by_history", "by_group", "worst_histories_rms", "worst_histories_max"}
    clean = {key: value for key, value in report.items() if key not in omitted}
    clean["worst_history_RMS_values"] = [
        report["by_history"][key]["pooled"]["rms"]
        for key in report["worst_histories_rms"]
    ]
    clean["worst_history_maximum_values"] = [
        report["by_history"][key]["maximum"] for key in report["worst_histories_max"]
    ]
    return clean


def check_pca_inputs(contract, pca_inputs):
    """Require matching checked populations before comparing rank-16 metrics."""
    if any(contract.get(key) != pca_inputs.get(key) for key in ("shared", "roles")):
        raise ValueError("PCA input contract mismatch")


def check_pca_results_binding(path, supplement):
    """Reject a changed PCA result even if its input contract remains unchanged."""
    if pca.file_binding(path) != supplement.get("retained_public_results"):
        raise ValueError("frozen PCA results binding mismatch")


def verify_campaign(root, source):
    """Verify manifests and independently compare retained public-schema outputs."""
    root = Path(root)
    if {entry.name for entry in root.iterdir()} != {
        "primary",
        "reload",
        "reproduction",
    }:
        raise ValueError("unaccounted campaign entries")
    primary = root / "primary"
    contract = json.loads((primary / "contract.json").read_text())
    campaign.verify_reference(primary, contract, source)
    expected_fits = {"primary": 1, "reload": 0, "reproduction": 1}
    records = {}
    for mode, fits in expected_fits.items():
        directory = root / mode
        result = json.loads((directory / "result.json").read_text())
        if any(
            result.get(k) != v
            for k, v in {
                "status": "PASS",
                "source": source,
                "protocol_sha256": ae.PROTOCOL_SHA256,
                "mode": mode,
                "fit_invocations": fits,
            }.items()
        ):
            raise ValueError("run status, source or fit count mismatch")
        manifest_path = directory / "manifest.json"
        if result.get("manifest") != pca.file_binding(manifest_path):
            raise ValueError("run manifest mismatch")
        manifest = json.loads(manifest_path.read_text())
        required = {
            "attempt.json",
            "contract.json",
            "representation.npz",
            "representation.json",
            "fit.json",
            "train.npz",
            "train.json",
            "validation.npz",
            "validation.json",
            "costs.json",
            "environment.json",
        }
        if mode != "primary":
            required.add("comparison.json")
        if fits:
            required.update({"fit-started.json", "trace.jsonl"})
        if not required.issubset(manifest):
            raise ValueError("run manifest incomplete")
        for name, binding in manifest.items():
            if Path(name).name != name or pca.file_binding(directory / name) != binding:
                raise ValueError("run artifact mismatch: " + name)
        if json.loads((directory / "contract.json").read_text()) != contract:
            raise ValueError("run contract mismatch")
        records[mode] = {
            "result": result,
            "result_binding": pca.file_binding(directory / "result.json"),
            "manifest": manifest,
        }

    original_model, original_transform = ae.load_artifact(primary, contract)
    original_fit = json.loads((primary / "fit.json").read_text())
    original_trace = [
        json.loads(line) for line in (primary / "trace.jsonl").read_text().splitlines()
    ]
    for mode in ("reload", "reproduction"):
        directory = root / mode
        model, transform = ae.load_artifact(directory, contract)
        comparison = json.loads((directory / "comparison.json").read_text())
        if (
            campaign.compare_models(
                original_model, original_transform, model, transform, mode
            )
            != comparison["model"]
        ):
            raise ValueError("model comparison mismatch")
        fit = json.loads((directory / "fit.json").read_text())
        if mode == "reload":
            if fit != original_fit:
                raise ValueError("reload checkpoint mismatch")
        else:
            trace = [
                json.loads(line)
                for line in (directory / "trace.jsonl").read_text().splitlines()
            ]
            if (
                ae.compare_reports(original_trace, trace, boundary_signs=False)
                != comparison["trace_differences"]
            ):
                raise ValueError("trace comparison mismatch")
            if (
                ae.compare_reports(original_fit, fit, boundary_signs=False)
                != comparison["fit_differences"]
            ):
                raise ValueError("fit comparison mismatch")
        for role in ("train", "validation"):
            with (
                np.load(primary / f"{role}.npz", allow_pickle=False) as first,
                np.load(directory / f"{role}.npz", allow_pickle=False) as second,
            ):
                a, b = first["Yhat"], second["Yhat"]
                if (
                    a.shape != b.shape
                    or not np.isfinite(a).all()
                    or not np.isfinite(b).all()
                ):
                    raise ValueError("invalid reconstruction arrays")
                diff = float(np.max(abs(a - b)))
                changed = (a < 0) != (b < 0)
                if np.any(changed & ((abs(a) > 1e-12) | (abs(b) > 1e-12))):
                    raise ValueError("non-boundary sign difference")
                expected = comparison[role]
                if (
                    diff != expected["max_absolute_error"]
                    or diff > expected["tolerance"]
                    or int(changed.sum()) != expected["changed_negative_components"]
                ):
                    raise ValueError("reconstruction comparison mismatch")
            left = json.loads((primary / f"{role}.json").read_text())
            right = json.loads((directory / f"{role}.json").read_text())
            differences = ae.compare_reports(
                left, right, boundary_signs=bool(changed.any())
            )
            if differences != comparison["metric_differences"][role]:
                raise ValueError("metric comparison mismatch")
    return {
        "contract": contract,
        "records": records,
        "fit_invocations": sum(expected_fits.values()),
    }


def build_summary(root, source, pca_results_path, pca_supplement_path):
    """Bind verified runs to matching 3A evidence and return sanitized aggregates."""
    root = Path(root)
    verified = verify_campaign(root, source)
    contract = verified["contract"]
    ae.check_contract(contract)
    pca_results_path, pca_supplement_path = (
        Path(pca_results_path),
        Path(pca_supplement_path),
    )
    pca_results = json.loads(pca_results_path.read_text())
    supplement = json.loads(pca_supplement_path.read_text())
    check_pca_inputs(contract, pca_results["inputs"])
    if (
        pca.file_binding(pca_supplement_path)["sha256"]
        != "8d9abb5205c65f5b740cb3db5e0568e87ef7316765aa70ce87aaa1a7d8da6ea0"
    ):
        raise ValueError("frozen PCA supplement mismatch")
    check_pca_results_binding(pca_results_path, supplement)
    records = {}
    environment_keys = (
        "python",
        "numpy",
        "scipy",
        "torch",
        "platform",
        "machine",
        "processor",
        "logical_cpus",
        "torch_intraop",
        "torch_interop",
        "deterministic_algorithms",
        "threads",
        "peak_rss",
        "peak_rss_units",
        "lock",
    )
    for mode in ("primary", "reload", "reproduction"):
        directory = root / mode
        record = verified["records"][mode]
        environment = json.loads((directory / "environment.json").read_text())
        records[mode] = {
            "result": record["result"],
            "result_binding": record["result_binding"],
            "manifest": record["manifest"],
            "costs": json.loads((directory / "costs.json").read_text()),
            "environment": {key: environment[key] for key in environment_keys},
        }
        if mode != "primary":
            comparison = json.loads((directory / "comparison.json").read_text())
            records[mode]["comparison"] = {
                "model_max_parameter_error": comparison["model"]["max_parameter_error"],
                "train": comparison["train"],
                "validation": comparison["validation"],
                "trace_difference_count": len(comparison["trace_differences"]),
                "fit_difference_count": len(comparison["fit_differences"]),
                "metric_difference_counts": {
                    role: len(comparison["metric_differences"][role])
                    for role in ("train", "validation")
                },
            }
    results = {}
    for role in ("train", "validation"):
        report = json.loads((root / "primary" / f"{role}.json").read_text())
        pca_rank = pca_results["ranks"][role]["16"]
        if any(
            key in pca_rank
            for key in (
                "by_history",
                "by_group",
                "worst_histories_rms",
                "worst_histories_max",
            )
        ):
            raise ValueError("PCA aggregate contains private identities")
        results[role] = {
            "optimization_space_mse": report["optimization_space_mse"],
            "raw": sanitize_report(report["raw"]),
            "projected": sanitize_report(report["projected"]),
            "projection_effect": report["projection_effect"],
            "pca_rank16": pca_rank,
            "pca_rank16_A_weighted_state_rms": supplement["ranks"][role]["16"][
                "A_weighted_state_rms"
            ],
        }
    return {
        "schema": "crucible.phase3b-ae.aggregate.v1",
        "source": source,
        "protocol_sha256": ae.PROTOCOL_SHA256,
        "acceptance": "https://github.com/jaharris87/crucible-astro/issues/56#issuecomment-7385509405",
        "scope": "finite train/validation snapshot reconstruction; no dynamics or physical-use claim",
        "input_contract": {
            "shared": contract["shared"],
            "roles": contract["roles"],
            "species_Z_A_sha256": contract["species_Z_A_sha256"],
        },
        "fit_invocations": verified["fit_invocations"],
        "failed_attempts": 0,
        "fit": json.loads((root / "primary" / "fit.json").read_text()),
        "records": records,
        "results": results,
        "pca_results_binding": pca.file_binding(pca_results_path),
        "pca_supplement_binding": pca.file_binding(pca_supplement_path),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", required=True, type=Path)
    parser.add_argument("--source", required=True)
    parser.add_argument("--pca-results", required=True, type=Path)
    parser.add_argument("--pca-supplement", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    pca.write_json(
        args.output,
        build_summary(
            args.campaign, args.source, args.pca_results, args.pca_supplement
        ),
    )


if __name__ == "__main__":
    main()
