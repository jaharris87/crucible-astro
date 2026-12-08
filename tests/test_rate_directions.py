"""Public controls exercise the same derivative and measurement paths as D-049."""

import copy
import json
import math
import runpy
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import torch

from crucible import ae_reconstruction as ae
from crucible import pca_reconstruction as pca
from crucible import rate_direction_campaign as campaign
from crucible import rate_direction_metrics as metrics
from crucible import rate_directions as runner

ORACLE = runpy.run_path(
    str(
        Path(__file__).resolve().parents[1]
        / "experiments/rate_directions/synthetic_probe.py"
    )
)


def basis_at(center):
    width = len(center)
    return dict(
        mean=np.array(center),
        components=np.eye(width),
        singular_values=np.ones(width),
        constant_mask=np.zeros(width, bool),
        n_train=np.array(width),
    )


def ae_fixture():
    model = ae.Autoencoder().eval()
    rng = np.random.default_rng(309)
    mean = np.linspace(0.5, 4.0, 160)
    std = np.linspace(0.3, 3.0, 160)
    fitted = {"mean": mean, "std": std, "scale": np.maximum(std, 1)}
    y = ae.EPSILON * rng.uniform(0.1, 30, size=(1, 160))
    f = y * rng.uniform(-0.5, 0.5, size=y.shape)
    return y, f, model, fitted


def test_runner_pca_against_plane_and_independent_finite_differences():
    basis = basis_at([4.0, 3.0, 8.0])
    basis["components"] = np.array(
        [[1, 1, 0], [0, 0, np.sqrt(2)], [1, -1, 0]]
    ) / np.sqrt(2)
    state = np.array([[3.0, 1.0, 2.0]])
    rate = np.array([[3.0, -1.0, -2.0]])
    actual = runner.pca_direction(state, rate, basis, 2)
    np.testing.assert_allclose(actual.u, [[np.sqrt(2), -2]], rtol=1e-14)
    np.testing.assert_allclose(actual.H, [[1, 1, -2]], rtol=1e-14)
    pca.validate_basis(basis)
    metrics.pca_checks(rate, actual.H - rate, basis["components"][:2])
    for vector, expectation in (
        (np.array([[2.0, 2.0, 1.0]]), [[2, 2, 1]]),
        (np.array([[2.0, -2.0, 0.0]]), [[0, 0, 0]]),
        (np.zeros_like(rate), [[0, 0, 0]]),
    ):
        got = runner.pca_direction(state, vector, basis, 2)
        np.testing.assert_allclose(got.H, expectation, rtol=1e-14, atol=1e-15)
        if not vector.any():
            assert not got.H.any() and not got.u.any()
    ORACLE["centered_check"](lambda y: pca.encode(y, basis, 2), state, rate, actual.u)
    ORACLE["centered_check"](
        lambda y: pca.decode(pca.encode(y, basis, 2), basis, 2), state, rate, actual.H
    )


