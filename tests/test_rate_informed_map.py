"""Public controls for the fitted objective and constrained derivatives."""

from itertools import combinations

import numpy as np
import pytest

from crucible import rate_informed_map as rib
from crucible.rate_directions import pca_direction


def _training(centered, rate, groups, histories):
    center = np.full(centered.shape[1], 3.0)
    return dict(
        Y=center + centered, fresh_rhs=rate, group=groups, particle0=histories
    ), center


def test_exact_half_positive_rate_cap_with_zero_filtered_population():
    centered = np.tile([[-1.0], [1.0]], (5, 1))
    groups = np.repeat([0, 1, 2], [2, 6, 2])
    rates = np.array([1, 2, 3, 4, 5, 6, 7, 8, 0, 0], dtype=np.float64)[:, None]
    data, center = _training(centered, rates, groups, groups)
    blocks = rib.training_blocks(data, center)
    assert blocks["rate_cap"] == 2
    np.testing.assert_allclose(blocks["state_energy"], 1)
    np.testing.assert_allclose(blocks["rate_energy"], 13 / 24)
    np.testing.assert_allclose(
        blocks["rate_weights"], np.repeat([1 / 6, 1 / 18, 1 / 6], [2, 6, 2])
    )
    assert not blocks["rate_block"][-2:].any()


def test_both_fit_blocks_and_saved_rank_use_the_frozen_objective(monkeypatch):
    amplitudes = np.linspace(2, 1, 32)
    amplitudes[-1] = 0.01
    positive_states = amplitudes[:, None] * np.eye(160)[:32]
    centered = np.vstack((positive_states, -positive_states))
    rates = np.zeros_like(centered)
    rates[:, 32] = np.tile([0, 0.01, -1, 1e12], 16)
    groups = np.repeat([0, 1], 32)
    histories = np.repeat([0, 1, 2], [8, 24, 32])
    data, center = _training(centered, rates, groups, histories)
    blocks = rib.training_blocks(data, center)
    np.testing.assert_allclose(
        [np.sum(blocks[key] ** 2) for key in ("state_block", "rate_block")], 0.5
    )
    np.testing.assert_allclose(
        [sum(blocks["rate_weights"][histories == h]) for h in range(3)],
        [0.25, 0.25, 0.5],
    )
    assert blocks["rate_cap"] == 1
    faster = rates.copy()
    faster[3::4, 32] = 1e20
    faster_blocks = rib.training_blocks({**data, "fresh_rhs": faster}, center)
    np.testing.assert_array_equal(blocks["rate_block"], faster_blocks["rate_block"])

    actual_svd = rib.svd
    calls = []

    def traced_svd(stack, **kwargs):
        calls.append(kwargs)
        np.testing.assert_array_equal(
            stack, np.vstack((blocks["state_block"], blocks["rate_block"]))
        )
        return actual_svd(stack, **kwargs)

    monkeypatch.setattr(rib, "svd", traced_svd)
    basis = rib.fit_basis(blocks)
    assert calls == [
        dict(full_matrices=False, lapack_driver="gesdd", check_finite=True)
    ]
    expected = np.eye(160)[[*range(31), 32]]
    np.testing.assert_allclose(
        basis["components"].T @ basis["components"], expected.T @ expected, atol=1e-12
    )
    assert rib.validate_basis(basis, blocks) is basis
    wrong = basis["components"].copy()
    wrong[0] = np.eye(160)[33]
    with pytest.raises(ValueError, match="training-block spectrum"):
        rib.validate_basis({**basis, "components": wrong}, blocks)
    with pytest.raises(
        ValueError, match="rate_cap does not match training preparation"
    ):
        rib.validate_basis({**basis, "rate_cap": np.array(4.0)}, blocks)
    assert len(calls) == 1


def test_zero_rates_fail_training_and_unresolved_rank_cut_fails_after_svd():
    center = np.ones(34)
    data = dict(
        Y=center + np.eye(34),
        fresh_rhs=np.zeros((34, 34)),
        group=np.arange(34),
        particle0=np.arange(34),
    )
    with pytest.raises(ValueError, match="no positive training rate norms"):
        rib.training_blocks(data, center)
    blocks = rib.training_blocks({**data, "fresh_rhs": np.eye(34)}, center)
    with pytest.raises(ValueError, match="unresolved rank-32 cutoff"):
        rib.fit_basis(blocks)


