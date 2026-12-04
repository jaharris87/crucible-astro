"""Append-only orchestration for the accepted 3B reconstruction experiment."""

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

import numpy as np
import scipy
import torch

from crucible import ae_reconstruction as ae
from crucible import benchmark
from crucible import pca_reconstruction as pca
from crucible.benchmark import NAME, VERSION, load_benchmark


def begin_attempt(root, mode, source):
    """Create one role-specific receipt, refusing reuse and missing primary success."""
    root = Path(root).resolve()
    checkout = Path(
        subprocess.check_output(
            ["git", "rev-parse", "--show-toplevel"], text=True
        ).strip()
    ).resolve()
    if root.is_relative_to(checkout):
        ignored = subprocess.run(
            ["git", "check-ignore", "--quiet", "--", str(root.relative_to(checkout))],
            check=False,
            cwd=checkout,
        )
        if ignored.returncode != 0:
            raise ValueError("private campaign inside checkout must be ignored")
    if mode not in ("primary", "reload", "reproduction"):
        raise ValueError("invalid campaign mode")
    if mode == "primary":
        root.mkdir(parents=True, exist_ok=False)
    else:
        result = root / "primary" / "result.json"
        if not result.is_file():
            raise ValueError("successful primary is required")
        record = json.loads(result.read_text())
        if (
            record.get("status") != "PASS"
            or record.get("protocol_sha256") != ae.PROTOCOL_SHA256
        ):
            raise ValueError("successful primary is required")
    output = root / mode
    output.mkdir(exist_ok=False)
    pca.write_json(
        output / "attempt.json",
        {
            "status": "STARTED",
            "mode": mode,
            "source": source,
            "protocol_sha256": ae.PROTOCOL_SHA256,
        },
    )
    return output


def evaluate_split(data, model, fitted, train_min, train_max, output, role):
    """Evaluate one split and save its arrays, complete reports, and timing samples."""
    y = data["Y"]
    start = time.perf_counter()
    x = ae.transform(y, fitted)
    x_tensor = torch.from_numpy(x)
    preprocessing = time.perf_counter() - start
    with torch.inference_mode():
        start = time.perf_counter()
        z = model.encode(x_tensor)
        encoded = time.perf_counter()
        decoded = model.decode(z)
        yhat = ae.inverse_transform(decoded.numpy(), fitted)
        ended = time.perf_counter()
        samples = []
        for _ in range(3):
            start_sample = time.perf_counter()
            repeated_z = model.encode(x_tensor)
            end_encode = time.perf_counter()
            ae.inverse_transform(model.decode(repeated_z).numpy(), fitted)
            samples.append(
                [end_encode - start_sample, time.perf_counter() - end_encode]
            )
    start_reporting = time.perf_counter()
    projection_timing = {}
    report, projected = ae.evaluate_reconstruction(
        data, yhat, train_min, train_max, timing=projection_timing
    )
    report["optimization_space_mse"] = float(np.mean((decoded.numpy() - x) ** 2))
    if not np.isfinite(report["optimization_space_mse"]):
        raise ValueError("nonfinite optimization-space metric")
    reporting = time.perf_counter() - start_reporting - projection_timing["projection"]
    start_save = time.perf_counter()
    error = yhat - y
    with (Path(output) / f"{role}.npz").open("xb") as stream:
        np.savez(
            stream,
            z=z.numpy(),
            Yhat=yhat,
            projected=projected,
            state_rms=np.sqrt(np.mean(error * error, axis=1)),
            state_max=np.max(abs(error), axis=1),
        )
    pca.write_json(Path(output) / f"{role}.json", report)
    persistence = time.perf_counter() - start_save
    costs = {
        "preprocessing": preprocessing,
        "encoding": encoded - start,
        "decoding_and_inverse": ended - encoded,
        "reporting": reporting,
        "projection": projection_timing["projection"],
        "persistence": persistence,
        "repeat_encode_decode": samples,
        "repeat_median": np.median(samples, axis=0).tolist(),
        "repeat_min": np.min(samples, axis=0).tolist(),
        "repeat_max": np.max(samples, axis=0).tolist(),
    }
    return report, costs


def verify_reference(directory, contract, source):
    """Check a primary success and every retained file before using it."""
    directory = Path(directory)
    result = json.loads((directory / "result.json").read_text())
    if (
        result.get("status") != "PASS"
        or result.get("source") != source
        or result.get("protocol_sha256") != ae.PROTOCOL_SHA256
    ):
        raise ValueError("reference status/source/protocol mismatch")
    manifest_path = directory / "manifest.json"
    if result.get("manifest") != pca.file_binding(manifest_path):
        raise ValueError("reference manifest mismatch")
    manifest = json.loads(manifest_path.read_text())
    required = {
        "contract.json",
        "attempt.json",
        "fit-started.json",
        "fit.json",
        "trace.jsonl",
        "representation.npz",
        "representation.json",
        "train.npz",
        "train.json",
        "validation.npz",
        "validation.json",
        "costs.json",
        "environment.json",
    }
    if not required.issubset(manifest):
        raise ValueError("reference manifest incomplete")
    for name, binding in manifest.items():
        if Path(name).name != name or pca.file_binding(directory / name) != binding:
            raise ValueError("reference artifact mismatch: " + name)
    if json.loads((directory / "contract.json").read_text()) != contract:
        raise ValueError("reference contract mismatch")


