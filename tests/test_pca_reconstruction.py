"""Independent public algebra fixtures; no private benchmark access."""

import copy
import json
import os
import subprocess
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from crucible import pca_reconstruction as p


def six_rows():
    return np.array(
        [[7, 4, 4], [1, 4, 4], [4, 6, 4], [4, 2, 4], [4, 4, 5], [4, 4, 3]], dtype=float
    )


def metadata(y):
    n, m = y.shape
    return dict(
        Y=y,
        particle0=np.arange(n),
        group=np.arange(n),
        category=np.array(["synthetic"] * n),
        T9=np.ones(n),
        rho=np.ones(n),
        species_Z_A=np.column_stack((np.zeros(m, dtype=int), np.arange(1, m + 1))),
    )


def test_center_spectrum_subspace_and_inverse():
    y = six_rows()
    b = p.fit_pca(y)
    np.testing.assert_array_equal(b["mean"], [4, 4, 4])
    np.testing.assert_allclose(b["singular_values"], np.sqrt([18, 8, 2]))
    np.testing.assert_allclose(
        b["components"][:2].T @ b["components"][:2], np.diag([1, 1, 0]), atol=1e-14
    )
    expected = y.copy()
    expected[:, 2] = 4
    np.testing.assert_allclose(p.decode(p.encode(y, b, 2), b, 2), expected)
    np.testing.assert_allclose(np.mean((expected - y) ** 2), 1 / 9)
    np.testing.assert_array_equal(p.decode(p.encode(y, b, 0), b, 0), np.full_like(y, 4))
    assert np.mean((y - 4) ** 2) == pytest.approx(14 / 9)
    np.testing.assert_allclose(p.decode(p.encode(y, b, 3), b, 3), y, atol=1e-14)


def test_rank_one_and_constant_heldout_departure():
    b = p.fit_pca(np.array([[1.0, 1.0], [3.0, 3.0]]))
    np.testing.assert_allclose(b["singular_values"], [2, 0], atol=1e-14)
    np.testing.assert_allclose(
        b["components"][:1].T @ b["components"][:1], np.full((2, 2), 0.5)
    )
    train = np.array([[5.0, 2, 5], [1, 2, 5], [3, 3, 5], [3, 1, 5]])
    b = p.fit_pca(train)
    np.testing.assert_array_equal(b["constant_mask"], [False, False, True])
    heldout = np.array([[4.0, 2, 7]])
    np.testing.assert_allclose(p.decode(p.encode(heldout, b, 2), b, 2), [[4, 2, 5]])
    np.testing.assert_allclose(p.decode(p.encode(heldout, b, 3), b, 3), heldout)


def test_all_constant_variance_and_no_division():
    b = p.fit_pca(np.tile([1.0, 0, 2], (4, 1)))
    np.testing.assert_array_equal(b["singular_values"], 0)
    report = p.spectrum_report(b)
    assert report["recommended_rank"] == 0
    assert report["variance_status"] == "ZERO_TRAINING_VARIANCE"
    assert all(v is None for v in report["explained_variance"].values())


def test_training_only_with_heldout_mutation():
    train, heldout = six_rows(), np.array([[1.0, 2, 3]])
    initial = p.fit_pca(train)
    heldout[:] = 1e20
    after = p.fit_pca(train)
    for key in initial:
        np.testing.assert_array_equal(initial[key], after[key])
    assert not np.shares_memory(initial["mean"], train)


def test_negative_decode_and_invalid_inventory_are_preserved():
    train = np.array([[1.25, 0.5], [0.75, 1.5]])
    b = p.fit_pca(train)
    y = np.array([[10.0, 0]])
    reconstructed = p.decode(p.encode(y, b, 1), b, 1)
    np.testing.assert_allclose(reconstructed, [[3.2, -3.4]])
    report = p.constraint_errors(y, reconstructed, np.array([[0, 1], [1, 2]]))
    assert report["invalid_B"] == report["invalid_Ye"] == 1
    assert report["negative_components"] == 1


