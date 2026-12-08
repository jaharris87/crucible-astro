"""Verify retained D-046 attempts and export aggregate-only evidence."""

import argparse
import hashlib
from pathlib import Path

from crucible import ae_reconstruction as ae
from crucible import composition_campaign as campaign
from crucible import composition_ledger as ledger
from crucible import composition_metrics as metrics
from crucible import composition_model as model
from crucible import pca_reconstruction as pca

REFERENCE_FILES = {
    "pca": (
        Path("experiments/pca_reconstruction/results.json"),
        "562e1cbbdf2628a17b5ef4ee8e5d0e46e1ed876bbcd7f4ebc0bcb3af0d976200",
    ),
    "ae": (
        Path("experiments/ae_reconstruction/results.json"),
        "48c2bad11fd2f8660ed706f139f59451e5143f07d8c9c7f496326666d21fa29b",
    ),
}
ENVIRONMENT_KEYS = (
    "system",
    "release",
    "machine",
    "cpu",
    "python",
    "numpy",
    "scipy",
    "torch",
    "threads",
    "torch_threads",
    "deterministic",
)


def common_metrics(report):
    return {
        "pooled_RMS_Y": report["pooled"]["rms"],
        "equal_history_RMS_Y": report["equal_history"]["rms"],
        "equal_group_RMS_Y": report["equal_group"]["rms"],
        "zero_RMS_Y": report["abundance_bins"]["zero"]["error"]["rms"],
        "tiny_RMS_Y": report["abundance_bins"]["tiny"]["error"]["rms"],
        "pooled_RMS_A_weighted": report["constraints"]["A_weighted_rms"],
        **{
            f"p99_abs_{name}": report["constraints"][name]["absolute"]["quantiles"][
                "p99"
            ]
            for name in ("B", "Q", "Ye")
        },
    }


def frozen_references(contract):
    result = {}
    for name, (path, sha) in REFERENCE_FILES.items():
        binding = pca.file_binding(path)
        pca.need(binding["sha256"] == sha, "frozen aggregate bytes changed")
        frozen = ledger.read_receipt(path)
        input_contract = frozen["inputs"] if name == "pca" else frozen["input_contract"]
        pca.need(
            all(input_contract[key] == contract[key] for key in ("shared", "roles")),
            "frozen aggregate population differs",
        )
        matching = (
            {role: frozen["ranks"][role]["16"] for role in campaign.ROLES}
            if name == "pca"
            else {role: frozen["results"][role]["raw"] for role in campaign.ROLES}
        )
        result[name] = {
            "artifact": binding,
            "matched_metrics": {
                role: common_metrics(report) for role, report in matching.items()
            },
        }
    return result


