"""Public oracles for entry-weighted low-rank reconstruction."""

import numpy as np
import pytest

from crucible import pca_reconstruction as pca
from crucible import weighted_log_pca as weighted


def test_abundance_cutoff_and_weighted_encoder():
    cutoff = weighted.THRESHOLD
    near = np.array([[np.nextafter(cutoff, 0), cutoff, np.nextafter(cutoff, np.inf)]])
    np.testing.assert_array_equal(
        weighted.abundance_weights(near), [[1.0, 100.0, 100.0]]
    )
    centered = np.array([[1.0, 3.0], [1.0, 3.0], [1.0, 3.0]])
    weights = np.array([[100.0, 1.0], [1.0, 1.0], [100.0, 100.0]])
    basis = np.full((1, 2), 1.0 / np.sqrt(2))
    decoded = weighted.weighted_projection(centered, weights, basis) @ basis
    np.testing.assert_allclose(decoded.T, [[103 / 101, 2, 2]] * 2, atol=1e-14)
    for row, w in zip(centered, weights, strict=True):
        root = np.sqrt(w)
        oracle = np.linalg.lstsq(root[:, None] * basis.T, root * row, rcond=None)[0]
        np.testing.assert_allclose(
            weighted.weighted_projection(row[None, :], w[None, :], basis)[0], oracle
        )
    np.testing.assert_allclose(
        weighted.weighted_projection(centered, weights, np.eye(2)), centered
    )
    changed = centered.copy()
    changed[0] *= 10
    changed_projection = weighted.weighted_projection(changed, weights, basis) @ basis
    np.testing.assert_array_equal(changed_projection[1:], decoded[1:])


def test_independent_subspace_weights_and_monotone_trace():
    centered = np.array([[7.0, 0], [-7.0, 0], [0, 2.0], [0, -2.0]])
    # The weighted optimum uses the second axis even though ordinary PCA uses
    # the first. Start tilted so the exact iteration is not at a stationary point.
    initial = np.array([[0.8, 0.6]])
    weights = np.tile([1.0, 100.0], (len(centered), 1))
    basis, trace = weighted.fit_subspace(centered, weights, initial)
    assert len(trace["objective"]) <= weighted.MAX_SWEEPS + 1
    assert np.max(np.diff(trace["objective"])) <= 1e-12
    assert 98 / 404 <= trace["final_projection"] < trace["objective"][0]
    assert abs(basis[0, 1]) > initial[0, 1]
    uniform, _ = weighted.fit_subspace(centered, np.ones_like(weights), initial)
    np.testing.assert_allclose(
        uniform.T @ uniform, [[1.0, 0.0], [0.0, 0.0]], atol=1e-14
    )


def test_rank_storage_reload_and_distinct_validation(monkeypatch, tmp_path):
    rng = np.random.default_rng(47)
    y = np.exp(rng.uniform(-20, -1, size=(20, 8)))
    u = np.log(y + 1e-10)
    ordinary = pca.fit_coordinate_pca(u[:16])
    train = u[:16] - ordinary["mean"]
    primary = tmp_path / "primary"
    primary.mkdir()
    rank = 3
    w = weighted.abundance_weights(y)
    basis, record = weighted.save_or_reload_rank(
        train, w[:16], ordinary["components"], rank, primary, None
    )
    assert (primary / "fit-start.json").is_file()

    def unexpected_fit(*_args, **_kwargs):
        pytest.fail("reload fitted another weighted subspace")

    monkeypatch.setattr(weighted, "fit_subspace", unexpected_fit)
    reload = tmp_path / "reload"
    reload.mkdir()
    restored, reloaded = weighted.save_or_reload_rank(
        train, w[:16], ordinary["components"], rank, reload, (record, primary)
    )
    assert not (reload / "fit-start.json").exists()
    assert reloaded["basis_array"] == record["basis_array"]
    np.testing.assert_array_equal(restored, basis)
    heldout = u[16:] - ordinary["mean"]
    p1 = weighted.weighted_projection(heldout, w[16:], basis)
    p2 = weighted.weighted_projection(heldout, w[16:], restored)
    np.testing.assert_array_equal(p1, p2)
    (primary / "basis.npz").write_bytes(b"invalid")
    with pytest.raises(ValueError, match="weighted basis file identity"):
        weighted.save_or_reload_rank(
            train, w[:16], ordinary["components"], rank, reload, (record, primary)
        )


def test_public_receipt_keeps_only_scalar_optimization_summary():
    private = dict(
        status="PASS",
        mode="primary",
        environment={},
        fit_starts=1,
        seconds_loading=0.01,
        seconds_mapping=0.01,
        seconds_total=0.1,
        peak_rss_bytes=1024,
        ranks={
            "16": dict(
                basis_file={},
                basis_array="digest",
                basis_seconds=0.1,
                verified={},
                seconds={},
                trace=dict(
                    objective=[3.0, 2.5, 1.5], final_projection=1.4, status="SWEEP_CAP"
                ),
                local_input="private fixture path",
            )
        },
    )
    summary = weighted.public_receipt(private)["ranks"]["16"]
    assert set(summary) == {
        "basis_file",
        "basis_array",
        "basis_seconds",
        "verified",
        "seconds",
        "optimization",
    }
    trace = private["ranks"]["16"]["trace"]
    assert trace["objective"] == [3.0, 2.5, 1.5]
    assert summary["optimization"] == dict(
        initial_weighted_mse=3.0,
        terminal_weighted_mse=1.5,
        projected_weighted_mse=1.4,
        sweeps=2,
        status="SWEEP_CAP",
        trace_sha256=pca.digest(pca.json_bytes(trace)),
    )