def test_weighted_oracle_is_history_first_not_row_grouped():
    e = np.tile(np.array([1.0, -3, 5, 7])[:, None], (1, 2))
    r = p.weighted_errors(e, np.array([10, 10, 20, 30]), np.array([0, 0, 0, 1]))
    for name, mse, bias, mae in (
        ("pooled", 21, 2.5, 4),
        ("equal_history", 79 / 3, 11 / 3, 14 / 3),
        ("equal_group", 32, 4.5, 21 / 4),
    ):
        assert r[name] == pytest.approx(
            dict(mse=mse, rms=np.sqrt(mse), bias=bias, mae=mae)
        )
    q = p.quantiles(np.array([1.0, 3, 5, 7]))["quantiles"]
    assert list(q.values()) == pytest.approx([4, 6.4, 6.94, 7])
    empty = p.weighted_errors(np.empty((0, 2)), np.array([]), np.array([]))
    assert empty["pooled"] is None and empty["status"] == "EMPTY_POPULATION"


def test_native_inventory_compares_each_input_and_keeps_out_of_range_ye():
    y = np.tile([2.0, 1], (3, 1))
    yhat = np.array([[1.0, 2], [2, -1], [3, -1]])
    r = p.constraint_errors(y, yhat, np.array([[0, 1], [1, 2]]))
    assert r["B"]["bias"] == pytest.approx(-2)
    assert r["B_relative"]["bias"] == pytest.approx(-0.5)
    assert r["Q"]["bias"] == pytest.approx(-1)
    assert r["Ye"]["bias"] == pytest.approx((0.15 - 1.25) / 2)
    assert r["Ye"]["count"] == 2
    assert r["invalid_B"] == r["invalid_Ye"] == r["out_of_range_Ye"] == 1
    assert r["negative_components"] == r["negative_states"] == 2
    assert r["large_negative_components"] == 2
    assert r["minimum"] == -1


def test_reporting_bins_floor_and_stratum_denominators():
    y = np.array([[0.0, 5e-13, 1e-12, 1e-6]])
    d = metadata(y)
    r = p.reconstruction_metrics(d, y + 1e-12, y[0], y[0])
    assert [v["error"]["count"] for v in r["abundance_bins"].values()] == [1] * 4
    assert r["floored_relative"]["at_or_below_floor"] == 3
    assert r["floored_relative"]["rms"] == pytest.approx(np.sqrt((3 + 1e-12) / 4))
    assert r["strata"]["envelope_outside"]["rows"] == 0
    assert r["strata"]["envelope_outside"]["pooled"] is None
    np.testing.assert_array_equal(y, [[0.0, 5e-13, 1e-12, 1e-6]])


@pytest.mark.parametrize(
    "bad",
    [
        np.empty((0, 2)),
        np.ones(3),
        np.array([[np.nan]]),
        np.array([[np.inf]]),
        np.array([[-1.0]]),
        np.zeros((2, 2)),
        np.ones((2, 3)),
        np.ones((2, 2), dtype=np.float32),
    ],
)
def test_fit_rejects_invalid_input(bad):
    with pytest.raises(ValueError):
        p.fit_pca(bad)


def test_invalid_rank_latent_and_feature_dimensions():
    b = p.fit_pca(six_rows())
    for k in (-1, 4, True, 1.5):
        with pytest.raises(ValueError, match="rank"):
            p.encode(six_rows(), b, k)
    with pytest.raises(ValueError, match="species dimension"):
        p.encode(np.ones((2, 2)), b, 1)
    with pytest.raises(ValueError, match="latent"):
        p.decode(np.array([[np.nan]]), b, 1)
    with pytest.raises(ValueError, match="latent"):
        p.decode(np.ones((1, 2)), b, 1)