def sanitization_check(value):
    """Reject actual identifiers and local paths before public persistence."""
    banned_fields = {
        "attempt",
        "by_history",
        "by_group",
        "group_id",
        "history_id",
        "worst_histories_rms",
        "worst_histories_max",
        "traceback",
        "checkout",
        "environment_root",
        "hostname",
        "host_sha256",
        "message",
        "record_id",
        "reference_id",
        "uri",
    }
    if isinstance(value, dict):
        for key, item in value.items():
            pca.need(key not in banned_fields, "unsafe aggregate field")
            sanitization_check(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            sanitization_check(item)
    elif isinstance(value, str):
        pca.need(
            not value.startswith(("/", "~", "file:", "\\"))
            and "/Users/" not in value
            and "/home/" not in value,
            "unsafe local path in aggregate",
        )


def build_summary(root):
    root = ledger.campaign_path(root)
    with ledger.locked(root):
        return _verified_summary(root)


def _verified_summary(root):
    identity = ledger.read_receipt(root / "campaign.json")
    pca.need(
        identity["protocol_sha256"] == campaign.PROTOCOL_SHA, "wrong campaign protocol"
    )
    records = ledger.attempts(root)
    completed, failure, replaced, fit_count = ledger.reconcile(records)
    primary, samples = {}, {}
    run_receipts = []
    data_binding = environment = references = None
    for path, start, fit_started, terminal in records:
        mode, arm, seed = start["slot"]
        record = {
            "number": start["number"],
            "role": mode,
            "arm": arm,
            "seed": seed,
            "source": start["source"],
            "fit_start": int(fit_started),
            "status": terminal["status"] if terminal else "INTERRUPTED",
            "replacement_of": start["replacement"]["number"]
            if start["replacement"]
            else None,
        }
        run_receipts.append(record)
        if (path / "process.json").exists():
            record["process"] = ledger.read_receipt(path / "process.json")
        if terminal is None or terminal["status"] != "PASSED":
            if terminal is not None:
                record["failure_stage"] = terminal["stage"]
                record["timing"] = terminal.get("timing")
                record["elapsed"] = terminal.get("elapsed_before_failure")
                record["peak_rss_bytes"] = terminal.get("peak_rss_bytes")
            if (path / "trace.jsonl").exists() and terminal is not None:
                with (path / "trace.jsonl").open("rb") as trace:
                    record["completed_epochs"] = sum(
                        line.endswith(b"\n") for line in trace
                    )
            continue
        expected, contract = campaign.verified(path)
        pca.need(
            (
                contract["campaign_id"],
                contract["protocol_sha256"],
                contract["access"],
                contract["slot"],
                contract["source"],
            )
            == (
                identity["campaign_id"],
                campaign.PROTOCOL_SHA,
                identity["access"],
                start["slot"],
                start["source"],
            ),
            "artifact belongs to a different contract",
        )
        if data_binding is None:
            data_binding = contract["data"]
            ae.check_contract(data_binding)
            references = frozen_references(data_binding)
            environment = contract["environment"]
        pca.need(
            data_binding == contract["data"], "inconsistent successful input contracts"
        )
        pca.need(
            environment == contract["environment"],
            "inconsistent successful environments",
        )
        arrays = campaign.read_arrays(path / "model.npz", expected["model"])
        model.validate_artifact(arrays)
        pca.need(
            sum(a.size for key, a in arrays.items() if key.startswith("layers."))
            == 25968,
            "wrong trainable parameter count",
        )
        fit = ledger.read_receipt(path / "fit.json")
        reports = ledger.read_receipt(path / "reports.json")
        splits = {}
        for role in campaign.ROLES:
            stored = campaign.read_arrays(path / f"{role}.npz", expected[role])
            splits[role] = stored
            n = data_binding["roles"][role]["rows"]
            pca.need(
                {key: array.shape for key, array in stored.items()}
                == {"latent": (n, 16), "u": (n, 160), "yhat": (n, 160)},
                "terminal arrays differ from bound populations",
            )
        trace = campaign.read_trace(path / "trace.jsonl")
        pca.need(
            len(trace) == (model.EPOCHS if fit_started else 0),
            "trace does not match fit role",
        )
        comparison = ledger.read_receipt(path / "comparison.json")
        if mode != "primary":
            reference = completed[("primary", arm, seed)]
            original, original_contract = campaign.verified(reference)
            pca.need(
                original_contract["max_abs_reference_Y"]
                == contract["max_abs_reference_Y"],
                "reproduction reference range differs",
            )
            verified_differences = campaign.compare_attempt(
                reference,
                original,
                arrays,
                reports,
                splits,
                contract["max_abs_reference_Y"],
                trace,
                fit,
                mode,
            )
            pca.need(comparison == verified_differences, "reproduction receipt differs")
        record.update(
            {
                "manifest": terminal["manifest"],
                "representation": pca.file_binding(path / "model.npz"),
                "trace": pca.file_binding(path / "trace.jsonl"),
                "elapsed_before_result": terminal["elapsed_before_result"],
                "peak_rss_bytes": terminal["peak_rss_bytes"],
                "measured_cost": ledger.read_receipt(path / "cost.json"),
                "numerical_differences": comparison,
            }
        )
        if fit_started:
            record["epoch_samples"] = [
                {
                    "epoch": item["epoch"],
                    "losses": item["losses"],
                    "counters": item["counters"],
                }
                for item in trace
                if item["epoch"] in (1, 100, 200, 290, 300)
            ]
            record["initial_parameters_sha256"] = fit["initial_sha256"]
            record["selected_epoch"] = fit["selected_epoch"]
            record["training_numerical_counts"] = fit["training_counters"]
        if mode == "primary":
            primary[(seed, arm)] = reports
        else:
            samples[(mode, seed, arm)] = reports["validation"]["physical"]
    primary_metrics = {
        key: report["validation"]["physical"] for key, report in primary.items()
    }
    screen = metrics.development_screen(primary_metrics)
    reproduction_screens = campaign.compare_screens(primary_metrics, samples)
    passed = all(record["matches"] for record in reproduction_screens)
    outcome = {
        "protocol_sha256": campaign.PROTOCOL_SHA,
        "counted_fit_starts": fit_count,
        "allowance_used": replaced,
        "completed_roles": len(completed),
        "campaign_status": (
            "REPRODUCTION_SCREEN_MISMATCH"
            if not passed
            else "COMPLETE"
            if len(completed) == len(ledger.SLOTS)
            else "INCOMPLETE"
        ),
        "unresolved_attempt": failure[1]["number"] if failure else None,
        "scope": "finite within-parent composition snapshots, train and development validation only",
        "environment": {key: environment[key] for key in ENVIRONMENT_KEYS}
        if environment
        else None,
        "input_binding_sha256": hashlib.sha256(pca.json_bytes(data_binding)).hexdigest()
        if data_binding
        else None,
        "frozen_descriptive_references": references,
        "attempts": run_receipts,
        "primary": {
            f"{arm}{seed}": {
                role: {
                    "physical": metrics.sanitize_report(report[role]["physical"]),
                    "terminal_terms": report[role]["terminal_terms"],
                    "numerical": report[role]["numerical"],
                }
                for role in campaign.ROLES
            }
            for (seed, arm), report in primary.items()
        },
        "development_screen": metrics.sanitize_screen(screen),
        "reproduction_screen_checks": reproduction_screens,
    }
    sanitization_check(outcome)
    return outcome


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = build_summary(args.campaign)
    ledger.receipt(args.output, report)
    if report["campaign_status"] == "REPRODUCTION_SCREEN_MISMATCH":
        raise SystemExit(
            "Reproduction changed a development screen; see aggregate receipt."
        )


if __name__ == "__main__":
    main()
