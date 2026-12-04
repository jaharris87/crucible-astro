"""Phase 3B composition-only autoencoder utilities; no kinetics calls."""

import copy
import json
import math
import time
from pathlib import Path

import numpy as np
import torch

from crucible import pca_reconstruction as pca

EPSILON = 1e-10
SEED = 20261203
PROTOCOL_SHA256 = "a1c06a8e209c3e7fd0db2a8ffad5ecb3797c8930424e7ebdb09256bd3382efb7"


class Autoencoder(torch.nn.Module):
    """The fixed 160-to-16-to-160 binary64 composition representation."""

    def __init__(self):
        super().__init__()
        torch.manual_seed(SEED)
        sizes = (160, 64, 32, 16, 32, 64, 160)
        self.layers = torch.nn.ModuleList(
            torch.nn.Linear(a, b, dtype=torch.float64, device="cpu")
            for a, b in zip(sizes[:-1], sizes[1:], strict=True)
        )

    @staticmethod
    def _check(value, width, name):
        if (
            not isinstance(value, torch.Tensor)
            or value.device.type != "cpu"
            or value.dtype != torch.float64
            or value.ndim != 2
            or value.shape[0] == 0
            or value.shape[1] != width
            or not torch.isfinite(value).all().item()
        ):
            raise ValueError("invalid or nonfinite " + name)

    def encode(self, x):
        self._check(x, 160, "encoder input")
        hidden = self.layers[0](x)
        self._check(hidden, 64, "encoder first affine intermediate")
        hidden = self.layers[1](torch.tanh(hidden))
        self._check(hidden, 32, "encoder second affine intermediate")
        z = self.layers[2](torch.tanh(hidden))
        self._check(z, 16, "latent state")
        return z

    def decode(self, z):
        self._check(z, 16, "latent state")
        hidden = self.layers[3](z)
        self._check(hidden, 32, "decoder first affine intermediate")
        hidden = self.layers[4](torch.tanh(hidden))
        self._check(hidden, 64, "decoder second affine intermediate")
        x = self.layers[5](torch.tanh(hidden))
        self._check(x, 160, "decoder output")
        return x

    def forward(self, x):
        return self.decode(self.encode(x))


class Selection:
    """Track strict best checkpoint and the separate significant-improvement clock."""

    def __init__(self):
        self.best = math.inf
        self.best_epoch = 0
        self.reference = None
        self.patience = 0

    def observe(self, epoch, value):
        if not math.isfinite(value) or epoch < 1:
            raise ValueError("nonfinite validation loss or invalid epoch")
        if value < self.best:
            self.best, self.best_epoch = value, epoch
        if self.reference is None:
            self.reference = value
        elif value <= self.reference - 1e-6:
            self.reference, self.patience = value, 0
        else:
            self.patience += 1
        return self.patience >= 30