def compare_models(first, first_transform, second, second_transform, mode):
    """Check saved bytes on reload, or declared parameter tolerances on refit."""
    if mode not in ("reload", "reproduction"):
        raise ValueError("invalid model comparison mode")
    old = {"transform_" + k: v for k, v in first_transform.items()}
    new = {"transform_" + k: v for k, v in second_transform.items()}
    old.update({k: v.detach().numpy() for k, v in first.state_dict().items()})
    new.update({k: v.detach().numpy() for k, v in second.state_dict().items()})
    if old.keys() != new.keys():
        raise ValueError("parameter fields mismatch")
    errors = {}
    for key in old:
        a, b = old[key], new[key]
        if a.dtype != b.dtype or a.shape != b.shape:
            raise ValueError("parameter shape/dtype mismatch: " + key)
        errors[key] = float(np.max(abs(a - b)))
        equal = (
            pca.array_hash(a) == pca.array_hash(b)
            if mode == "reload"
            else np.allclose(a, b, rtol=1e-10, atol=1e-12)
        )
        if not equal:
            raise ValueError("parameter reproduction mismatch: " + key)
    return {"max_parameter_error": max(errors.values()), "parameter_errors": errors}


def execute_data(data, output, mode, source, contract, timing):
    """Execute an already-validated in-memory dataset (also usable by public tests)."""
    if mode not in ("primary", "reload", "reproduction"):
        raise ValueError("invalid campaign mode")
    output = Path(output)
    reference = output.parent / "primary"
    pca.write_json(output / "contract.json", contract)
    if mode != "primary":
        verify_reference(reference, contract, source)
        original_model, original_transform = ae.load_artifact(reference, contract)
        original_fit = json.loads((reference / "fit.json").read_text())
    fit_invocations = 0
    trace_differences = []
    fit_differences = []
    if mode == "reload":
        model, fitted, fit_record = original_model, original_transform, original_fit
    else:
        pca.write_json(output / "fit-started.json", {"mode": mode, "invocation": 1})
        fit_invocations = 1
        start = time.perf_counter()
        fitted = ae.fit_transform(data["train"]["Y"])
        train_x = ae.transform(data["train"]["Y"], fitted)
        validation_x = ae.transform(data["validation"]["Y"], fitted)
        timing["transform_fit_and_application"] = time.perf_counter() - start
        start = time.perf_counter()
        with (output / "trace.jsonl").open("x") as trace_file:

            def write_epoch(record):
                trace_file.write(
                    json.dumps(record, sort_keys=True, allow_nan=False) + "\n"
                )
                trace_file.flush()

            model, trace, fit_record = ae.fit_model(
                train_x, validation_x, epoch_callback=write_epoch, timing=timing
            )
        timing["fit_total"] = time.perf_counter() - start
        if mode == "reproduction":
            if (
                fit_record["best_epoch"] != original_fit["best_epoch"]
                or fit_record["epochs"] != original_fit["epochs"]
                or fit_record["reason"] != original_fit["reason"]
            ):
                raise ValueError("checkpoint or stopping reproduction mismatch")
            original_trace = [
                json.loads(line)
                for line in (reference / "trace.jsonl").read_text().splitlines()
            ]
            trace_differences = ae.compare_reports(
                original_trace, trace, boundary_signs=False
            )
            fit_differences = ae.compare_reports(
                original_fit, fit_record, boundary_signs=False
            )
    pca.write_json(output / "fit.json", fit_record)
    start = time.perf_counter()
    ae.save_artifact(output, model, fitted, contract)
    timing["representation_persistence"] = time.perf_counter() - start
    start = time.perf_counter()
    loaded_model, loaded_transform = ae.load_artifact(output, contract)
    compare_models(model, fitted, loaded_model, loaded_transform, "reload")
    timing["verified_representation_reload"] = time.perf_counter() - start
    model, fitted = loaded_model, loaded_transform
    if mode != "primary":
        model_comparison = compare_models(
            original_model, original_transform, model, fitted, mode
        )
    low = data["train"]["Y"].min(axis=0)
    high = data["train"]["Y"].max(axis=0)
    reports = {}
    for role in ("train", "validation"):
        reports[role], timing[role] = evaluate_split(
            data[role], model, fitted, low, high, output, role
        )
    if mode != "primary":
        comparison = {
            "model": model_comparison,
            "metric_differences": {},
            "trace_differences": trace_differences,
            "fit_differences": fit_differences,
        }
        for role in ("train", "validation"):
            with (
                np.load(reference / f"{role}.npz", allow_pickle=False) as a,
                np.load(output / f"{role}.npz", allow_pickle=False) as b,
            ):
                comparison[role] = ae.compare_reconstructions(
                    a["Yhat"], b["Yhat"], data[role]["Y"], mode
                )
            old_report = json.loads((reference / f"{role}.json").read_text())
            comparison["metric_differences"][role] = ae.compare_reports(
                old_report,
                reports[role],
                boundary_signs=comparison[role]["changed_negative_components"] > 0,
            )
        pca.write_json(output / "comparison.json", comparison)
    start_time = timing.pop("_started_clock", None)
    if start_time is not None:
        timing["elapsed_before_final_receipts"] = time.perf_counter() - start_time
    pca.write_json(output / "costs.json", timing)
    pca.write_json(
        output / "environment.json",
        {
            "python": sys.version,
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "torch": torch.__version__,
            "torch_build": torch.__config__.show(),
            "numpy_build": np.show_config(mode="dicts"),
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "logical_cpus": os.cpu_count(),
            "torch_intraop": torch.get_num_threads(),
            "torch_interop": torch.get_num_interop_threads(),
            "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
            "threads": {k: os.environ.get(k) for k in pca.THREAD_VARS},
            "lock": pca.file_binding("uv.lock"),
            "peak_rss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "peak_rss_units": "bytes" if sys.platform == "darwin" else "KiB",
        },
    )
    manifest = {
        p.name: pca.file_binding(p) for p in sorted(output.iterdir()) if p.is_file()
    }
    pca.write_json(output / "manifest.json", manifest)
    result = {
        "status": "PASS",
        "mode": mode,
        "source": source,
        "protocol_sha256": ae.PROTOCOL_SHA256,
        "fit_invocations": fit_invocations,
        "manifest": pca.file_binding(output / "manifest.json"),
    }
    pca.write_json(output / "result.json", result)
    return result


