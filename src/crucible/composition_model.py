"""Fixed binary64 composition maps for the bounded D-046 experiment.

This module has no loader, selection loop, kinetics path, or artifact I/O. Its
caller owns role authorization and bindings, durable attempts, and persistence.
"""

import hashlib
import math
import os
import time
from contextlib import contextmanager

# Entry points must set these before importing any numerical dependency too.
THREAD_VARIABLES = (
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "BLIS_NUM_THREADS",
)
for _name in THREAD_VARIABLES:
    os.environ[_name] = "1"

import numpy as np  # noqa: E402
import torch  # noqa: E402

EPSILON = 1e-10
FLOOR = 1e-30
EPOCHS = 300
SEEDS = ((20261203, 20261204), (20261205, 20261206))
BATCH_SIZE = 256
SIZES = (160, 64, 32, 16, 32, 64, 160)
TERMS = ("Llog", "LX", "LB", "LQ")
ACTIVE = {"A": TERMS[:1], "B": TERMS[:1], "C": TERMS[:2], "D": TERMS}


def configure_runtime():
    """Configure the required deterministic CPU runtime before numerical work."""
    for name in THREAD_VARIABLES:
        os.environ[name] = "1"
    torch.set_num_threads(1)
    if torch.get_num_interop_threads() != 1:
        torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    return {
        "device": "cpu",
        "dtype": "float64",
        "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
        "intra_op_threads": torch.get_num_threads(),
        "inter_op_threads": torch.get_num_interop_threads(),
        "thread_environment": {name: os.environ[name] for name in THREAD_VARIABLES},
    }


def _arm_seed(arm, seed_index=None):
    if not isinstance(arm, str) or arm not in ACTIVE:
        raise ValueError("invalid composition arm")
    if seed_index is not None and (
        type(seed_index) is not int or seed_index not in (1, 2)
    ):
        raise ValueError("invalid seed index")


def _finite(value, stage):
    if not np.isfinite(value).all():
        raise ValueError("nonfinite " + stage)
    return value


def _tensor(value, width, stage):
    if (
        not isinstance(value, torch.Tensor)
        or value.dtype != torch.float64
        or value.device.type != "cpu"
        or value.ndim != 2
        or value.shape[0] == 0
        or value.shape[1] != width
        or not torch.isfinite(value).all().item()
    ):
        raise ValueError("invalid or nonfinite " + stage)
    return value


def validate_inputs(y, za):
    """Reject invalid reference compositions and ordered nuclear inventory data.

    This checks the numerical contract, not dataset identities or permissions.
    It does not fit statistics and is also used on evaluation snapshots.
    """
    if (
        not isinstance(y, np.ndarray)
        or y.dtype != np.float64
        or y.ndim != 2
        or y.shape[0] == 0
        or y.shape[1] != 160
        or not np.isfinite(y).all()
        or (y < 0).any()
    ):
        raise ValueError("invalid binary64 reference Y")
    za = np.asarray(za)
    if (
        za.shape != (160, 2)
        or za.dtype.kind not in "iuf"
        or (za.dtype.kind == "f" and za.dtype != np.float64)
        or not np.isfinite(za).all()
        or not np.equal(za, np.floor(za)).all()
        or (za[:, 1] <= 0).any()
        or (za[:, 0] < 0).any()
        or (za[:, 0] > za[:, 1]).any()
    ):
        raise ValueError("invalid species Z/A")
    za64 = za.astype(np.float64)
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        b, q = y @ za64[:, 1], y @ za64[:, 0]
        ye = q / b
    _finite(b, "reference B")
    _finite(q, "reference Q")
    if (b <= 0).any() or not np.isfinite(ye).all() or ((ye < 0) | (ye > 1)).any():
        raise ValueError("invalid reference inventory")