def fit_model(train_x, validation_x, *, epoch_callback=None, timing=None):
    """Run the fixed optimizer campaign and return the validation-selected model."""
    train = _matrix(train_x, "training coordinates")
    val = _matrix(validation_x, "validation coordinates")
    if train.shape[1] != 160 or val.shape[1] != 160:
        raise ValueError("invalid species dimension")
    torch.set_num_threads(1)
    if torch.get_num_interop_threads() != 1:
        torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    model = Autoencoder()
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
    generator = torch.Generator(device="cpu").manual_seed(20261204)
    train_t = torch.from_numpy(train)
    validation_t = torch.from_numpy(val)
    selection = Selection()
    trace = []
    best_weights = None
    reason = "max_epochs"
    if timing is not None:
        timing.update(optimization=0.0, validation=0.0)
    for epoch in range(1, 301):
        epoch_start = time.perf_counter()
        model.train()
        order = torch.randperm(len(train), generator=generator)
        total = 0.0
        for start in range(0, len(train), 256):
            batch = train_t[order[start : start + 256]]
            optimizer.zero_grad(set_to_none=True)
            loss = torch.mean((model(batch) - batch) ** 2)
            if not torch.isfinite(loss).item():
                raise ValueError("nonfinite training loss")
            total += loss.item() * len(batch)
            loss.backward()
            optimizer.step()
            if any(
                not torch.isfinite(param).all().item() for param in model.parameters()
            ):
                raise ValueError("nonfinite model parameter")
        if timing is not None:
            timing["optimization"] += time.perf_counter() - epoch_start
        validation_start = time.perf_counter()
        model.eval()
        with torch.inference_mode():
            loss_val = torch.mean((model(validation_t) - validation_t) ** 2).item()
        if timing is not None:
            timing["validation"] += time.perf_counter() - validation_start
        previous_best = selection.best_epoch
        stop = selection.observe(epoch, loss_val)
        if selection.best_epoch != previous_best:
            best_weights = copy.deepcopy(model.state_dict())
        trace.append(
            dict(
                epoch=epoch,
                train_loss=total / len(train),
                validation_loss=loss_val,
                best_epoch=selection.best_epoch,
                stopping_reference=selection.reference,
                patience=selection.patience,
            )
        )
        if epoch_callback is not None:
            epoch_callback(trace[-1].copy())
        if stop:
            reason = "validation_patience"
            break
    model.load_state_dict(best_weights)
    model.eval()
    return (
        model,
        trace,
        dict(
            best_epoch=selection.best_epoch,
            epochs=epoch,
            reason=reason,
            best_validation_loss=selection.best,
        ),
    )


def _matrix(values, name, *, nonnegative=False):
    array = np.asarray(values)
    if array.dtype != np.float64 or array.ndim != 2 or min(array.shape) == 0:
        raise ValueError(f"{name} must be a nonempty binary64 matrix")
    if not np.isfinite(array).all():
        raise ValueError(f"nonfinite {name}")
    if nonnegative and (array < 0).any():
        raise ValueError(f"negative {name}")
    return array


def _validate_fitted(fitted, width):
    if set(fitted) != {"mean", "std", "scale"}:
        raise ValueError("invalid transform fields")
    for name in fitted:
        item = np.asarray(fitted[name])
        if (
            item.dtype != np.float64
            or item.shape != (width,)
            or not np.isfinite(item).all()
        ):
            raise ValueError("invalid transform " + name)
    if (fitted["std"] < 0).any() or not np.array_equal(
        fitted["scale"], np.maximum(fitted["std"], 1.0)
    ):
        raise ValueError("invalid transform scale")


def fit_transform(values):
    """Fit population statistics on training compositions only."""
    y = _matrix(values, "Y", nonnegative=True)
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        q = np.log1p(y / EPSILON)
    if not np.isfinite(q).all():
        raise ValueError("nonfinite transformed Y")
    mean = q.mean(axis=0)
    std = q.std(axis=0, ddof=0)
    fitted = {"mean": mean, "std": std, "scale": np.maximum(std, 1.0)}
    _validate_fitted(fitted, y.shape[1])
    return fitted


def transform(values, fitted):
    """Map finite nonnegative physical Y into standardized log coordinates."""
    y = _matrix(values, "Y", nonnegative=True)
    _validate_fitted(fitted, y.shape[1])
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        result = (np.log1p(y / EPSILON) - fitted["mean"]) / fitted["scale"]
    if not np.isfinite(result).all():
        raise ValueError("nonfinite transformed Y")
    return result


def inverse_transform(values, fitted):
    """Invert standardized log coordinates without clipping decoded negatives."""
    x = _matrix(values, "coordinates")
    _validate_fitted(fitted, x.shape[1])
    with np.errstate(over="ignore", invalid="ignore"):
        q = x * fitted["scale"] + fitted["mean"]
        result = EPSILON * np.expm1(q)
    if not np.isfinite(q).all() or not np.isfinite(result).all():
        raise ValueError("nonfinite inverse transform")
    return result