def test_runner_ae_against_independent_chain_rule_autodiff_and_finite_differences():
    y, f, model, fitted = ae_fixture()
    out = runner.ae_direction(y, f, model, fitted)
    mean, scale = map(torch.from_numpy, (fitted["mean"], fitted["scale"]))

    def physical_encode(y):
        return model.encode((torch.log1p(y / ae.EPSILON) - mean) / scale)

    def physical_decode(z):
        return ae.EPSILON * torch.expm1(model.decode(z) * scale + mean)

    y_t, f_t = map(torch.from_numpy, (y, f))
    z, auto_u = torch.autograd.functional.jvp(physical_encode, y_t, f_t)
    _, auto_h = torch.autograd.functional.jvp(physical_decode, z, auto_u)
    x = ae.transform(y, fitted)
    scale_n = fitted["scale"]
    analytic_u = ORACLE["affine_tanh_direction"](
        model.layers[:3], x, f / (ae.EPSILON + y) / scale_n
    )
    analytic_h = ORACLE["affine_tanh_direction"](
        model.layers[3:], z.numpy(), analytic_u
    )
    analytic_h *= (
        ae.EPSILON
        * scale_n
        * np.exp(model.decode(z).detach().numpy() * scale_n + fitted["mean"])
    )
    for label, actual, analytic, autodiff in (
        ("latent", out.u, analytic_u, auto_u),
        ("decoded", out.H, analytic_h, auto_h),
    ):
        ORACLE["check_close"](label + " analytic", actual, analytic, 1e-11)
        ORACLE["check_close"](label + " autodiff", actual, autodiff.numpy(), 1e-11)

    def encode(y):
        return model.encode(torch.from_numpy(ae.transform(y, fitted))).detach().numpy()

    def round_trip(y):
        xhat = model.decode(torch.from_numpy(encode(y))).detach().numpy()
        return ae.inverse_transform(xhat, fitted)

    ORACLE["centered_check"](encode, y, f, out.u)
    ORACLE["centered_check"](round_trip, y, f, out.H)
    np.testing.assert_array_equal(out.z, encode(y))
    np.testing.assert_array_equal(out.Yhat, round_trip(y))
    zero = runner.ae_direction(y, np.zeros_like(f), model, fitted)
    assert not zero.H.any() and not zero.u.any()
    zeros, inward = np.zeros_like(y), np.full_like(f, ae.EPSILON)
    boundary = runner.ae_direction(zeros, inward, model, fitted)
    outward = runner.ae_direction(zeros, -inward, model, fitted)
    np.testing.assert_array_equal(boundary.u, -outward.u)
    np.testing.assert_array_equal(boundary.H, -outward.H)
    for forward, expected in ((encode, boundary.u), (round_trip, boundary.H)):
        step = 1e-5
        estimate = (
            -3 * forward(zeros)
            + 4 * forward(zeros + step * inward)
            - forward(zeros + 2 * step * inward)
        ) / (2 * step)
        ORACLE["check_close"]("zero-boundary", estimate, expected, 1e-7)
    with pytest.raises(ValueError, match="negative|invalid"):
        encode(zeros - 1e-2 * inward)


def test_runner_keeps_finite_negative_raw_inverse():
    y, f, model, fitted = ae_fixture()
    fitted["mean"][:] = -2
    with torch.no_grad():
        model.layers[-1].weight.zero_()
        model.layers[-1].bias.zero_()
        model.layers[-1].weight[0, 0] = 0.1
    out = runner.ae_direction(y, f, model, fitted)
    assert (out.Yhat < 0).all()
    assert out.H[0, 0] != 0 and not out.H[0, 1:].any()


@pytest.mark.parametrize(
    "fault, expected",
    [
        ("affine", "nonfinite encoder affine 0"),
        ("jvp", "nonfinite encoder affine JVP 0"),
        ("inverse", "nonfinite physical inverse exponent"),
    ],
)
def test_runner_rejects_nonfinite_intermediates(fault, expected):
    y, f, model, fitted = ae_fixture()
    with torch.no_grad():
        if fault == "affine":
            model.layers[0].weight.fill_(1e308)
            y.fill(1.0)
        elif fault == "jvp":
            model.layers[0].weight.fill_(1e308)
            fitted["mean"][:] = 0
            y.fill(0.0)
            f.fill(1.0)
        else:
            model.layers[-1].bias.fill_(1e3)
    with pytest.raises(ValueError, match=expected):
        runner.ae_direction(y, f, model, fitted)


def test_scaled_rate_metrics_keep_subnormals_and_classify_overflow():
    tiny = np.nextafter(0.0, 1.0)
    f = np.array([[tiny, tiny], [tiny, 0], [0, 0], [1.0, 0.0]])
    h = np.array([[tiny, 0], [1e308, 0], [0, 0], [0, 0]])
    got = metrics.rate_measurements(f, h)
    np.testing.assert_allclose(got["L"][[0, 3]], [1 / np.sqrt(2), 1.0])
    assert np.isposinf(got["L"][1]) and np.isnan(got["L"][2])
    assert np.isnan(got["cosine"][3])
    assert got["gate_cosine"][3] == 0
    assert got["cosine"][0] == pytest.approx(1 / np.sqrt(2))
    dist = metrics.distribution(got["L"][got["nonzero"]])
    assert dist["status"] == "UNBOUNDED" and dist["quantiles"]["p90"] is None
    with pytest.raises(ValueError, match="zero target"):
        metrics.rate_measurements(np.zeros_like(h), h)