def fit_statistics(y, za):
    """Fit all common transforms, envelopes, intercepts and physical scales."""
    validate_inputs(y, za)
    za = np.asarray(za, dtype=np.float64)
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        log = _finite(np.log1p(y / EPSILON), "log input transform")
        floor = _finite(np.log(np.maximum(y, FLOOR)), "floor input transform")
        arrays = {}
        for name, transformed in (("log", log), ("floor", floor)):
            arrays[name + "_mean"] = _finite(transformed.mean(axis=0), name + " mean")
            arrays[name + "_std"] = _finite(
                transformed.std(axis=0, ddof=0), name + " std"
            )
            arrays[name + "_scale"] = np.maximum(arrays[name + "_std"], 1.0)
        arrays["train_mean"] = _finite(y.mean(axis=0), "training mean")
        arrays["intercept"] = _finite(
            np.log(arrays["train_mean"] + EPSILON), "decoder intercept"
        )
        arrays["normalizers"] = _finite(
            np.array(
                [
                    np.sqrt(np.mean((y * za[:, 1]) ** 2)),
                    np.sqrt(np.mean((y @ za[:, 1]) ** 2)),
                    np.sqrt(np.mean((y @ za[:, 0]) ** 2)),
                ],
                dtype=np.float64,
            ),
            "physical normalizers",
        )
    if (arrays["normalizers"] <= 0).any():
        raise ValueError("nonpositive physical normalizer")
    arrays["train_min"] = y.min(axis=0)
    arrays["train_max"] = y.max(axis=0)
    return arrays


def _shapes():
    shapes = {
        name: (160,)
        for name in (
            "log_mean",
            "log_std",
            "log_scale",
            "floor_mean",
            "floor_std",
            "floor_scale",
            "intercept",
            "train_mean",
            "train_min",
            "train_max",
        )
    }
    shapes["normalizers"] = (3,)
    for i, (a, b) in enumerate(zip(SIZES[:-1], SIZES[1:], strict=True)):
        shapes[f"layers.{i}.weight"] = (b, a)
        shapes[f"layers.{i}.bias"] = (b,)
    return shapes


def validate_artifact(arrays):
    """Validate every numeric field before any model construction or evaluation."""
    shapes = _shapes()
    if not isinstance(arrays, dict) or arrays.keys() != shapes.keys():
        raise ValueError("artifact fields mismatch")
    for name, shape in shapes.items():
        value = arrays[name]
        if (
            not isinstance(value, np.ndarray)
            or value.dtype != np.float64
            or value.shape != shape
            or not np.isfinite(value).all()
        ):
            raise ValueError("invalid artifact array " + name)
    for name in ("log", "floor"):
        if (arrays[name + "_std"] < 0).any() or not np.array_equal(
            arrays[name + "_scale"], np.maximum(arrays[name + "_std"], 1.0)
        ):
            raise ValueError("invalid artifact transform scale")
    if (
        (arrays["train_min"] < 0).any()
        or (arrays["train_max"] < arrays["train_min"]).any()
        or (arrays["train_mean"] < 0).any()
        or (
            (arrays["train_mean"] < arrays["train_min"])
            & ~np.isclose(arrays["train_mean"], arrays["train_min"], rtol=1e-12, atol=0)
        ).any()
        or (
            (arrays["train_mean"] > arrays["train_max"])
            & ~np.isclose(arrays["train_mean"], arrays["train_max"], rtol=1e-12, atol=0)
        ).any()
        or (arrays["normalizers"] <= 0).any()
        or (arrays["log_mean"] < 0).any()
        or (arrays["floor_mean"] < np.log(FLOOR) - 1e-10).any()
        or not np.array_equal(
            arrays["intercept"], np.log(arrays["train_mean"] + EPSILON)
        )
    ):
        raise ValueError("invalid artifact statistic domain")
    for name in ("log", "floor"):
        with np.errstate(over="ignore", invalid="ignore"):
            if name == "log":
                low = np.log1p(arrays["train_min"] / EPSILON)
                high = np.log1p(arrays["train_max"] / EPSILON)
            else:
                low = np.log(np.maximum(arrays["train_min"], FLOOR))
                high = np.log(np.maximum(arrays["train_max"], FLOOR))
        # Permit only reduction rounding at constant/near-constant columns.
        rounding = 1e-12 * np.maximum(1, np.maximum(abs(low), abs(high)))
        if (
            not np.isfinite(low).all()
            or not np.isfinite(high).all()
            or (arrays[name + "_mean"] < low - rounding).any()
            or (arrays[name + "_mean"] > high + rounding).any()
            or (arrays[name + "_std"] > (high - low) / 2 + rounding).any()
        ):
            raise ValueError("invalid artifact transform domain")