def save_artifact(directory, model, fitted, contract):
    """Write an exclusive numeric-only representation and its binding manifest."""
    directory = Path(directory)
    _validate_fitted(fitted, 160)
    arrays = {
        "transform_" + key: np.array(value, copy=True) for key, value in fitted.items()
    }
    arrays.update(
        {
            key: value.detach().cpu().numpy().copy()
            for key, value in model.state_dict().items()
        }
    )
    if any(a.dtype != np.float64 or not np.isfinite(a).all() for a in arrays.values()):
        raise ValueError("nonfinite or invalid representation")
    path = directory / "representation.npz"
    with path.open("xb") as stream:
        np.savez(stream, **arrays)
    pca.write_json(
        directory / "representation.json",
        {
            "schema": "crucible.ae-reconstruction.v1",
            "protocol_sha256": PROTOCOL_SHA256,
            "contract": contract,
            "payload": pca.file_binding(path),
            "arrays": {name: pca.array_hash(value) for name, value in arrays.items()},
        },
    )


def load_artifact(directory, contract):
    """Verify all bindings before loading numeric arrays and rebuilding the map."""
    directory = Path(directory)
    manifest = json.loads((directory / "representation.json").read_text())
    if (
        manifest.get("schema") != "crucible.ae-reconstruction.v1"
        or manifest.get("protocol_sha256") != PROTOCOL_SHA256
    ):
        raise ValueError("invalid artifact schema or protocol")
    if manifest.get("contract") != contract:
        raise ValueError("artifact contract mismatch")
    path = directory / "representation.npz"
    if manifest.get("payload") != pca.file_binding(path):
        raise ValueError("artifact payload mismatch")
    with np.load(path, allow_pickle=False) as archive:
        if len(archive.files) != len(set(archive.files)):
            raise ValueError("duplicate artifact fields")
        arrays = {name: archive[name] for name in archive.files}
    if manifest.get("arrays") != {
        name: pca.array_hash(value) for name, value in arrays.items()
    }:
        raise ValueError("artifact arrays mismatch")
    model = Autoencoder()
    expected = model.state_dict()
    if set(arrays) != set(expected) | {
        "transform_mean",
        "transform_std",
        "transform_scale",
    }:
        raise ValueError("artifact fields mismatch")
    fitted = {name: arrays["transform_" + name] for name in ("mean", "std", "scale")}
    _validate_fitted(fitted, 160)
    state = {}
    for name, tensor in expected.items():
        a = arrays[name]
        if (
            a.dtype != np.float64
            or a.shape != tuple(tensor.shape)
            or not np.isfinite(a).all()
        ):
            raise ValueError("invalid artifact parameter " + name)
        state[name] = torch.from_numpy(a.copy())
    model.load_state_dict(state)
    model.eval()
    return model, fitted


def evaluate_reconstruction(data, yhat, train_min, train_max, *, timing=None):
    """Compute 3A-compatible raw/projected reports and the projection's effects."""
    raw = _matrix(yhat, "reconstruction")
    start_projection = time.perf_counter()
    projected = np.maximum(raw, 0.0)
    if timing is not None:
        timing["projection"] = time.perf_counter() - start_projection
    za = np.asarray(data["species_Z_A"])
    z, a = za.T
    raw_b, projected_b = raw @ a, projected @ a
    raw_q, projected_q = raw @ z, projected @ z
    valid = (raw_b > 0) & (projected_b > 0)
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        raw_ye = raw_q[valid] / raw_b[valid]
        projected_ye = projected_q[valid] / projected_b[valid]
    valid_ye = np.isfinite(raw_ye) & np.isfinite(projected_ye)
    changed = raw != projected
    report = {
        "raw": pca.reconstruction_metrics(data, raw, train_min, train_max),
        "projected": pca.reconstruction_metrics(data, projected, train_min, train_max),
        "projection_effect": {
            "changed_components": int(changed.sum()),
            "changed_states": int(changed.any(axis=1).sum()),
            "delta_B": pca.scalar_errors(projected_b - raw_b),
            "delta_Q": pca.scalar_errors(projected_q - raw_q),
            "delta_Ye": pca.scalar_errors(projected_ye[valid_ye] - raw_ye[valid_ye]),
            "undefined_Ye_pairs": int(len(raw) - valid_ye.sum()),
        },
    }
    try:
        json.dumps(report, allow_nan=False)
    except ValueError as error:
        raise ValueError("nonfinite physical metric") from error
    return report, projected


