"""Check the proposed derivative equations using only built-in public fixtures."""

import numpy as np
import torch

from crucible.ae_reconstruction import (
    EPSILON,
    Autoencoder,
    inverse_transform,
    transform,
)


def check_close(label, actual, expected, tolerance):
    """Use relative vector error so tiny native-Y outputs cannot pass as zeros."""
    reference_norm = np.linalg.norm(expected)
    error = np.linalg.norm(actual - expected) / reference_norm
    if not np.isfinite(error) or error > tolerance:
        raise ValueError(f"{label}: relative error {error} exceeds {tolerance}")
    return float(error)


def affine_tanh_direction(layers, point, direction):
    """Independent row-vector propagation through the two tanh hidden layers."""
    for index, layer in enumerate(layers):
        weight = layer.weight.detach().numpy()
        point = point @ weight.T + layer.bias.detach().numpy()
        direction = direction @ weight.T
        if index < 2:
            point = np.tanh(point)
            direction = direction * (1 - point**2)
    return direction


def centered_check(forward, point, direction, derivative):
    errors = []
    for step in (1e-2, 1e-3, 1e-4, 1e-5):
        estimate = (
            forward(point + step * direction) - forward(point - step * direction)
        ) / (2 * step)
        errors.append(
            np.linalg.norm(estimate - derivative) / np.linalg.norm(derivative)
        )
    if not np.isfinite(errors).all() or not any(
        max(a, b) <= 1e-6 for a, b in zip(errors, errors[1:], strict=False)
    ):
        raise ValueError(f"finite-difference sweep failed: {errors}")
    return min(errors)


def ae_probe():
    # Constructor seed and architecture are public. No fitted artifact is loaded.
    model = Autoencoder().eval()
    rng = np.random.default_rng(309)
    mean = np.linspace(0.5, 4.0, 160)
    std = np.linspace(0.3, 3.0, 160)
    scale = np.maximum(std, 1)
    fitted = {"mean": mean, "std": std, "scale": scale}
    y = EPSILON * rng.uniform(0.1, 30, size=(1, 160))
    f = y * rng.uniform(-0.5, 0.5, size=y.shape)
    x = transform(y, fitted)
    dx = f / (EPSILON + y) / scale
    z = model.encode(torch.from_numpy(x)).detach().numpy()
    dz = affine_tanh_direction(model.layers[:3], x, dx)
    decoded_x = model.decode(torch.from_numpy(z)).detach().numpy()
    decoded_dx = affine_tanh_direction(model.layers[3:], z, dz)
    decoded_f = EPSILON * np.exp(decoded_x * scale + mean) * scale * decoded_dx

    def encode(raw_y):
        return model.encode((torch.log1p(raw_y / EPSILON) - mean_t) / scale_t)

    def decode(latent):
        return EPSILON * torch.expm1(model.decode(latent) * scale_t + mean_t)

    mean_t, scale_t = map(torch.from_numpy, (mean, scale))
    _, ad_z = torch.autograd.functional.jvp(
        encode, torch.from_numpy(y), torch.from_numpy(f)
    )
    _, ad_f = torch.autograd.functional.jvp(decode, torch.from_numpy(z), ad_z)
    print(
        "AE encoder/decoded JVP relative errors",
        check_close("latent", ad_z.numpy(), dz, 1e-11),
        check_close("native Y/s", ad_f.numpy(), decoded_f, 1e-11),
    )

    def forward_encoder(raw_y):
        return model.encode(torch.from_numpy(transform(raw_y, fitted))).detach().numpy()

    def forward_decoder(latent):
        standardized = model.decode(torch.from_numpy(latent)).detach().numpy()
        return inverse_transform(standardized, fitted)

    print(
        "Best centered differences, encoder and full map",
        centered_check(forward_encoder, y, f, dz),
        centered_check(
            lambda state: forward_decoder(forward_encoder(state)), y, f, decoded_f
        ),
    )
    # The positive one-sided derivative at zero exercises the actual domain.
    zeros = np.zeros_like(y)
    inward = np.full_like(y, EPSILON)
    at_zero = affine_tanh_direction(
        model.layers[:3], transform(zeros, fitted), inward / EPSILON / scale
    )
    step = 1e-5
    estimate = (
        -3 * forward_encoder(zeros)
        + 4 * forward_encoder(step * inward)
        - forward_encoder(2 * step * inward)
    ) / (2 * step)
    print(
        "Zero-boundary one-sided relative error",
        check_close("boundary", estimate, at_zero, 1e-7),
    )


def pca_probe():
    # The plane x=y has a known normal; use a nonzero affine center.
    basis = np.array([[1 / np.sqrt(2), 1 / np.sqrt(2), 0], [0, 0, 1]])
    center = np.array([4.0, 3.0, 8.0])
    state = np.array([3.0, 1.0, 2.0])
    rate = np.array([3.0, -1.0, -2.0])
    projected = (rate @ basis.T) @ basis
    expected = np.array([1.0, 1.0, -2.0])
    check_close("PCA plane", projected, expected, 1e-14)
    np.testing.assert_allclose((rate - projected) @ basis.T, 0, atol=1e-14)
    print(
        "PCA centered difference",
        centered_check(
            lambda y: ((y - center) @ basis.T) @ basis + center, state, rate, expected
        ),
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    pca_probe()
    ae_probe()
