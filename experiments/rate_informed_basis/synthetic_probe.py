"""Public deterministic math fixtures for the proposed rank-32 comparison."""

from fractions import Fraction
from itertools import accumulate, combinations

import numpy as np
from scipy.linalg import svd


def fit_blocks(centered, rates, groups, histories):
    exact_weights = [Fraction(0)] * len(rates)
    group_ids = np.unique(groups)
    for group in group_ids:
        in_group = groups == group
        group_histories = np.unique(histories[in_group])
        for history in group_histories:
            rows = in_group & (histories == history)
            indices = np.flatnonzero(rows)
            weight = Fraction(1, len(group_ids) * len(group_histories) * len(indices))
            for index in indices:
                exact_weights[index] = weight

    norms = np.linalg.norm(rates, axis=1)
    order = np.argsort(norms, kind="stable")
    positive = order[norms[order] > 0]
    positive_weights = [exact_weights[index] for index in positive]
    total = sum(positive_weights)
    scale = next(
        norms[index]
        for index, partial in zip(positive, accumulate(positive_weights), strict=True)
        if 2 * partial >= total
    )
    weights = np.array(exact_weights, dtype=float)
    scaled_rates = rates / np.maximum(scale, norms)[:, None]
    state_block = centered / np.sqrt(2 * np.sum(centered**2))
    weighted_rates = np.sqrt(weights)[:, None] * scaled_rates
    rate_block = weighted_rates / np.sqrt(2 * np.sum(weighted_rates**2))
    return state_block, rate_block, weights, scaled_rates, scale


def probe_fit():
    amplitudes = np.linspace(2, 1, 32)
    amplitudes[-1] = 0.01
    positive_states = amplitudes[:, None] * np.eye(160)[:32]
    centered = np.vstack((positive_states, -positive_states))
    rates = np.zeros_like(centered)
    rates[:, 32] = np.tile([0, 0.01, -1, 1e12], 16)
    groups = np.repeat([0, 1], 32)
    histories = np.repeat([0, 1, 2], [8, 24, 32])
    states, tangents, weights, scaled, scale = fit_blocks(
        centered, rates, groups, histories
    )
    np.testing.assert_allclose([np.sum(states**2), np.sum(tangents**2)], [0.5, 0.5])
    np.testing.assert_allclose(
        [sum(weights[histories == index]) for index in range(3)], [0.25, 0.25, 0.5]
    )
    assert scale == 1
    np.testing.assert_array_equal(scaled[:4, 32], [0, 0.01, -1, 1])

    faster = rates.copy()
    faster[3::4, 32] = 1e20
    _, faster_tangents, _, _, _ = fit_blocks(centered, faster, groups, histories)
    np.testing.assert_array_equal(tangents, faster_tangents)

    _, _, right = svd(np.vstack((states, tangents)), full_matrices=False)
    basis = right[:32]
    np.testing.assert_allclose(basis @ basis.T, np.eye(32), atol=1e-12)
    expected = np.eye(160)[[*range(31), 32]]
    np.testing.assert_allclose(basis.T @ basis, expected.T @ expected, atol=1e-12)
    group_ids = np.repeat([0, 1], [2, 6])
    _, _, _, _, half_tie_scale = fit_blocks(
        np.tile([[-1.0], [1.0]], (4, 1)),
        np.arange(1.0, 9.0)[:, None],
        group_ids,
        group_ids,
    )
    assert half_tie_scale == 2
    print(
        "Fit: both block energies 0.5; decade-spanning clipping; expected rank-32 span"
    )
    print("Weighted median: exact half-weight fixture selects 2")


def mass_shift(values, mass, target, free, switchable):
    """Solve the one-dimensional mass equation for small fixture vectors."""
    order = np.flatnonzero(switchable)
    order = order[np.argsort(-(values[order] / mass[order]), kind="stable")]
    for count in range(len(order) + 1):
        active = free.copy()
        active[order[:count]] = True
        if not active.any():
            continue
        shift = (mass[active] @ values[active] - target) / (mass[active] @ mass[active])
        slack = values - shift * mass
        if np.all(slack[order[:count]] >= 0) and np.all(slack[order[count:]] <= 0):
            return shift
    raise AssertionError("no active interval for fixture")


def projection(values, mass, target):
    free = np.zeros(len(values), dtype=bool)
    shift = mass_shift(values, mass, target, free, ~free)
    slack = values - shift * mass
    return np.maximum(slack, 0), slack


def enumerate_projection(values, mass, target):
    """Independent primal oracle by exhaustive enumeration of feasible faces."""
    best = None
    for size in range(1, len(values) + 1):
        for support in combinations(range(len(values)), size):
            indices = list(support)
            face = np.zeros_like(values)
            normal = mass[indices]
            correction = (target - normal @ values[indices]) / (normal @ normal)
            face[indices] = values[indices] + correction * normal
            if np.all(face >= 0):
                objective = np.linalg.norm(face - values)
                if best is None or objective < best[0]:
                    best = objective, face
    assert best is not None
    return best[1]


def directional(slack, tangent, mass, inventory_rate):
    free = slack > 0
    ties = slack == 0
    shift = mass_shift(tangent, mass, inventory_rate, free, ties)
    adjusted = tangent - shift * mass
    return np.where(free, adjusted, np.where(ties, np.maximum(adjusted, 0), 0))


def probe_decoder():
    mass = np.array([1.0, 2.0, 3.0, 4.0])
    charge = np.array([0.0, 1.0, 1.0, 2.0])
    tangent = np.array([0.0, 1.0, 0.5, -0.25])
    inventory_rate = 0.05
    for values in (np.array([1.0, 0.0, -0.5, 0.0]), np.array([0.5, 0.25, -0.5, -0.5])):
        decoded, slack = projection(values, mass, 1)
        np.testing.assert_allclose(decoded, enumerate_projection(values, mass, 1))
        forward = directional(slack, tangent, mass, inventory_rate)
        backward = -directional(slack, -tangent, mass, -inventory_rate)
        np.testing.assert_allclose(mass @ forward, inventory_rate, atol=1e-15)
        np.testing.assert_allclose(mass @ backward, inventory_rate, atol=1e-15)

        for step in (1e-4, 1e-5):
            plus = enumerate_projection(
                values + step * tangent, mass, 1 + step * inventory_rate
            )
            minus = enumerate_projection(
                values - step * tangent, mass, 1 - step * inventory_rate
            )
            np.testing.assert_allclose((plus - decoded) / step, forward, atol=1e-7)
            np.testing.assert_allclose((decoded - minus) / step, backward, atol=1e-7)
            ye_rate = charge @ forward - (charge @ decoded) * inventory_rate
            ye_secant = (charge @ plus / (mass @ plus) - charge @ decoded) / step
            np.testing.assert_allclose(ye_secant, ye_rate, atol=1e-5)
        assert abs(ye_rate) > 0.1
        assert np.linalg.norm(directional(slack, tangent, mass, 0) - forward) > 0.01
        if np.any(slack == 0):
            assert np.linalg.norm((plus - minus) / (2 * step) - forward) > 0.1
            assert forward[1] > 0 and backward[3] < 0
        else:
            np.testing.assert_allclose(forward, backward, atol=1e-12)
    print(
        "Decode: independent projection oracle, two one-sided steps, moving B0 and Ye"
    )
    print(
        "Negative controls: centered kink secant and omitted inventory tangent detected"
    )


if __name__ == "__main__":
    probe_fit()
    probe_decoder()
