"""Public synthetic tests for the proposed Phase 3B composition map."""

import hashlib
import importlib
import os
import subprocess
import sys

import numpy as np
import pytest
import torch


def test_train_log_statistics_and_inverse_boundary():
    ae = importlib.import_module("crucible.ae_reconstruction")
    eps = 1e-10
    train = np.array([[0.0, eps], [3 * eps, eps]])
    fitted = ae.fit_transform(train)
    np.testing.assert_allclose(fitted["mean"], [np.log(2), np.log(2)], atol=1e-15)
    np.testing.assert_allclose(fitted["std"], [np.log(2), 0.0], atol=1e-15)
    np.testing.assert_array_equal(fitted["scale"], [1.0, 1.0])
    np.testing.assert_allclose(
        ae.transform(train, fitted), [[-np.log(2), 0], [np.log(2), 0]]
    )
    decoded = ae.inverse_transform(np.array([[-2 * np.log(2), 0.0]]), fitted)
    np.testing.assert_allclose(decoded, [[-eps / 2, eps]], atol=1e-25)
    with pytest.raises(ValueError, match="nonfinite"):
        ae.inverse_transform(np.array([[1000.0, 0.0]]), fitted)


def test_heldout_values_do_not_change_fit_and_bad_inputs_are_rejected():
    ae = importlib.import_module("crucible.ae_reconstruction")
    train = np.array([[0.0, 1e-10], [1e-9, 2e-10]])
    heldout = np.array([[1e-7, 1e-3]])
    a = ae.fit_transform(train)
    ae.transform(heldout, a)
    heldout[:] = 1e10
    b = ae.fit_transform(train)
    for key in a:
        np.testing.assert_array_equal(a[key], b[key])
    for bad in (np.array([[-1.0, 2.0]]), np.array([[np.nan, 1.0]]), np.ones(2)):
        with pytest.raises(ValueError):
            ae.transform(bad, a)


def test_network_reproducible_nonlinear_path_and_unbounded_output():
    ae = importlib.import_module("crucible.ae_reconstruction")
    first = ae.Autoencoder()
    second = ae.Autoencoder()
    for left, right in zip(first.parameters(), second.parameters(), strict=True):
        assert left.dtype == torch.float64
        assert torch.equal(left, right)
    with torch.no_grad():
        for p in first.parameters():
            p.zero_()
        for layer in first.layers:
            layer.weight[0, 0] = 1.0
        first.layers[-1].bias[0] = 5.0
    x = torch.zeros((1, 160), dtype=torch.float64)
    x[0, 0] = 1.0
    z = first.encode(x)
    assert z.shape == (1, 16)
    assert z[0, 0].item() == pytest.approx(np.tanh(np.tanh(1.0)))
    out = first.decode(z)
    assert out.shape == (1, 160)
    assert out[0, 0].item() == pytest.approx(5 + np.tanh(np.tanh(z[0, 0].item())))
    assert out[0, 0].item() > 1
    with pytest.raises(ValueError):
        first.encode(torch.full((1, 160), float("nan"), dtype=torch.float64))
    with pytest.raises(ValueError):
        first.decode(torch.zeros((1, 15), dtype=torch.float64))


@pytest.mark.parametrize("block,width,layer", [("encode", 160, 0), ("decode", 16, 3)])
def test_nonfinite_hidden_affine_output_is_rejected_before_tanh(block, width, layer):
    ae = importlib.import_module("crucible.ae_reconstruction")
    model = ae.Autoencoder()
    with torch.no_grad():
        for parameter in model.parameters():
            parameter.zero_()
        model.layers[layer].weight.fill_(1.0)
    values = torch.full((1, width), 1e308, dtype=torch.float64)
    assert not torch.isfinite(model.layers[layer](values)).all()
    with pytest.raises(ValueError, match="nonfinite"):
        getattr(model, block)(values)


@pytest.mark.parametrize(
    "block,width,prior,target", [("encode", 160, 0, 1), ("decode", 16, 3, 4)]
)
def test_nonfinite_second_affine_output_is_rejected_before_tanh(
    block, width, prior, target
):
    ae = importlib.import_module("crucible.ae_reconstruction")
    model = ae.Autoencoder()
    with torch.no_grad():
        for parameter in model.parameters():
            parameter.zero_()
        model.layers[prior].bias.fill_(1.0)
        model.layers[target].weight.fill_(1e308)
    values = torch.ones((1, width), dtype=torch.float64)
    with pytest.raises(ValueError, match="nonfinite"):
        getattr(model, block)(values)