def test_sign_and_retained_degenerate_rotation_equivalence():
    y = np.array([[6.0, 4, 4], [2, 4, 4], [4, 6, 4], [4, 2, 4], [4, 4, 5], [4, 4, 3]])
    b = p.fit_pca(y)
    rotated = copy.deepcopy(b)
    theta = 0.731
    rotation = np.array(
        [[np.cos(theta), -np.sin(theta)], [np.sin(theta), np.cos(theta)]]
    )
    rotated["components"][:2] = rotation @ b["components"][:2]
    p.compare_bases(b, rotated)
    np.testing.assert_allclose(
        p.decode(p.encode(y, rotated, 2), rotated, 2),
        p.decode(p.encode(y, b, 2), b, 2),
        atol=1e-14,
    )
    rotated["components"] *= -1
    p.compare_bases(b, rotated)


def test_cut_degeneracy_cannot_pass_from_spectrum_alone():
    b = p.fit_pca(six_rows())
    b["singular_values"] = np.sqrt([18.0, 8, 8])
    other = copy.deepcopy(b)
    other["components"][[1, 2]] = other["components"][[2, 1]]
    with pytest.raises(ValueError, match="projector"):
        p.compare_bases(b, other)


def test_save_reload_identity_order_and_corruption(tmp_path):
    b = p.fit_pca(six_rows())
    contract = dict(species=["a", "b", "c"], train="synthetic")
    p.save_basis(tmp_path, b, contract)
    loaded = p.load_basis(tmp_path, contract)
    for k in b:
        assert b[k].dtype == loaded[k].dtype and b[k].tobytes() == loaded[k].tobytes()
    with pytest.raises(ValueError, match="contract"):
        p.load_basis(tmp_path, dict(species=["b", "a", "c"], train="synthetic"))
    with pytest.raises(FileExistsError):
        p.save_basis(tmp_path, b, contract)
    path = tmp_path / "basis.npz"
    path.write_bytes(path.read_bytes() + b"tamper")
    with pytest.raises(ValueError, match="identity"):
        p.load_basis(tmp_path, contract)


