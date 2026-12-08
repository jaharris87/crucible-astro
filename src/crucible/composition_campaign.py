"""Execute and verify one authorized local D-046 reconstruction campaign."""

import argparse
import hashlib
import json
import os
import platform
import re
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
from crucible import composition_ledger as ledger
from crucible import composition_metrics as metrics
from crucible import composition_model as model
from crucible import pca_reconstruction as pca

PROTOCOL = Path("experiments/composition_reconstruction/PROTOCOL.md")
PROTOCOL_SHA = "7a73d07f0dc156d813a99a2e8df49c56df04668eada3c4e5655d2122924cd834"
ROLES = ("train", "validation")
FILES = {
    "contract.json",
    "model.npz",
    "train.npz",
    "validation.npz",
    "reports.json",
    "cost.json",
    "fit.json",
    "trace.jsonl",
    "comparison.json",
}
MODULES = (ae, benchmark, ledger, metrics, model, pca, sys.modules[__name__])


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def preflight(source):
    pca.need(re.fullmatch(r"[a-f0-9]{40}", source), "expected full source SHA")
    pca.need(git("rev-parse", "HEAD") == source, "source commit mismatch")
    pca.need(
        not git("status", "--porcelain", "--untracked-files=no"), "dirty tracked source"
    )
    pca.need(pca.file_binding(PROTOCOL)["sha256"] == PROTOCOL_SHA, "wrong protocol")
    for module in MODULES:
        installed = Path(module.__file__)
        tracked = Path("src/crucible") / installed.name
        pca.need(
            pca.file_binding(installed) == pca.file_binding(tracked),
            "installed module differs from tracked source",
        )
    source_files = {
        path.name: pca.file_binding(path)
        for path in [Path("uv.lock"), Path("pyproject.toml")]
        + [Path("src/crucible") / Path(module.__file__).name for module in MODULES]
    }
    versions = (
        platform.python_version(),
        np.__version__,
        scipy.__version__,
        torch.__version__.split("+")[0],
    )
    pca.need(
        versions == ("3.12.9", "2.5.5", "1.18.1", "2.9.1"), "wrong numerical versions"
    )
    pca.need(
        all(os.environ.get(var) == "1" for var in pca.THREAD_VARS),
        "set all thread variables before imports",
    )
    model.configure_runtime()
    return source_files