@pytest.mark.parametrize("tiny", [False, True])
def test_rate_scaling_preserves_unit_direction_at_binary64_ends(tiny):
    if tiny:
        small = np.nextafter(0.0, 1.0)
        rate = np.array([[small, small], [2 * small, 0.0]])
        expected_cap = small
    else:
        large = np.finfo(float).max
        rate = np.array([[1.0, 0.0], [large, large]])
        expected_cap = 1.0
    identity = np.arange(2)
    train, center = _training(np.eye(2), rate, identity, identity)
    blocks = rib.training_blocks(train, center)
    assert blocks["rate_cap"] == expected_cap
    np.testing.assert_allclose(blocks["rate_energy"], 1.0)
    np.testing.assert_allclose(np.linalg.norm(blocks["rate_block"], axis=1), [0.5, 0.5])


def _enumerated_projection(values, mass, inventory):
    # Solve the affine equality on every possible face, then minimize over
    # feasible faces independently of the production breakpoint search.
    best = (np.inf, None)
    for count in range(1, len(values) + 1):
        for face in combinations(range(len(values)), count):
            indices = list(face)
            normal = mass[indices]
            candidate = np.zeros_like(values)
            candidate[indices] = (
                values[indices]
                + ((inventory - normal @ values[indices]) / (normal @ normal)) * normal
            )
            distance = np.linalg.norm(candidate - values)
            if (candidate >= 0).all() and distance < best[0]:
                best = distance, candidate
    assert best[1] is not None
    return best[1]


@pytest.mark.parametrize("kink", [False, True])
def test_projection_and_both_signed_derivatives_against_independent_oracle(kink):
    a = np.array([1.0, 2.0, 3.0, 4.0])
    v = np.array([0.0, 1.0, 0.5, -0.25])
    beta = 0.05
    if kink:
        y0 = np.array([2.0, 2.0, -0.5, 4.0])
        target = 1.0
    else:
        y0 = np.array([0.5, 0.25, -0.5, -0.5])
        target = 1.0
    y, h, log = rib._constrain(
        y0[None, :], v[None, :], a, np.array([target]), np.array([beta])
    )
    y, h, backward = y[0], h[0], log["H_backward"][0]
    expected_y = _enumerated_projection(y0, a, target)
    np.testing.assert_allclose(y, expected_y, atol=1e-15)
    assert y[2] == h[2] == backward[2] == 0
    assert a @ h == pytest.approx(beta)
    assert a @ backward == pytest.approx(beta)
    assert log["secant_status"][0].tolist() == [1, 1]
    np.testing.assert_allclose(
        log["secant_steps"][0, :, 1], log["secant_steps"][0, :, 0] / 10
    )

    d = max(np.linalg.norm(v), abs(beta) / np.linalg.norm(a))
    for step in (1e-4, 1e-5):
        plus = _enumerated_projection(
            y0 + step * (v / d), a, target + step * (beta / d)
        )
        minus = _enumerated_projection(
            y0 - step * (v / d), a, target - step * (beta / d)
        )
        assert np.linalg.norm((plus - y) / step - h / d) <= 1e-7 * max(
            1, np.linalg.norm(h / d)
        )
        assert np.linalg.norm((y - minus) / step - backward / d) <= 1e-7 * max(
            1, np.linalg.norm(backward / d)
        )
    if kink:
        assert log["slack_sign"][0].tolist() == [1, 0, -1, 0]
        assert h[1] > 0 == backward[1]
        assert h[3] == 0 > backward[3]
        assert np.linalg.norm((plus - minus) / (2 * step) - h / d) > 0.1
    else:
        np.testing.assert_array_equal(h, backward)


def test_one_ulp_on_both_sides_of_a_nonzero_projection_tie():
    base = np.array([2.0, 2.0, -0.5, 4.0])
    left, right = base.copy(), base.copy()
    left[1] = np.nextafter(base[1], -np.inf)
    right[1] = np.nextafter(base[1], np.inf)
    y0 = np.stack((base, left, right, right))
    y, _, log = rib._constrain(
        y0,
        np.tile([0.0, -1.0, 0.5, -0.25], (4, 1)),
        np.arange(1.0, 5.0),
        np.ones(4),
        np.full(4, 0.05),
    )
    np.testing.assert_array_equal(
        log["slack_sign"],
        [[1, 0, -1, 0], [1, -1, -1, 0], [1, 1, -1, -1], [1, 1, -1, -1]],
    )
    assert y[1, 1] == 0 < y[2, 1]
    np.testing.assert_array_equal(
        log["secant_status"], [[1, 1], [1, 1], [1, 1], [0, 0]]
    )
    assert log["secant_steps"][2, 0, 0] < 1e-15