def test_history_first_rate_reduction_and_species_counters():
    f = np.array([[1.0], [1.0], [1.0], [1.0], [0.0]])
    h = np.array([[1.0], [1.0], [-1.0], [0.0], [0.0]])
    d = dict(
        fresh_rhs=f,
        particle0=np.array([1, 1, 2, 3, 3]),
        group=np.array([7, 7, 7, 8, 8]),
        T9=np.array([0.0, 1.0, 3.0, 5.0, 6.0]),
        rho=np.array([1.0, 1e6, 1e8, 1.0, 1.0]),
        metadata={"ordered_species": [{"id": "synthetic"}]},
    )
    report, detail = metrics.rate_report(
        d, h, metrics.rate_measurements(f, h), pca=False
    )
    assert report["pooled"]["native_rms"] == pytest.approx(1.0)
    assert report["pooled"]["equal_history_rms"] == pytest.approx(np.sqrt(4.5 / 3))
    assert report["pooled"]["equal_group_rms"] == pytest.approx(np.sqrt(1.25))
    assert report["pooled"]["M"]["value"] == 1
    assert report["pooled"]["cosine_ge_0_8"] == 2
    assert report["species"][0]["sign_reversal"] == 1
    assert report["species"][0]["nonzero_to_zero"] == 1
    assert detail["group"][8]["mean_L"]["value"] == 1
    assert detail["worst_identities"]["group_L"] == [7, 8]


def test_neighbor_uses_train_only_scale_constants_conditions_and_stable_ties():
    train_z = np.array([[0.0, 7], [0.0, 7], [1.0, 7], [2.0, 7]])
    val_z = np.array([[0.0, 7], [1.0, 8], [0.0, 7], [0.0, 7]])
    train = dict(
        group=np.array([1, 2, 3, 4]),
        particle0=np.array([11, 12, 13, 14]),
        T9=np.array([2.0, 2.0, 1.0, 0.0]),
        rho=np.full(4, 1e6),
        fresh_rhs=np.array([[1.0], [2.0], [1.0], [1.0]]),
    )
    val = dict(
        group=np.array([9, 9, 10, 10]),
        particle0=np.array([20, 21, 22, 23]),
        T9=np.array([2.0, 1.0, 0.0, 8.0]),
        rho=np.full(4, 1e6),
        fresh_rhs=np.array([[-1.0], [2.0], [0.0], [1.0]]),
    )
    out = runner.Direction(train_z, None, train["fresh_rhs"], None)
    other = runner.Direction(val_z, None, val["fresh_rhs"], None)
    stats, by_group, matches = metrics.neighbor_report(train, val, out, other)
    assert stats["matched"] == 1 and stats["matched_fraction"] == 0.25
    assert stats["latent"]["materially_different_fraction"] == 1
    assert stats["native"]["measures"]["disagreement"]["quantiles"]["max"] == 2
    assert (
        stats["unsupported_zero_temperature"]
        == stats["no_condition_support"]
        == stats["no_near_neighbor"]
        == 1
    )
    assert (
        stats["train_zero_temperature_references"] == 1 and by_group[10]["matched"] == 0
    )
    assert matches["reference"].tolist() == [0]
    val_z[0] += 30
    changed = metrics.find_neighbors(train, val, train_z, val_z)
    np.testing.assert_array_equal(changed["train_std"], matches["train_std"])
    np.testing.assert_allclose(matches["train_std"], train_z.std(axis=0), rtol=1e-15)
    assert not changed["query"].size


