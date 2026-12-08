"""Evaluate frozen composition-map differentials at unchanged physical Y."""

from dataclasses import dataclass

import numpy as np
import torch

from crucible import ae_reconstruction as ae
from crucible import pca_reconstruction as pca


@dataclass(frozen=True)
class Direction:
    z: np.ndarray
    Yhat: np.ndarray
    u: np.ndarray
    H: np.ndarray


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _check_rate(y, rate):
    require(
        rate.dtype == np.float64 and rate.shape == y.shape and np.isfinite(rate).all(),
        "invalid native binary64 rate matrix",
    )


def pca_direction(y, rate, basis, rank):
    _check_rate(y, rate)
    z = pca.encode(y, basis, rank)
    vectors = basis["components"][:rank]
    u = rate @ vectors.T
    h = u @ vectors
    require(np.isfinite(u).all() and np.isfinite(h).all(), "nonfinite PCA direction")
    return Direction(z, pca.decode(z, basis, rank), u, h)


def _network_direction(layers, point, direction, name):
    for index, layer in enumerate(layers):
        point = layer(point)
        direction = torch.nn.functional.linear(direction, layer.weight)
        require(torch.isfinite(point).all().item(), f"nonfinite {name} affine {index}")
        require(
            torch.isfinite(direction).all().item(),
            f"nonfinite {name} affine JVP {index}",
        )
        if index < len(layers) - 1:
            # sech(a)^2 is the derivative of tanh(a). Splitting its two
            # factors also avoids underflowing the slope before multiplying u.
            decay = torch.exp(-point.abs())
            sech = 2 * decay / (1 + decay.square())
            direction = (direction * sech) * sech
            point = torch.tanh(point)
            require(
                torch.isfinite(direction).all().item(), f"nonfinite {name} tanh JVP"
            )
    return point, direction


@torch.inference_mode()
def ae_direction(y, rate, model, fitted):
    _check_rate(y, rate)
    x = ae.transform(y, fitted)
    scale = fitted["scale"]
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        denominator = (y + ae.EPSILON) * scale
        dx = rate / denominator
    require(
        np.isfinite(denominator).all() and np.isfinite(dx).all(),
        "nonfinite physical encoder JVP",
    )
    z, u = _network_direction(
        model.layers[:3], torch.from_numpy(x), torch.from_numpy(dx), "encoder"
    )
    v, dv = _network_direction(model.layers[3:], z, u, "decoder")
    v = v.numpy()
    with np.errstate(over="ignore", invalid="ignore"):
        exponent = v * scale + fitted["mean"]
        exponential = np.exp(exponent)
        h = ae.EPSILON * exponential * scale * dv.numpy()
    require(
        np.isfinite(exponent).all() and np.isfinite(exponential).all(),
        "nonfinite physical inverse exponent",
    )
    require(np.isfinite(h).all(), "nonfinite physical decoder JVP")
    return Direction(z.numpy(), ae.inverse_transform(v, fitted), u.numpy(), h)