def test_inventory_domain_restricts_secant_steps():
    _, _, log = rib._constrain(
        np.array([[1.0]]),
        np.array([[0.0]]),
        np.array([1.0]),
        np.array([1e-6]),
        np.array([-1.0]),
    )
    np.testing.assert_allclose(log["secant_steps"][0], [[2.5e-7, 2.5e-8], [1e-4, 1e-5]])


def test_exact_slack_and_secant_step_below_the_binary64_range():
    y0 = np.array([[1.0, np.nextafter(0.0, 1.0)]])
    mass = np.array([1.0, 2.0])
    _, h, log = rib._constrain(
        y0, np.array([[0.0, -1.0]]), mass, np.array([1.0]), np.array([0.0])
    )
    assert log["slack"][0, 1] == 0
    assert log["slack_sign"][0, 1] == 1
    assert h[0, 1] < 0
    assert log["secant_status"][0, 0] == 1
    assert log["secant_steps"][0, 0, 0] == 0
    assert log["secant_steps_log2"][0, 0, 0] == -1076


def test_missing_beta_and_mass_preserving_wrong_tangent_fail_different_checks():
    y0, v = np.array([[0.5, 0.25, -0.5]]), np.array([[0.0, 1.0, 0.5]])
    mass, beta = np.array([1.0, 2.0, 3.0]), np.array([0.05])
    _, omitted, log_without = rib._constrain(
        y0, v, mass, np.array([1.0]), np.array([0.0])
    )
    with pytest.raises(ValueError, match="tangent inventory residual"):
        rib._tangent_residuals(
            v[0],
            mass,
            beta[0],
            log_without["slack_sign"][0],
            log_without["lambda_forward"][0],
            omitted[0],
        )
    _, tangent, log = rib._constrain(y0, v, mass, np.array([1.0]), beta)
    wrong = tangent[0] + np.array([0.125, -0.0625, 0.0])
    assert mass @ wrong == pytest.approx(beta[0])
    with pytest.raises(ValueError, match="tangent KKT residual"):
        rib._tangent_residuals(
            v[0], mass, beta[0], log["slack_sign"][0], log["lambda_forward"][0], wrong
        )


def test_actual_affine_path_retains_negatives_and_constrained_path_keeps_zero_f():
    y = np.array([[0.1, 0.0], [0.3, 0.0]])
    rate = np.array([[0.0, 0.0], [0.125, -0.25]])
    center, vectors = np.array([1.0, 0.0]), np.full((1, 2), 1 / np.sqrt(2))
    data = dict(Y=y, fresh_rhs=rate, species_Z_A=np.array([[0, 1], [1, 2]]))
    reference = pca_direction(y, rate, dict(mean=center, components=vectors), 1)
    affine, log = rib.direction(data, center, vectors, constrained=False)
    for key in ("z", "Yhat", "u", "H"):
        np.testing.assert_array_equal(getattr(affine, key), getattr(reference, key))
    assert (affine.Yhat[:, 1] < 0).all()
    np.testing.assert_array_equal(log["outward_mask"], [[False, False], [False, True]])
    constrained, log = rib.direction(data, center, vectors, constrained=True)
    np.testing.assert_array_equal(constrained.Yhat, y)
    np.testing.assert_array_equal(log["beta"], [0.0, -0.375])
    np.testing.assert_array_equal(constrained.H, [[0.0, 0.0], [-0.375, 0.0]])
    assert abs(log["projection_mass_residual"]).max() == 0


def test_exact_zero_tangent_secant_skip_and_inadmissible_inventory():
    y0, tangent, mass = np.array([[1.0, 0.0]]), np.zeros((1, 2)), np.ones(2)
    _, h, log = rib._constrain(y0, tangent, mass, np.array([1.0]), np.array([0.0]))
    assert not h.any()
    np.testing.assert_array_equal(log["secant_status"], [[2, 2]])
    for invalid in (0.0, -1.0, np.inf, np.nan):
        with pytest.raises(
            ValueError, match="nonpositive or nonfinite baryon inventory"
        ):
            rib._constrain(y0, tangent, mass, np.array([invalid]), np.array([0.0]))