def test_neighbor_with_no_varying_latent_axes_and_zero_rates():
    train = dict(
        group=np.array([1]),
        particle0=np.array([11]),
        T9=np.array([1.0]),
        rho=np.array([1.0]),
        fresh_rhs=np.zeros((1, 1)),
    )
    val = {**train, "group": np.array([2]), "particle0": np.array([12])}
    direction = runner.Direction(np.array([[5.0]]), None, np.zeros((1, 1)), None)
    report, _, arrays = metrics.neighbor_report(train, val, direction, direction)
    assert arrays["distance"][0] == arrays["native_disagreement"][0] == 0
    assert report["native"]["undefined_angles"] == 1


def _synthetic_data():
    za = np.column_stack((np.arange(160), np.full(160, 161)))
    species = [
        {"id": f"public-{i}", "Z": int(z), "A": int(a)} for i, (z, a) in enumerate(za)
    ]
    data = {}
    for i, role in enumerate(campaign.ROLES):
        y = np.full((2, 160), 0.001)
        y[1, 1] += 0.0001
        f = np.full_like(y, 0.2)
        data[role] = dict(
            Y=y,
            fresh_rhs=f,
            time=np.array([1.0, 2.0]),
            T9=np.array([2.0, 3.0]),
            rho=np.array([1.0, 2.0]),
            species_Z_A=za,
            native_EOS_Ye=(y @ za[:, 0]) / (y @ za[:, 1]),
            particle0=np.array([0, 1]) + 2 * i,
            raw_ordinal=np.array([0, 0]),
            group=np.array([i, i]),
            category=np.array(["public", "public"]),
            record_id=np.array([f"{i}.0", f"{i}.1"]),
            source_packet=np.array(["synthetic", "synthetic"], dtype=object),
            physical_input_sha256=np.array(["p0", "p1"], dtype=object),
            source_input_sha256=np.array(["s0", "s1"], dtype=object),
            source_call_sequence=np.array([1, 2]) + 2 * i,
            metadata=dict(
                name="synthetic",
                version="public",
                use="rhs_training",
                split=role,
                ordered_species=species,
                units=campaign.UNITS,
                row_order="exact accepted membership list",
                qualification_scope={
                    "qualified_uses": ["state_training", "rhs_training"]
                },
                reference_identities={"synthetic": {}},
                overlay_sha256="synthetic",
                payload_sha256="synthetic",
                membership_sha256="synthetic",
                eligibility_sha256="synthetic",
            ),
        )
    return data


def test_sealed_role_refused_before_checked_loader(monkeypatch):
    def loader(*_, **kwargs):
        assert kwargs["split"] == "train" and kwargs["use"] == "rhs_training"
        return "checked"

    monkeypatch.setattr(campaign.benchmark, "load_benchmark", loader)
    with pytest.raises(ValueError, match="sealed"):
        campaign.load_role("test", None)
    assert campaign.load_role("train", None) == "checked"


def test_role_validation_detects_permuted_columns_and_record_joins(monkeypatch):
    data = _synthetic_data()
    monkeypatch.setattr(campaign.ae, "check_contract", lambda contract: None)
    view = copy.deepcopy(data)
    for d in view.values():
        d["metadata"]["use"] = "state_training"
    published = pca.data_contract(view)
    published.pop("species_Z_A_sha256")
    _, hashes = campaign.verify_inputs(data, published)
    reloaded = copy.deepcopy(data)
    for d in reloaded.values():
        d["source_packet"] = np.array(
            [key.encode().decode() for key in d["source_packet"]], dtype=object
        )
    assert (
        reloaded["train"]["source_packet"][0] is not data["train"]["source_packet"][0]
    )
    assert hashes == campaign.verify_inputs(reloaded, published)[1]
    permuted = copy.deepcopy(data)
    permuted["train"]["species_Z_A"] = data["train"]["species_Z_A"][::-1]
    with pytest.raises(ValueError, match="species columns"):
        campaign.verify_inputs(permuted, published)
    permuted = copy.deepcopy(data)
    permuted["train"]["record_id"] = data["train"]["record_id"][::-1]
    with pytest.raises(ValueError, match="exact 3A state/membership"):
        campaign.verify_inputs(permuted, published)
    permuted["train"]["record_id"][:] = "0.0"
    with pytest.raises(ValueError, match="duplicate record"):
        campaign.verify_inputs(permuted, published)