def test_finite_forward_and_gradients_match_original_operation_order():
    ae = importlib.import_module("crucible.ae_reconstruction")
    model = ae.Autoencoder()
    x = torch.linspace(-2, 2, 320, dtype=torch.float64).reshape(2, 160)
    guarded = model(x)
    z = model.layers[2](torch.tanh(model.layers[1](torch.tanh(model.layers[0](x)))))
    original = model.layers[5](
        torch.tanh(model.layers[4](torch.tanh(model.layers[3](z))))
    )
    assert torch.equal(guarded, original)
    first = torch.autograd.grad(guarded.square().mean(), tuple(model.parameters()))
    second = torch.autograd.grad(original.square().mean(), tuple(model.parameters()))
    assert all(torch.equal(a, b) for a, b in zip(first, second, strict=True))


def test_selection_tracks_small_improvements_but_patience_uses_significant_reference():
    ae = importlib.import_module("crucible.ae_reconstruction")
    tracker = ae.Selection()
    assert not tracker.observe(1, 1.0)
    for epoch in range(2, 31):
        assert not tracker.observe(epoch, 1.0 - epoch * 1e-9)
    assert tracker.observe(31, 1.0 - 31e-9)
    assert tracker.best_epoch == 31
    assert tracker.reference == 1.0
    assert tracker.patience == 30
    tracker = ae.Selection()
    tracker.observe(1, 1.0)
    tracker.observe(2, 0.999998)
    assert tracker.reference == 0.999998 and tracker.patience == 0
    tracker.observe(3, 0.999998)
    assert tracker.best_epoch == 2 and tracker.patience == 1


def test_synthetic_fit_repeats_selected_checkpoint():
    ae = importlib.import_module("crucible.ae_reconstruction")
    train = np.tile(np.linspace(-1.0, 1.0, 160), (3, 1))
    validation = np.tile(np.linspace(-0.8, 0.8, 160), (2, 1))
    captured = []
    timing = {}
    model_a, trace_a, state_a = ae.fit_model(
        train, validation, epoch_callback=captured.append, timing=timing
    )
    model_b, trace_b, state_b = ae.fit_model(train, validation)
    assert trace_a == trace_b == captured and state_a == state_b
    assert timing["optimization"] > 0 and timing["validation"] > 0
    assert 1 <= state_a["best_epoch"] <= state_a["epochs"] <= 300
    for a, b in zip(model_a.parameters(), model_b.parameters(), strict=True):
        assert torch.equal(a, b)


def test_epoch_uses_every_training_row_including_short_last_batch(monkeypatch):
    ae = importlib.import_module("crucible.ae_reconstruction")
    train = np.zeros((257, 160), dtype=np.float64)
    train[:, 0] = np.arange(257) / 256
    validation = np.zeros((2, 160), dtype=np.float64)
    seen = []
    original = ae.Autoencoder.forward

    def observe(self, x):
        if len(seen) < 2:
            seen.append(x[:, 0].detach().numpy().copy())
        return original(self, x)

    monkeypatch.setattr(ae.Autoencoder, "forward", observe)
    ae.fit_model(train, validation)
    assert [len(batch) for batch in seen] == [256, 1]
    np.testing.assert_array_equal(np.sort(np.concatenate(seen)), train[:, 0])