class CompositionAutoencoder(torch.nn.Module):
    """The paired 3B affine/tanh topology with a positive decoder coordinate."""

    def __init__(self, seed_index):
        super().__init__()
        _arm_seed("A", seed_index)
        torch.manual_seed(SEEDS[seed_index - 1][0])
        self.layers = torch.nn.ModuleList(
            torch.nn.Linear(a, b, dtype=torch.float64, device="cpu")
            for a, b in zip(SIZES[:-1], SIZES[1:], strict=True)
        )

    def encode(self, x):
        x = _tensor(x, 160, "encoder input")
        for i in range(3):
            x = _tensor(self.layers[i](x), SIZES[i + 1], f"encoder affine {i}")
            if i < 2:
                x = torch.tanh(x)
        return x

    def decode(self, latent):
        x = _tensor(latent, 16, "latent")
        for i in range(3, 6):
            x = _tensor(self.layers[i](x), SIZES[i + 1], f"decoder affine {i}")
            if i < 5:
                x = torch.tanh(x)
        return x


def predicted_log(u):
    """Stable log1p(exp(u)/epsilon), with the accepted autodiff kernel."""
    result = torch.nn.functional.softplus(
        u - math.log(EPSILON), beta=1.0, threshold=40.0
    )
    if not torch.isfinite(result).all().item():
        raise ValueError("nonfinite predicted log coordinate")
    return result


def _transform(y, arm, arrays):
    name = "log" if arm == "A" else "floor"
    raw = (
        torch.log1p(y / EPSILON) if arm == "A" else torch.log(torch.clamp(y, min=FLOOR))
    )
    _tensor(raw, 160, "input transform")
    result = (raw - torch.from_numpy(arrays[name + "_mean"])) / torch.from_numpy(
        arrays[name + "_scale"]
    )
    return _tensor(result, 160, "standardized input transform")


def _decoded(model, latent, arrays, za):
    u = _tensor(
        model.decode(latent) + torch.from_numpy(arrays["intercept"]), 160, "decoder u"
    )
    yhat = _tensor(torch.exp(u), 160, "decoder exp")
    b, q = yhat @ za[:, 1], yhat @ za[:, 0]
    ye = q / b
    if (
        not torch.isfinite(b).all().item()
        or not torch.isfinite(q).all().item()
        or not torch.isfinite(ye).all().item()
        or (b <= 0).any().item()
        or ((ye < 0) | (ye > 1)).any().item()
    ):
        error = ValueError("invalid decoded inventory")
        error.evidence = {
            "decoded_inventory": {
                "rows": len(yhat),
                "invalid_B": int((~torch.isfinite(b) | (b <= 0)).sum().item()),
                "nonfinite_Q": int((~torch.isfinite(q)).sum().item()),
                "undefined_Ye": int((~torch.isfinite(ye)).sum().item()),
                "out_of_range_Ye": int(
                    (torch.isfinite(ye) & ((ye < 0) | (ye > 1))).sum().item()
                ),
            }
        }
        raise error
    return u, yhat