def _synthetic_case():
    data = _synthetic_data()
    basis = basis_at(np.zeros(160))
    _, _, model, fitted = ae_fixture()
    train_y = data["train"]["Y"]
    envelope = train_y.min(axis=0), train_y.max(axis=0)
    pca_public = {"ranks": {}}
    ae_public = {"results": {}}
    for role, d in data.items():
        y = d["Y"]
        pca_public["ranks"][role] = {
            str(rank): pca.reconstruction_metrics(
                d, pca.decode(pca.encode(y, basis, rank), basis, rank), *envelope
            )
            for rank in (16, 32)
        }
        with torch.inference_mode():
            original = ae.inverse_transform(
                model(torch.from_numpy(ae.transform(y, fitted))).numpy(), fitted
            )
        ae_public["results"][role] = {
            "raw": pca.reconstruction_metrics(d, original, *envelope)
        }
    return data, basis, model, fitted, pca_public, ae_public


def test_public_end_to_end_measurements_reconcile_and_repeat(tmp_path):
    args = _synthetic_case()
    ae_public = args[-1]
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    primary = campaign._evaluate(*args, first)
    recompute = campaign._evaluate(*args, second)
    assert primary == recompute
    report, hashes = primary
    assert set(report["maps"]) == {"PCA16", "PCA32", "AE16"}
    assert report["decision"]["recommendation"] == "NEITHER"
    assert not report["decision"]["validation"]["PCA32"]["rank16_eligible"]
    assert report["maps"]["PCA32"]["validation"]["snapshot"]["reconciled"]
    assert "H" in hashes["AE16"]["validation"]
    assert (first / "PCA16-neighbors-detail.json").exists()
    ae_public["results"]["train"]["raw"]["pooled"]["rms"] *= 2
    mismatch = tmp_path / "mismatch"
    mismatch.mkdir()
    with pytest.raises(ValueError, match="reconciliation failure"):
        campaign._evaluate(*args, mismatch)


def test_failed_primary_cannot_be_restarted_or_recomputed(tmp_path, monkeypatch):
    def fail(source, base):
        raise ValueError("synthetic environment failure")

    monkeypatch.setattr(campaign, "_environment", fail)
    root = tmp_path / "campaign"
    args = SimpleNamespace(
        campaign=root, role="primary", source="synthetic", base="synthetic"
    )
    with pytest.raises(ValueError, match="synthetic environment failure"):
        campaign.run(args)
    failure = json.loads((root / "primary" / "failure.json").read_text())
    assert failure["stage"] == "environment" and failure["fits"] == 0
    assert (root / "primary" / "attempt.json").is_file()
    with pytest.raises(FileExistsError):
        campaign.run(args)
    args.role = "recompute"
    with pytest.raises(FileNotFoundError):
        campaign.run(args)
    assert not (root / "recompute").exists()


def test_binary64_tails_and_signed_bias_extremes():
    tiny = np.nextafter(0.0, 1.0)
    repeated = metrics.distribution(np.array([tiny, tiny]))["quantiles"]
    assert repeated["p50"] == repeated["p90"] == tiny
    mixed = metrics.distribution(np.array([tiny, 2 * tiny]))["quantiles"]
    assert mixed["p50"] == 2 * tiny
    assert metrics._signed_mean(np.array([1e308, 1e-16, -1e308])) == 1e-16 / 3
    assert metrics._signed_mean(np.array([1e308, 1e308])) == 1e308
    f = np.array([[1.0], [tiny], [1.0]])
    h = np.array([[1e308], [1e-16], [-1e308]])
    data = dict(
        fresh_rhs=f,
        particle0=np.array([1, 1, 2]),
        group=np.array([3, 3, 3]),
        T9=np.ones(3),
        rho=np.ones(3),
        metadata={"ordered_species": [{"id": "synthetic"}]},
    )
    report, _ = metrics.rate_report(data, h, metrics.rate_measurements(f, h), pca=False)
    assert report["pooled"]["bias"] == report["species"][0]["bias"] == 1e-16 / 3