def test_reload_is_fresh_process_without_svd(tmp_path):
    b = p.fit_pca(six_rows())
    p.save_basis(tmp_path, b, {"synthetic": True})
    code = """
import json,sys
import numpy as np
from crucible import pca_reconstruction as p
p.svd=lambda *a,**kw: (_ for _ in ()).throw(AssertionError("reload fitted PCA"))
b=p.load_basis(sys.argv[1], {"synthetic": True})
print(json.dumps(p.decode(p.encode(np.array([[7.,4,4]]),b,3),b,3).tolist()))
"""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    result = subprocess.run(
        [sys.executable, "-B", "-c", code, str(tmp_path)],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    np.testing.assert_allclose(json.loads(result.stdout), [[7, 4, 4]])


def test_object_archive_not_accepted_by_lazy_npz_access(tmp_path):
    b = p.fit_pca(six_rows())
    p.save_basis(tmp_path, b, {})
    payload = tmp_path / "basis.npz"
    np.savez(payload, **{**b, "mean": np.array([object()] * 3)})
    manifest = json.loads((tmp_path / "basis.json").read_text())
    manifest["payload"] = p.file_binding(payload)
    (tmp_path / "basis.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="Object arrays"):
        p.load_basis(tmp_path, {})


def test_all_declared_ranks_and_reload_comparison_on_public_fixture(tmp_path):
    train = np.ones((160, 160))
    train[:, 0] = np.linspace(1, 2, 160)
    validation = train[:2].copy()
    validation[:, -1] += 0.125  # constant in train, departure at held-out full rank
    data = {"train": metadata(train), "validation": metadata(validation)}
    basis = p.fit_pca(train)
    a, b = tmp_path / "first", tmp_path / "reload"
    a.mkdir()
    b.mkdir()
    reports, costs = p.evaluate(data, basis, a)
    p.evaluate(data, basis, b)
    assert set(reports["validation"]) == set(map(str, p.RANKS))
    assert reports["validation"]["160"]["maximum"] < 1e-12
    assert reports["validation"]["160"]["constant_feature_departures"] == 2
    assert len(costs["train"]["2"]["repeated_encode_decode"]) == 3
    result = p.compare_results(a, b, data)
    assert result["metric_differences"] == []
    np.testing.assert_array_equal(
        list(result["max_reconstruction_errors"]["train"].values()), 0
    )
    with np.load(a / "validation-rank160.npz", allow_pickle=False) as arrays:
        assert arrays["state_rms"].shape == arrays["state_max"].shape == (2,)


def test_environment_retry_loads_pinned_basis_without_refitting(tmp_path, monkeypatch):
    b = p.fit_pca(six_rows())
    p.save_basis(tmp_path, b, {})
    failure = dict(
        exception="CalledProcessError", fit_invocations=1, message="sysctl blocked"
    )
    p.write_json(tmp_path / "failure.json", failure)
    sha = p.file_binding(tmp_path / "failure.json")["sha256"]
    monkeypatch.setattr(p, "svd", lambda *a, **kw: pytest.fail("retry must not fit"))
    loaded = p.load_failed_basis(tmp_path, {}, sha)
    assert all(p.array_hash(loaded[k]) == p.array_hash(b[k]) for k in b)
    with pytest.raises(ValueError, match="failed-attempt identity"):
        p.load_failed_basis(tmp_path, {}, "0" * 64)
    p.write_json(tmp_path / "result.json", {"status": "PASS"})
    with pytest.raises(ValueError, match="not a failed attempt"):
        p.load_failed_basis(tmp_path, {}, sha)


def test_mass_fraction_rms_reports_unequal_state_errors():
    y = np.ones((3, 2))
    yhat = np.array([[1.0, 1.0], [3.0, 1.0], [1.0, -1.0]])
    za = np.array([[1, 1], [1, 2]])
    constraints = p.constraint_errors(y, yhat, za)
    assert constraints["A_weighted_rms"] == pytest.approx(np.sqrt(20 / 6))
    state_rms = constraints["A_weighted_state_rms"]
    assert state_rms["count"] == 3 and state_rms["status"] == "OK"
    assert state_rms["quantiles"] == pytest.approx(
        dict(
            p50=np.sqrt(2), p90=1.8 * np.sqrt(2), p99=1.98 * np.sqrt(2), max=np.sqrt(8)
        )
    )


def test_persistence_timing_includes_report_json(tmp_path, monkeypatch):
    y = np.array([[1.0, 2.0], [2.0, 1.0]])
    basis = p.fit_pca(y)
    data = {role: metadata(y) for role in p.ROLES}
    monkeypatch.setattr(p, "RANKS", (0,))
    now = 0.0
    save_json = p.write_json

    def timed_write(path, report):
        nonlocal now
        save_json(path, report)
        now += 2.0

    monkeypatch.setattr(p, "time", SimpleNamespace(perf_counter=lambda: now))
    monkeypatch.setattr(p, "write_json", timed_write)
    _, costs = p.evaluate(data, basis, tmp_path)
    for role in p.ROLES:
        assert (tmp_path / f"{role}-rank0.json").is_file()
        assert costs[role]["0"]["persistence"] == 2.0
        assert costs[role]["0"]["reporting"] == 0.0


@pytest.mark.parametrize("mode", ["reproduction", "reload", "leakage"])
@pytest.mark.parametrize("reference", [None, ""])
def test_comparison_requires_reference_before_any_run_work(
    tmp_path, monkeypatch, mode, reference
):
    monkeypatch.setattr(
        p, "load_benchmark", lambda *a, **kw: pytest.fail("accessed data")
    )
    monkeypatch.setattr(p, "fit_pca", lambda *a, **kw: pytest.fail("fit a basis"))
    output = tmp_path / "attempt"
    args = SimpleNamespace(
        mode=mode,
        reference=reference,
        output=output,
        source="synthetic",
        retry_failure_sha256=None,
    )
    with pytest.raises(ValueError, match="reference directory required"):
        p.run(args)
    assert not output.exists()