def loss_terms(u, y, za, slog, normalizers, *, active=TERMS):
    """Return named losses in the protocol's explicit order of operations."""
    _tensor(u, 160, "loss u")
    _tensor(y, 160, "loss reference")
    yhat = _tensor(torch.exp(u), 160, "loss exp")
    g = _tensor(torch.log1p(y / EPSILON), 160, "reference log coordinate")
    hhat = _tensor(predicted_log(u), 160, "predicted log coordinate")
    terms = {"Llog": torch.mean(((hhat - g) / slog) ** 2)}
    if any(name in active for name in TERMS[1:]):
        error = _tensor(yhat - y, 160, "physical residual")
    if "LX" in active:
        terms["LX"] = torch.mean(((za[:, 1] * error) / normalizers[0]) ** 2)
    if "LB" in active:
        terms["LB"] = torch.mean(((error @ za[:, 1]) / normalizers[1]) ** 2)
    if "LQ" in active:
        terms["LQ"] = torch.mean(((error @ za[:, 0]) / normalizers[2]) ** 2)
    if any(not torch.isfinite(value).item() for value in terms.values()):
        raise ValueError("nonfinite loss term")
    return terms


def _empty_counters():
    return {
        "row_visits": 0,
        "component_evaluations": 0,
        "optimizer_steps": 0,
        "underflow_components": 0,
        "underflow_rows": 0,
        "positive_reference_lost": 0,
        "positive_subnormal_components": 0,
        "positive_subfloor_components": 0,
        "squared_residual_underflows": 0,
        "minimum_u": None,
    }


def _observe(counters, u, yhat, y):
    with torch.no_grad():
        zero = yhat == 0
        positive = yhat > 0
        counters["row_visits"] += len(y)
        counters["component_evaluations"] += y.numel()
        counters["underflow_components"] += int(zero.sum().item())
        counters["underflow_rows"] += int(zero.any(dim=1).sum().item())
        counters["positive_reference_lost"] += int((zero & (y > 0)).sum().item())
        counters["positive_subnormal_components"] += int(
            (positive & (yhat < torch.finfo(torch.float64).tiny)).sum().item()
        )
        counters["positive_subfloor_components"] += int(
            (positive & (yhat < FLOOR)).sum().item()
        )
        error = yhat - y
        # Only small residuals can square to zero. Avoid creating an inactive
        # physical square at large values in log-only training arms.
        small = error[abs(error) < math.sqrt(torch.finfo(torch.float64).tiny)]
        counters["squared_residual_underflows"] += int(
            ((small != 0) & (small.square() == 0)).sum().item()
        )
        minimum = float(u.min().item())
        counters["minimum_u"] = (
            minimum
            if counters["minimum_u"] is None
            else min(minimum, counters["minimum_u"])
        )


def _merge_counters(total, part):
    for name, value in part.items():
        if name == "minimum_u":
            if value is not None:
                total[name] = value if total[name] is None else min(total[name], value)
        else:
            total[name] += value


@contextmanager
def _training_evidence(total, current, epoch, batch_start):
    """Attach partial numerical counts to failures without replacing the cause."""
    try:
        yield
    except Exception as error:
        counters = total.copy()
        _merge_counters(counters, current)
        error.evidence = {
            **getattr(error, "evidence", {}),
            "epoch": epoch,
            "batch_start": batch_start,
            "training_counters": counters,
        }
        raise


def _parameter_digest(model):
    digest = hashlib.sha256()
    for name, value in model.state_dict().items():
        digest.update(name.encode("utf-8"))
        digest.update(value.detach().numpy().tobytes())
    return digest.hexdigest()


def _check_optimizer(model, optimizer):
    if any(not torch.isfinite(p).all().item() for p in model.parameters()):
        raise ValueError("nonfinite parameter after optimizer update")
    for state in optimizer.state.values():
        for value in state.values():
            if (
                isinstance(value, torch.Tensor)
                and not torch.isfinite(value).all().item()
            ):
                raise ValueError("nonfinite optimizer state after update")
            if isinstance(value, (int, float)) and not math.isfinite(value):
                raise ValueError("nonfinite optimizer state after update")