def test_runner_ae_preserves_smooth_derivative_at_rounded_tanh_saturation():
    model = ae.Autoencoder().eval()
    y = np.zeros((1, 160))
    f = np.zeros_like(y)
    f[0, 0] = ae.EPSILON
    fitted = {"mean": np.zeros(160), "std": np.ones(160), "scale": np.ones(160)}
    with torch.no_grad():
        for layer in model.layers:
            layer.weight.zero_()
            layer.bias.zero_()
            layer.weight[0, 0] = 1
        model.layers[0].bias[0] = 20
        model.layers[5].weight[0, 0] = 3e17
        model.layers[5].bias[0] = -model(torch.from_numpy(y))[0, 0]
    assert torch.tanh(torch.tensor(20.0, dtype=torch.float64)).item() == 1
    a1 = math.tanh(20)
    a3 = math.tanh(a1)
    a4 = math.tanh(a3)
    u = 1 / math.cosh(20) ** 2 / math.cosh(a1) ** 2
    actual = runner.ae_direction(y, f, model, fitted)
    assert actual.Yhat[0, 0] == 0
    np.testing.assert_allclose(actual.u[0, 0], u, rtol=1e-13)
    h = ae.EPSILON * 3e17 * u / math.cosh(a3) ** 2 / math.cosh(a4) ** 2
    np.testing.assert_allclose(actual.H[0, 0], h, rtol=1e-13)
    measured = metrics.rate_measurements(f, actual.H)
    assert measured["L"][0] < 0.5 and measured["cosine"][0] == 1


@pytest.mark.parametrize("changed", [False, True])
def test_recomputation_checks_persisted_rate_arrays(tmp_path, monkeypatch, changed):
    data, basis, model, fitted, pca_public, ae_public = _synthetic_case()
    basis["n_train"] = np.array(len(data["train"]["Y"]))
    pca_public["inputs"] = {}
    ae_public.update(input_contract={}, fit={"best_epoch": 292})
    published = {
        campaign.PCA_RESULTS_SHA256: pca_public,
        campaign.AE_RESULTS_SHA256: ae_public,
    }
    monkeypatch.setattr(campaign, "_environment", lambda *_: {"host": "public"})
    monkeypatch.setattr(
        campaign,
        "_checked_bytes",
        lambda path, digest: pca.json_bytes(published[digest]),
    )
    monkeypatch.setattr(campaign, "load_role", lambda role, access: data[role])
    monkeypatch.setattr(campaign, "verify_inputs", lambda *_: ({}, {}))
    monkeypatch.setattr(
        campaign,
        "_load_frozen",
        lambda path, bindings, *_: (
            basis if bindings is campaign.PCA_FILES else (model, fitted)
        ),
    )
    root = tmp_path / "campaign"
    args = SimpleNamespace(
        campaign=root,
        role="primary",
        source="synthetic",
        base="synthetic",
        access=None,
        pca=None,
        ae=None,
    )
    campaign.run(args)
    real_save = campaign._save_arrays

    def corrupt_after_save(path, arrays):
        verified = real_save(path, arrays)
        if changed and path.name == "train-original.npz":
            np.savez(
                path, **{**arrays, "fresh_rhs": np.zeros_like(arrays["fresh_rhs"])}
            )
        return verified

    monkeypatch.setattr(campaign, "_save_arrays", corrupt_after_save)
    with monkeypatch.context() as measured:
        measured.setattr(campaign.os, "getpid", lambda: -1)
        args.role = "recompute"
        if changed:
            with pytest.raises(
                ValueError, match="deterministic reports or array fingerprints differ"
            ):
                campaign.run(args)
        else:
            campaign.run(args)
    if changed:
        failure = json.loads((root / "recompute" / "failure.json").read_text())
        assert failure["stage"] == "same-host exact reproduction"
        assert not (root / "recompute" / "result.json").exists()
    else:
        result = json.loads((root / "recompute" / "result.json").read_text())
        assert result["status"] == "PASS"