def test_numeric_artifact_reload_contract_and_corruption(tmp_path):
    ae = importlib.import_module("crucible.ae_reconstruction")
    fitted = ae.fit_transform(np.ones((2, 160), dtype=np.float64) * 1e-10)
    model = ae.Autoencoder()
    contract = {"species": ["a", "b"]}
    ae.save_artifact(tmp_path, model, fitted, contract)
    loaded, loaded_fitted = ae.load_artifact(tmp_path, contract)
    for key in fitted:
        np.testing.assert_array_equal(fitted[key], loaded_fitted[key])
    for a, b in zip(model.parameters(), loaded.parameters(), strict=True):
        assert torch.equal(a, b)
    script = (
        "import sys,hashlib,torch; from crucible.ae_reconstruction import load_artifact; "
        "m,t=load_artifact(sys.argv[1], {'species':['a','b']}); "
        "x=torch.zeros((1,160),dtype=torch.float64); "
        "print(hashlib.sha256(m(x).detach().numpy().tobytes()).hexdigest())"
    )
    result = subprocess.run(
        [sys.executable, "-c", script, str(tmp_path)],
        check=True,
        text=True,
        capture_output=True,
        env=os.environ.copy(),
    )
    with torch.inference_mode():
        prediction = model(torch.zeros((1, 160), dtype=torch.float64)).numpy().tobytes()
    assert result.stdout.strip() == hashlib.sha256(prediction).hexdigest()
    with pytest.raises(ValueError, match="contract"):
        ae.load_artifact(tmp_path, {"species": ["b", "a"]})
    with (tmp_path / "representation.npz").open("ab") as stream:
        stream.write(b"changed")
    with pytest.raises(ValueError, match="payload"):
        ae.load_artifact(tmp_path, contract)


def test_projection_reports_physical_effects_without_changing_raw():
    ae = importlib.import_module("crucible.ae_reconstruction")
    y = np.array([[1.0, 1.0], [1.0, 1.0]])
    raw = np.array([[1.0, -1.0], [1.0, 1.0]])
    data = dict(
        Y=y,
        particle0=np.array([1, 2]),
        group=np.array([1, 2]),
        category=np.array(["synthetic", "synthetic"]),
        T9=np.ones(2),
        rho=np.ones(2),
        species_Z_A=np.array([[0, 1], [1, 2]]),
    )
    result, projected = ae.evaluate_reconstruction(
        data, raw, y.min(axis=0), y.max(axis=0)
    )
    np.testing.assert_array_equal(raw, [[1.0, -1.0], [1.0, 1.0]])
    np.testing.assert_array_equal(projected, [[1.0, 0.0], [1.0, 1.0]])
    assert result["raw"]["constraints"]["negative_components"] == 1
    assert result["projected"]["constraints"]["negative_components"] == 0
    assert result["projection_effect"]["changed_components"] == 1
    assert result["projection_effect"]["delta_B"]["absolute"]["quantiles"]["max"] == 2.0
    assert result["projection_effect"]["delta_Q"]["absolute"]["quantiles"]["max"] == 1.0


def test_reproduction_rejects_large_reconstruction_and_nonboundary_sign_change():
    ae = importlib.import_module("crucible.ae_reconstruction")
    source = np.array([[0.0, 1.0]])
    reference = np.array([[-1e-13, 1.0]])
    near = np.array([[1e-13, 1.0]])
    details = ae.compare_reconstructions(reference, near, source, "reload")
    assert details["changed_negative_components"] == 1
    with pytest.raises(ValueError, match="reconstruction"):
        ae.compare_reconstructions(reference, np.array([[0.0, 1.01]]), source, "reload")
    with pytest.raises(ValueError, match="sign"):
        ae.compare_reconstructions(
            np.array([[-2e-12, 1.0]]), np.array([[2e-12, 1.0]]), source, "reproduction"
        )


def test_contract_rejects_wrong_overlay_binding():
    ae = importlib.import_module("crucible.ae_reconstruction")
    # A public fabricated contract can test refusal without opening private files.
    contract = {"shared": {"overlay_sha256": "wrong"}, "roles": {}}
    with pytest.raises(ValueError, match="binding"):
        ae.check_contract(contract)


def test_report_comparison_requires_counts_and_metric_tolerance():
    ae = importlib.import_module("crucible.ae_reconstruction")
    reference = {"pooled": {"rms": 1.0, "count": 2}, "negative_components": 1}
    candidate = {"pooled": {"rms": 1.0 + 1e-10, "count": 2}, "negative_components": 1}
    ae.compare_reports(reference, candidate, boundary_signs=False)
    candidate["pooled"]["count"] = 3
    with pytest.raises(ValueError, match="report"):
        ae.compare_reports(reference, candidate, boundary_signs=False)
    candidate["pooled"]["count"] = 2
    candidate["negative_components"] = 0
    with pytest.raises(ValueError, match="report"):
        ae.compare_reports(reference, candidate, boundary_signs=False)
    ae.compare_reports(reference, candidate, boundary_signs=True)