def fit(y, za, arm, seed_index, *, record_epoch, shared_statistics=None):
    """Fit only ordered training Y, returning the fixed final checkpoint.

    EPOCHS is fixed to 300 for the real entry point. Public synthetic tests may
    monkeypatch it; the campaign must enforce the accepted value independently.
    """
    _arm_seed(arm, seed_index)
    if not callable(record_epoch):
        raise ValueError("record_epoch must be callable")
    configure_runtime()
    start_statistics = time.perf_counter()
    if shared_statistics is None:
        arrays = fit_statistics(y, za)
    else:
        # The supervisor binds the donor artifact to the identical train
        # contract; validation here is numerical and does not inspect identities.
        validate_inputs(y, za)
        validate_artifact(shared_statistics)
        arrays = {
            name: value.copy()
            for name, value in shared_statistics.items()
            if not name.startswith("layers.")
        }
    train = torch.from_numpy(y)
    za_t = torch.tensor(np.asarray(za), dtype=torch.float64, device="cpu")
    x = _transform(train, arm, arrays)
    slog = torch.from_numpy(arrays["log_scale"])
    normalizers = torch.from_numpy(arrays["normalizers"])
    statistics_time = time.perf_counter() - start_statistics
    start_setup = time.perf_counter()
    model = CompositionAutoencoder(seed_index)
    initial_sha256 = _parameter_digest(model)
    optimizer = torch.optim.Adam(
        model.parameters(),
        lr=0.001,
        betas=(0.9, 0.999),
        eps=1e-8,
        weight_decay=0,
        amsgrad=False,
        foreach=False,
        fused=False,
        maximize=False,
        capturable=False,
        differentiable=False,
    )
    generator = torch.Generator(device="cpu").manual_seed(SEEDS[seed_index - 1][1])
    setup_time = time.perf_counter() - start_setup
    total_counters = _empty_counters()
    optimization_time = 0.0
    for epoch in range(1, EPOCHS + 1):
        start_epoch = time.perf_counter()
        order = torch.randperm(len(y), generator=generator)
        epoch_counters = _empty_counters()
        totals = {name: 0.0 for name in ACTIVE[arm]}
        totals["objective"] = 0.0
        for start in range(0, len(y), BATCH_SIZE):
            with _training_evidence(total_counters, epoch_counters, epoch, start):
                indices = order[start : start + BATCH_SIZE]
                batch, batch_x = train[indices], x[indices]
                optimizer.zero_grad(set_to_none=True)
                latent = model.encode(batch_x)
                u, yhat = _decoded(model, latent, arrays, za_t)
                _observe(epoch_counters, u, yhat, batch)
                terms = loss_terms(
                    u, batch, za_t, slog, normalizers, active=ACTIVE[arm]
                )
                objective = terms["Llog"]
                for name in ACTIVE[arm][1:]:
                    objective = objective + terms[name]
                if not torch.isfinite(objective).item():
                    raise ValueError("nonfinite training objective")
                for name, value in terms.items():
                    totals[name] += value.item() * len(batch)
                totals["objective"] += objective.item() * len(batch)
                objective.backward()
                if any(
                    p.grad is None or not torch.isfinite(p.grad).all().item()
                    for p in model.parameters()
                ):
                    raise ValueError("nonfinite gradient before update")
                optimizer.step()
                epoch_counters["optimizer_steps"] += 1
                _check_optimizer(model, optimizer)
        optimization_time += time.perf_counter() - start_epoch
        _merge_counters(total_counters, epoch_counters)
        losses = {name: value / len(y) for name, value in totals.items()}
        if not all(math.isfinite(value) for value in losses.values()):
            raise ValueError("nonfinite epoch loss reduction")
        record_epoch(
            {
                "epoch": epoch,
                "order_sha256": hashlib.sha256(order.numpy().tobytes()).hexdigest(),
                "losses": losses,
                "counters": epoch_counters,
            }
        )
    arrays.update(
        {
            name: value.detach().numpy().copy()
            for name, value in model.state_dict().items()
        }
    )
    validate_artifact(arrays)
    return arrays, {
        "initial_sha256": initial_sha256,
        "epochs": EPOCHS,
        "selected_epoch": EPOCHS,
        "reason": "fixed_epoch_cap",
        "shared_statistics_restored": shared_statistics is not None,
        "training_counters": total_counters,
        "timing": {
            "statistics_transforms": statistics_time,
            "initialization_optimizer_setup": setup_time,
            "optimization": optimization_time,
        },
    }