def compare_reconstructions(reference, candidate, source, mode):
    """Enforce the declared reload/refit tolerances and sign-boundary rule."""
    a = _matrix(reference, "reference reconstruction")
    b = _matrix(candidate, "candidate reconstruction")
    y = _matrix(source, "source Y", nonnegative=True)
    if (
        a.shape != b.shape
        or a.shape != y.shape
        or mode not in ("reload", "reproduction")
    ):
        raise ValueError("reconstruction comparison contract")
    error = float(np.max(np.abs(a - b)))
    tolerance = (1e-12 if mode == "reload" else 1e-10) * max(1.0, float(np.max(abs(y))))
    if error > tolerance:
        raise ValueError("reconstruction difference exceeds tolerance")
    changed = (a < 0) != (b < 0)
    if np.any(changed & ((abs(a) > 1e-12) | (abs(b) > 1e-12))):
        raise ValueError("non-boundary sign difference")
    return {
        "max_absolute_error": error,
        "tolerance": tolerance,
        "changed_negative_components": int(changed.sum()),
        "reference_negative_components": int((a < 0).sum()),
        "candidate_negative_components": int((b < 0).sum()),
    }


def check_contract(contract):
    """Verify accepted 3A source and split identities independently of the loader."""
    shared = contract.get("shared", {})
    expected = {
        "overlay_sha256": "e1bcd8b3cceabf252c1307ad008cdbc4a1da1cd556e84bf923d742ce3cf2ce0c",
        "payload_sha256": "f4171d1600586f28b4a514071c8c029d1a84c7634f9f11ae8a6b4b25c6a0c980",
        "membership_sha256": "f5a99420101fb7b73e94d481d64aab2c279a5f04915d76f20b84edd2b98bdd3a",
        "eligibility_sha256": "9e135890f3ef34444a737475415b9e7d1d5fe861adbcda90c1297740bd2da2ad",
        "name": "ccsn-primary-native-rhs-pointwise",
        "version": "0.1.0",
        "use": "state_training",
    }
    if any(shared.get(k) != v for k, v in expected.items()):
        raise ValueError("accepted source binding mismatch")
    if (
        pca.digest(pca.json_bytes(shared.get("ordered_species")))
        != "762ae10a75a37493d279fd421a0c78ce71d322c4c2193a3ef883a1d8dfa4f3ad"
    ):
        raise ValueError("accepted species binding mismatch")
    roles = {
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
    for role, expected_role in roles.items():
        actual = contract.get("roles", {}).get(role, {})
        if (
            tuple(
                actual.get(k)
                for k in ("rows", "histories", "groups", "record_order_sha256")
            )
            != expected_role
        ):
            raise ValueError("accepted membership binding mismatch: " + role)


def compare_reports(reference, candidate, *, boundary_signs):
    """Compare all report fields; exact counts except documented boundary signs."""
    differences = []

    def visit(a, b, path):
        if isinstance(a, dict):
            if not isinstance(b, dict) or a.keys() != b.keys():
                raise ValueError("report keys differ at " + path)
            for key in a:
                visit(a[key], b[key], path + "/" + key)
        elif isinstance(a, list):
            if not isinstance(b, list) or len(a) != len(b):
                raise ValueError("report list differs at " + path)
            for i, (left, right) in enumerate(zip(a, b, strict=True)):
                visit(left, right, path + "/" + str(i))
        elif isinstance(a, (int, float)) and not isinstance(a, bool):
            if not isinstance(b, (int, float)) or isinstance(b, bool):
                raise ValueError("report numeric type differs at " + path)
            if a != b:
                differences.append({"field": path, "reference": a, "candidate": b})
            boundary_count = boundary_signs and path.endswith(
                ("/negative_components", "/negative_states")
            )
            equal = (
                a == b
                if isinstance(a, int)
                else np.isclose(a, b, rtol=1e-8, atol=1e-12)
            )
            if not equal and not boundary_count:
                raise ValueError("report difference at " + path)
        elif a != b:
            raise ValueError("report difference at " + path)

    visit(reference, candidate, "")
    return differences