def run(args):
    """Start a guarded campaign role and preserve errors before any fit."""
    output = begin_attempt(args.campaign, args.mode, args.source)
    started = time.perf_counter()
    fit_invocations = 0
    timing = {"_started_clock": started}
    try:
        if not all(os.environ.get(k) == "1" for k in pca.THREAD_VARS):
            raise ValueError("all BLAS thread settings must be one")
        if pca.file_binding(args.protocol)["sha256"] != ae.PROTOCOL_SHA256:
            raise ValueError("protocol digest mismatch")
        source = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip()
        if source != args.source:
            raise ValueError("source commit mismatch")
        if subprocess.check_output(
            ["git", "status", "--porcelain", "--untracked-files=no"], text=True
        ).strip():
            raise ValueError("tracked source is not clean")
        for installed, source_path in (
            (ae.__file__, "src/crucible/ae_reconstruction.py"),
            (__file__, "src/crucible/ae_campaign.py"),
            (pca.__file__, "src/crucible/pca_reconstruction.py"),
            (benchmark.__file__, "src/crucible/benchmark.py"),
        ):
            if pca.file_binding(installed) != pca.file_binding(source_path):
                raise ValueError("installed module differs from pinned source")
        if (
            sys.version_info[:2] != (3, 12)
            or np.__version__ != "2.5.5"
            or scipy.__version__ != "1.18.1"
            or torch.__version__.split("+")[0] != "2.9.1"
        ):
            raise ValueError("software versions do not match the locked protocol")
        torch.set_num_threads(1)
        if torch.get_num_interop_threads() != 1:
            torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        data = {}
        for role in ("train", "validation"):
            load_start = time.perf_counter()
            data[role] = load_benchmark(
                NAME, VERSION, use="state_training", split=role, config=args.access
            )
            timing["load_" + role] = time.perf_counter() - load_start
        contract = pca.data_contract(data)
        ae.check_contract(contract)
        return execute_data(data, output, args.mode, args.source, contract, timing)
    except Exception as error:
        fit_invocations = int((output / "fit-started.json").exists())
        timing.pop("_started_clock", None)
        pca.write_json(
            output / "failure.json",
            {
                "status": "FAILED",
                "exception": type(error).__name__,
                "message": str(error),
                "traceback": traceback.format_exc(),
                "elapsed": time.perf_counter() - started,
                "timing": timing,
                "fit_invocations": fit_invocations,
                "peak_rss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            },
        )
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("primary", "reload", "reproduction"))
    parser.add_argument("--campaign", required=True, type=Path)
    parser.add_argument("--source", required=True)
    parser.add_argument("--protocol", required=True, type=Path)
    parser.add_argument("--access", required=True, type=Path)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