def evaluate(y, za, arm, arrays):
    """Reload numeric state and evaluate ordered batches, without fitting anything."""
    _arm_seed(arm)
    validate_artifact(arrays)
    validate_inputs(y, za)
    configure_runtime()
    start_evaluation = time.perf_counter()
    model = CompositionAutoencoder(1)
    model.load_state_dict(
        {name: torch.from_numpy(arrays[name].copy()) for name in model.state_dict()}
    )
    model.eval()
    y_t = torch.from_numpy(y)
    za_t = torch.tensor(np.asarray(za), dtype=torch.float64, device="cpu")
    slog, norms = (
        torch.from_numpy(arrays["log_scale"]),
        torch.from_numpy(arrays["normalizers"]),
    )
    counters = _empty_counters()
    totals = dict.fromkeys(TERMS, 0.0)
    latent_parts, u_parts, yhat_parts = [], [], []
    with torch.inference_mode():
        for start in range(0, len(y), BATCH_SIZE):
            batch = y_t[start : start + BATCH_SIZE]
            latent = model.encode(_transform(batch, arm, arrays))
            u, yhat = _decoded(model, latent, arrays, za_t)
            terms = loss_terms(u, batch, za_t, slog, norms)
            _observe(counters, u, yhat, batch)
            for name, value in terms.items():
                totals[name] += value.item() * len(batch)
            latent_parts.append(latent.numpy().copy())
            u_parts.append(u.numpy().copy())
            yhat_parts.append(yhat.numpy().copy())
    terminal = {name: value / len(y) for name, value in totals.items()}
    if not all(math.isfinite(value) for value in terminal.values()):
        raise ValueError("nonfinite terminal loss reduction")
    latent = np.concatenate(latent_parts)
    elapsed = time.perf_counter() - start_evaluation

    def timed_encode():
        for start in range(0, len(y), BATCH_SIZE):
            model.encode(_transform(y_t[start : start + BATCH_SIZE], arm, arrays))

    def timed_decode():
        for start in range(0, len(y), BATCH_SIZE):
            # Include the same guarded decode+exp path as the reported outputs.
            _decoded(
                model,
                torch.from_numpy(latent[start : start + BATCH_SIZE]),
                arrays,
                za_t,
            )

    with torch.inference_mode():
        timed_encode()
        timed_decode()
        encode_samples, decode_samples = [], []
        for _ in range(3):
            start = time.perf_counter()
            timed_encode()
            encode_samples.append(time.perf_counter() - start)
            start = time.perf_counter()
            timed_decode()
            decode_samples.append(time.perf_counter() - start)
    return {
        "latent": latent,
        "u": np.concatenate(u_parts),
        "yhat": np.concatenate(yhat_parts),
        "terminal_terms": terminal,
        "counters": counters,
        "timing": {
            "evaluation": elapsed,
            "transform_encode_samples": encode_samples,
            "decode_exp_samples": decode_samples,
            "transform_encode_median": float(np.median(encode_samples)),
            "decode_exp_median": float(np.median(decode_samples)),
            "batch_size": BATCH_SIZE,
            "warmup_passes": 1,
            "repetitions": 3,
            "kernel_scope": "guarded CPU paths; decode includes exp and inventory checks; ordered full-split passes",
        },
    }