def environment():
    try:
        cpu = (
            subprocess.check_output(
                ["sysctl", "-n", "machdep.cpu.brand_string"],
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()
            if sys.platform == "darwin"
            else platform.processor()
        )
    except (OSError, subprocess.CalledProcessError):
        cpu = platform.processor()
    return {
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "cpu": cpu or "unavailable",
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "torch": torch.__version__,
        "threads": {var: os.environ.get(var) for var in pca.THREAD_VARS},
        "torch_threads": [torch.get_num_threads(), torch.get_num_interop_threads()],
        "deterministic": torch.are_deterministic_algorithms_enabled(),
        "torch_backend": torch.__config__.show(),
        "numpy_backend": np.show_config(mode="dicts"),
        "host_sha256": hashlib.sha256(platform.node().encode()).hexdigest(),
    }


def rss_bytes():
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return value if sys.platform == "darwin" else 1024 * value


def read_arrays(path, expected):
    pca.need(path.is_file() and not path.is_symlink(), "unsafe numeric artifact")
    with np.load(path, allow_pickle=False) as saved:
        pca.need(
            len(saved.files) == len(expected) and set(saved.files) == set(expected),
            "wrong array names",
        )
        arrays = {name: saved[name] for name in expected}
    for name, array in arrays.items():
        pca.need(
            array.dtype == np.float64
            and np.isfinite(array).all()
            and pca.array_hash(array) == expected[name],
            f"array binding mismatch: {name}",
        )
    return arrays


def store_arrays(path, arrays):
    expected = {name: pca.array_hash(array) for name, array in arrays.items()}
    with path.open("xb") as stream:
        np.savez(stream, **arrays)
        stream.flush()
        os.fsync(stream.fileno())
    read_arrays(path, expected)
    return expected


def verified(path):
    end = ledger.read_receipt(path / "result.json")
    pca.need(end["status"] == "PASSED", "reference attempt unsuccessful")
    pca.need(
        end["attempt"] == ledger.read_receipt(path / "attempt.json"),
        "reference attempt mismatch",
    )
    manifest = ledger.read_receipt(path / "manifest.json")
    pca.need(
        end["manifest"] == pca.file_binding(path / "manifest.json"), "manifest changed"
    )
    pca.need(set(manifest["files"]) == FILES, "wrong manifest file set")
    for name, binding in manifest["files"].items():
        file = path / name
        pca.need(
            file.is_file()
            and not file.is_symlink()
            and pca.file_binding(file) == binding,
            f"artifact mismatch: {name}",
        )
    return manifest["arrays"], ledger.read_receipt(path / "contract.json")


def load_data(access):
    values = {}
    elapsed = {}
    for role in ROLES:
        start = time.perf_counter()
        values[role] = benchmark.load_benchmark(
            "ccsn-primary-native-rhs-pointwise",
            "0.1.0",
            use="state_training",
            split=role,
            config=access,
        )
        elapsed[role] = time.perf_counter() - start
    contract = pca.data_contract(values)
    ae.check_contract(contract)
    for role in ROLES:
        data = values[role]
        model.validate_inputs(data["Y"], data["species_Z_A"])
    return values, contract, elapsed


def compare_report(reference, candidate, *, path=(), tight_trace=True):
    """Check every field with exact identities and a tighter trace envelope."""
    pca.need(
        type(reference) is type(candidate), "report type differs at " + "/".join(path)
    )
    if isinstance(reference, dict):
        pca.need(
            reference.keys() == candidate.keys(),
            "report keys differ at " + "/".join(path),
        )
        return max(
            (
                compare_report(
                    value, candidate[key], path=(*path, key), tight_trace=tight_trace
                )
                for key, value in reference.items()
            ),
            default=0.0,
        )
    if isinstance(reference, list):
        pca.need(
            len(reference) == len(candidate),
            "report length differs at " + "/".join(path),
        )
        return max(
            (
                compare_report(
                    first, second, path=(*path, str(index)), tight_trace=tight_trace
                )
                for index, (first, second) in enumerate(
                    zip(reference, candidate, strict=True)
                )
            ),
            default=0.0,
        )
    if isinstance(reference, float):
        tiny = tight_trace and any(
            key in path for key in ("trace_bins", "trace_species", "decoded_cross_tab")
        )
        atol = (
            1e-24
            if tiny and any(key in path for key in ("rms", "p99", "max", "maximum"))
            else 1e-12
        )
        difference = abs(candidate - reference)
        pca.need(
            difference <= atol + 1e-8 * abs(reference),
            "report tolerance failed at " + "/".join(path),
        )
        return difference
    pca.need(reference == candidate, "report population differs at " + "/".join(path))
    return 0.0


def close_arrays(reference, candidate):
    pca.need(reference.keys() == candidate.keys(), "reproduction array names differ")
    return {
        name: close_array(array, candidate[name], 1e-10, 1e-12)
        for name, array in reference.items()
    }


def close_array(first, second, rtol, atol):
    pca.need(first.shape == second.shape, "reproduction shape mismatch")
    difference = abs(second - first)
    pca.need(
        np.all(difference <= atol + rtol * abs(first)),
        "reproduction array tolerance exceeded",
    )
    return float(difference.max())


def category_masks(y):
    return (
        y == 0,
        (y > 0) & (y < np.finfo(np.float64).tiny),
        (y > 0) & (y < model.FLOOR),
    )


def read_trace(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def screen_signature(screen):
    """Keep dispositions and guard decisions while excluding observed values."""
    if isinstance(screen, dict):
        return {
            key: screen_signature(value)
            for key, value in screen.items()
            if isinstance(value, (bool, dict, list))
            or key in ("classification", "status")
        }
    if isinstance(screen, list):
        return [
            screen_signature(item)
            for item in screen
            if isinstance(item, (dict, list, bool))
        ]
    return screen


def compare_screens(primary, samples):
    signature = screen_signature(metrics.development_screen(primary))
    return [
        {
            "role": mode,
            "seed": seed,
            "arm": arm,
            "matches": screen_signature(
                metrics.development_screen({**primary, (seed, arm): report})
            )
            == signature,
        }
        for (mode, seed, arm), report in samples.items()
    ]


def compare_attempt(
    reference, expected, arrays, reports, splits, max_reference, trace, fit, mode
):
    original = read_arrays(reference / "model.npz", expected["model"])
    max_parameters = close_arrays(original, arrays) if mode == "refit" else {}
    if mode == "reload":
        pca.need(
            expected["model"] == {key: pca.array_hash(a) for key, a in arrays.items()},
            "reload parameters changed",
        )
    reference_reports = ledger.read_receipt(reference / "reports.json")
    baseline_fit = ledger.read_receipt(reference / "fit.json")
    pca.need(
        fit["selected_epoch"] == baseline_fit["selected_epoch"] == model.EPOCHS,
        "wrong terminal epoch",
    )
    differences = {
        "parameters": max_parameters,
        "max_report_difference": compare_report(reference_reports, reports),
    }
    if mode == "refit":
        pca.need(
            fit["initial_sha256"] == baseline_fit["initial_sha256"],
            "refit initialization differs",
        )
        differences["max_epoch_trace_difference"] = compare_report(
            read_trace(reference / "trace.jsonl"), trace, tight_trace=False
        )
    for role, current in splits.items():
        initial = read_arrays(reference / f"{role}.npz", expected[role])
        limit = (1e-12 if mode == "reload" else 1e-10) * max(1.0, max_reference[role])
        differences[role] = {
            "max_Y_difference": close_array(initial["yhat"], current["yhat"], 0, limit),
            "max_latent_difference": close_array(
                initial["latent"], current["latent"], 1e-10, 1e-12
            ),
            "max_u_difference": close_array(initial["u"], current["u"], 1e-10, 1e-12),
        }
        pca.need(
            all(
                np.array_equal(first, second)
                for first, second in zip(
                    category_masks(initial["yhat"]),
                    category_masks(current["yhat"]),
                    strict=True,
                )
            ),
            "reproduction underflow or subfloor mask differs",
        )
    return differences


def check_pairing(completed, candidate_path, start, fit, arrays, contract, trace):
    mode, arm, seed = start["slot"]
    if mode != "primary":
        return
    identity = [item["order_sha256"] for item in trace]
    shared = (
        "log_mean",
        "log_std",
        "log_scale",
        "floor_mean",
        "floor_std",
        "floor_scale",
        "intercept",
        "normalizers",
        "train_min",
        "train_max",
    )
    for (prior_mode, prior_arm, prior_seed), prior in completed.items():
        if prior_mode != "primary":
            continue
        expected, prior_contract = verified(prior)
        pca.need(contract["data"] == prior_contract["data"], "paired inputs differ")
        pca.need(
            contract["environment"] == prior_contract["environment"],
            "paired environments differ",
        )
        reference_fit = ledger.read_receipt(prior / "fit.json")
        if prior_seed == seed:
            pca.need(
                fit["initial_sha256"] == reference_fit["initial_sha256"],
                "paired initialization differs",
            )
            pca.need(
                identity
                == [item["order_sha256"] for item in read_trace(prior / "trace.jsonl")],
                "paired order differs",
            )
        else:
            pca.need(
                fit["initial_sha256"] != reference_fit["initial_sha256"],
                "initialization seed reused",
            )
            pca.need(
                identity
                != [item["order_sha256"] for item in read_trace(prior / "trace.jsonl")],
                "shuffle seed reused",
            )
        names = shared
        pca.need(
            all(
                expected["model"][name] == pca.array_hash(arrays[name])
                for name in names
            ),
            f"shared fitted statistics differ at {candidate_path.name}",
        )


def record_epochs(path, on_fit):
    """Retain each completed epoch even if a later epoch aborts."""
    trace = []
    with path.open("x", encoding="utf-8") as stream:

        def record(entry):
            stream.write(json.dumps(entry, allow_nan=False, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
            trace.append(entry)

        arrays, fit = on_fit(record)
    return arrays, fit, trace


def execute(path, start, completed, args):
    clock = time.perf_counter()
    stage = "preflight"
    costs = {}
    try:
        mode, arm, seed = start["slot"]
        source_files = preflight(start["source"])
        identity = ledger.read_receipt(path.parent / "campaign.json")
        pca.need(
            identity["access"] == pca.file_binding(args.access),
            "changed access configuration",
        )
        host_environment = environment()
        reference = completed.get(("primary", arm, seed))
        shared_statistics = None
        previous = None
        if mode == "primary":
            first = completed.get(("primary", "A", 1))
            if first is not None:
                published, previous = verified(first)
                for name in (
                    "composition_model.py",
                    "composition_metrics.py",
                    "benchmark.py",
                    "pca_reconstruction.py",
                    "uv.lock",
                ):
                    pca.need(
                        source_files[name] == previous["source_files"][name],
                        "comparison source changed",
                    )
                pca.need(
                    host_environment == previous["environment"],
                    "comparison environment changed",
                )
                shared_statistics = read_arrays(first / "model.npz", published["model"])
                model.validate_artifact(shared_statistics)
        else:
            pca.need(reference is not None, "missing primary reference")
            expected, original_contract = verified(reference)
            pca.need(
                host_environment == original_contract["environment"],
                "reproduction environment changed",
            )
            if mode == "refit":
                pca.need(
                    start["source"] == original_contract["source"],
                    "refit must use executed source",
                )
                pca.need(
                    str(Path.cwd().resolve()) != original_contract["checkout"]
                    and str(Path(sys.prefix).resolve())
                    != original_contract["environment_root"],
                    "refit requires a separate checkout and installation",
                )
            else:
                pca.need(
                    source_files["composition_model.py"]
                    == original_contract["source_files"]["composition_model.py"],
                    "reload numerical source changed",
                )

        stage = "checked load"
        data, binding, costs["checked_load"] = load_data(args.access)
        if previous is not None:
            pca.need(binding == previous["data"], "comparison input contract differs")
        if mode != "primary":
            pca.need(
                binding == original_contract["data"],
                "reproduction input contract differs",
            )
        stage = "artifact reload preparation" if mode == "reload" else "fit preparation"
        if mode != "reload":
            ledger.receipt(path / "fit-started.json", start)
        contract = {
            "campaign_id": identity["campaign_id"],
            "data": binding,
            "source": start["source"],
            "source_files": source_files,
            "protocol_sha256": PROTOCOL_SHA,
            "access": identity["access"],
            "slot": start["slot"],
            "checkout": str(Path.cwd().resolve()),
            "environment_root": str(Path(sys.prefix).resolve()),
            "environment": host_environment,
            "max_abs_reference_Y": {
                role: float(abs(data[role]["Y"]).max()) for role in ROLES
            },
        }
        ledger.receipt(path / "contract.json", contract)
        y, za = data["train"]["Y"], data["train"]["species_Z_A"]
        stage = "artifact reload" if mode == "reload" else "fitting"
        if mode == "reload":
            load_start = time.perf_counter()
            arrays = read_arrays(reference / "model.npz", expected["model"])
            model.validate_artifact(arrays)
            fit = ledger.read_receipt(reference / "fit.json")
            trace = []
            (path / "trace.jsonl").touch(exist_ok=False)
            costs["artifact_reload"] = time.perf_counter() - load_start
        else:
            arrays, fit, trace = record_epochs(
                path / "trace.jsonl",
                lambda record: model.fit(
                    y,
                    za,
                    arm,
                    seed,
                    record_epoch=record,
                    shared_statistics=shared_statistics,
                ),
            )
            costs["fit"] = fit["timing"]
            stage = "pairing"
            pca.need(
                fit["epochs"] == fit["selected_epoch"] == model.EPOCHS
                and [entry["epoch"] for entry in trace]
                == list(range(1, model.EPOCHS + 1)),
                "incomplete or invalid epoch trace",
            )
            check_pairing(completed, path, start, fit, arrays, contract, trace)
        model.validate_artifact(arrays)
        stage = "terminal evaluation"
        reports, splits = {}, {}
        costs["evaluation"] = {}
        for role in ROLES:
            state = data[role]
            start_eval = time.perf_counter()
            evaluated = model.evaluate(state["Y"], state["species_Z_A"], arm, arrays)
            splits[role] = {key: evaluated[key] for key in ("latent", "u", "yhat")}
            reporting_start = time.perf_counter()
            physical = metrics.physical_report(
                state,
                evaluated["yhat"],
                arrays["train_min"],
                arrays["train_max"],
                arm=arm,
                floor=model.FLOOR,
                floor_mean=arrays["floor_mean"],
                floor_scale=arrays["floor_scale"],
            )
            reports[role] = {
                "physical": physical,
                "terminal_terms": evaluated["terminal_terms"],
                "numerical": evaluated["counters"],
            }
            costs["evaluation"][role] = {
                **evaluated["timing"],
                "reporting": time.perf_counter() - reporting_start,
                "elapsed": time.perf_counter() - start_eval,
            }
            if physical["numerical_status"] != "PASS":
                ledger.receipt(path / "reports.json", reports)
                raise ValueError(f"{role} terminal physical diagnostics failed")
        ledger.receipt(path / "reports.json", reports)
        stage = "reproduction"
        compare_start = time.perf_counter()
        comparison = (
            compare_attempt(
                reference,
                expected,
                arrays,
                reports,
                splits,
                contract["max_abs_reference_Y"],
                trace,
                fit,
                mode,
            )
            if mode != "primary"
            else {}
        )
        costs["comparison"] = time.perf_counter() - compare_start
        stage = "persistence"
        persist = time.perf_counter()
        model.validate_artifact(arrays)
        stored = {"model": store_arrays(path / "model.npz", arrays)}
        for role, values in splits.items():
            stored[role] = store_arrays(path / f"{role}.npz", values)
        ledger.receipt(path / "fit.json", fit)
        ledger.receipt(path / "comparison.json", comparison)
        costs["persistence_before_cost_and_manifest"] = time.perf_counter() - persist
        costs["elapsed_before_cost_and_manifest"] = time.perf_counter() - clock
        costs["peak_rss_bytes"] = rss_bytes()
        ledger.receipt(path / "cost.json", costs)
        ledger.receipt(
            path / "manifest.json",
            {
                "files": {
                    name: pca.file_binding(path / name) for name in sorted(FILES)
                },
                "arrays": stored,
            },
        )
        ledger.receipt(
            path / "result.json",
            {
                "status": "PASSED",
                "attempt": start,
                "elapsed_before_result": time.perf_counter() - clock,
                "peak_rss_bytes": rss_bytes(),
                "manifest": pca.file_binding(path / "manifest.json"),
            },
        )
    except BaseException as error:
        ledger.receipt(
            path / "failure.json",
            {
                "status": "FAILED",
                "attempt": start,
                "stage": stage,
                "exception": type(error).__name__,
                "message": str(error),
                "traceback": traceback.format_exc(),
                "numerical_evidence": getattr(error, "evidence", None),
                "timing": costs,
                "elapsed_before_failure": time.perf_counter() - clock,
                "peak_rss_bytes": rss_bytes(),
            },
        )
        raise


def supervisor(args):
    root = ledger.campaign_path(args.campaign)
    if args.action == "init":
        root.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        root.mkdir(mode=0o700)
        ledger.receipt(
            root / "campaign.json",
            {
                "campaign_id": os.urandom(16).hex(),
                "protocol_sha256": PROTOCOL_SHA,
                "source": args.source,
                "access": pca.file_binding(args.access),
            },
        )
        return
    with ledger.locked(root) as lock_fd:
        identity = ledger.read_receipt(root / "campaign.json")
        pca.need(
            identity["protocol_sha256"] == PROTOCOL_SHA, "campaign protocol changed"
        )
        records = ledger.attempts(root)
        completed, _, _, _ = ledger.reconcile(records)
        if len(completed) == len(ledger.SLOTS):
            return
        next_mode, _, _ = ledger.SLOTS[len(completed)]
        if args.action == "refit":
            pca.need(
                next_mode == "refit", "primary/reload roles must finish before refit"
            )
            primary, reload = {}, {}
            for (mode, arm, seed), path in completed.items():
                verified(path)
                report = ledger.read_receipt(path / "reports.json")["validation"][
                    "physical"
                ]
                if mode == "primary":
                    primary[(seed, arm)] = report
                else:
                    reload[(mode, seed, arm)] = report
            pca.need(
                all(row["matches"] for row in compare_screens(primary, reload)),
                "reload changes a development screen; stop before refit",
            )
        else:
            pca.need(next_mode != "refit", "clean checkout must explicitly run refit")
        repair = ledger.read_receipt(args.replacement) if args.replacement else None
        effective = next(
            (
                record[1]["source"]
                for record in reversed(records)
                if record[1]["replacement"]
            ),
            identity["source"],
        )
        if repair is None:
            expected_source = (
                ledger.read_receipt(completed[("primary", "D", 1)] / "attempt.json")[
                    "source"
                ]
                if next_mode == "refit"
                else effective
            )
            pca.need(
                args.source == expected_source,
                "source outside accepted campaign continuation",
            )
        path, start, _ = ledger.reserve(root, args.source, repair)
        command = [
            sys.executable,
            "-B",
            "-m",
            "crucible.composition_campaign",
            "worker",
            "--campaign",
            str(root),
            "--access",
            str(args.access.resolve()),
            "--source",
            args.source,
            "--attempt",
            path.name,
            "--lock-fd",
            str(lock_fd),
        ]
        before = time.perf_counter()
        status = subprocess.run(command, check=False, pass_fds=(lock_fd,)).returncode
        ledger.receipt(
            path / "process.json",
            {"wall_seconds": time.perf_counter() - before, "exit_status": status},
        )
        if not (path / "result.json").exists() and not (path / "failure.json").exists():
            ledger.receipt(
                path / "failure.json",
                {
                    "status": "FAILED",
                    "attempt": start,
                    "stage": "worker exit",
                    "message": f"Worker exited with status {status} without a terminal receipt.",
                    "elapsed_before_failure": time.perf_counter() - before,
                    "peak_rss_bytes": None,
                },
            )
        if status != 0 or (path / "failure.json").exists():
            raise SystemExit(status or 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("init", "next", "refit", "worker"))
    parser.add_argument("--campaign", required=True, type=Path)
    parser.add_argument("--source", required=True)
    parser.add_argument("--access", required=True, type=Path)
    parser.add_argument("--replacement", type=Path)
    parser.add_argument("--attempt")
    parser.add_argument("--lock-fd", type=int)
    args = parser.parse_args()
    if args.action == "worker":
        root = ledger.campaign_path(args.campaign)
        lock_file = (root / ".lock").stat()
        descriptor = os.fstat(args.lock_fd)
        pca.need(
            (lock_file.st_ino, lock_file.st_dev)
            == (descriptor.st_ino, descriptor.st_dev),
            "worker must inherit the campaign lock",
        )
        records = ledger.attempts(root)
        path, start, _, terminal = records[-1]
        pca.need(
            path.name == args.attempt
            and start["source"] == args.source
            and terminal is None,
            "worker must run the pending attempt only",
        )
        completed, _, _, _ = ledger.reconcile(records[:-1])
        ledger.receipt(path / "worker-started.json", {"number": start["number"]})
        try:
            execute(path, start, completed, args)
        except BaseException:
            raise SystemExit(
                f"Campaign attempt {start['number']} failed. See its local receipt."
            ) from None
    else:
        supervisor(args)


if __name__ == "__main__":
    main()
