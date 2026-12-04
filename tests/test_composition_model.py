"""Public synthetic numerical controls for the D-046 composition experiment."""

import hashlib
import json
import math

import numpy as np
import pytest
import torch

from crucible import composition_model as cm


def inputs(rows=3):
    y = np.tile(np.linspace(1e-12, 2e-3, 160), (rows, 1))
    y[:, 0] = np.linspace(0, 1e-31, rows)
    za = np.column_stack((np.ones(160, dtype=np.int64), np.arange(1, 161)))
    return y, za


def test_protocol_constants_and_runtime():
    assert cm.FLOOR == 1e-30 and cm.EPOCHS == 300
    assert cm.SEEDS == ((20261203, 20261204), (20261205, 20261206))
    state = cm.configure_runtime()
    assert state["dtype"] == "float64" and state["device"] == "cpu"
    assert state["deterministic_algorithms"]
    assert torch.get_num_threads() == torch.get_num_interop_threads() == 1


@pytest.mark.parametrize(
    "change",
    ["float32", "negative", "nan", "width", "empty", "zeroB", "badZA", "fractionalZA"],
)
def test_reference_guards(change):
    y, za = inputs()
    if change == "float32":
        y = y.astype(np.float32)
    elif change == "negative":
        y[0, 0] = -1
    elif change == "nan":
        y[0, 0] = np.nan
    elif change == "width":
        y = y[:, :-1]
    elif change == "empty":
        y = y[:0]
    elif change == "zeroB":
        y[0] = 0
    elif change == "badZA":
        za[0] = [2, 1]
    else:
        za = za.astype(np.float64)
        za[0] = [0.5, 1]
    with pytest.raises(ValueError):
        cm.validate_inputs(y, za)


def test_transform_floor_signed_zeros_and_constants():
    y, za = inputs(5)
    y[:, 0] = [-0.0, 0.0, 0.5e-30, 1e-30, 2e-30]
    fitted = cm.fit_statistics(y, za)
    assert np.signbit(y[0, 0])
    expected = np.log(np.maximum(y, cm.FLOOR))
    np.testing.assert_array_equal(fitted["floor_mean"], expected.mean(axis=0))
    np.testing.assert_array_equal(
        fitted["floor_scale"], np.maximum(expected.std(axis=0), 1)
    )
    assert expected[0, 0] == expected[1, 0] == expected[2, 0] == expected[3, 0]
    np.testing.assert_allclose(fitted["intercept"], np.log(y.mean(axis=0) + cm.EPSILON))
    np.testing.assert_array_equal(fitted["train_min"], y.min(axis=0))
    np.testing.assert_array_equal(fitted["train_max"], y.max(axis=0))


def test_losses_and_autodiff_match_independent_analytic_control():
    # A nonuniform case exercises component and inventory normalizations separately.
    y, za = inputs(2)
    u = torch.full((2, 160), math.log(3e-4), dtype=torch.float64, requires_grad=True)
    y_t, za_t = torch.from_numpy(y), torch.tensor(za, dtype=torch.float64)
    scale = torch.linspace(1, 2, 160, dtype=torch.float64)
    norms = torch.tensor([0.2, 2.0, 0.1], dtype=torch.float64)
    terms = cm.loss_terms(u, y_t, za_t, scale, norms)
    p = np.exp(u.detach().numpy())
    e, a, z = p - y, za[:, 1], za[:, 0]
    h = np.log1p(p / cm.EPSILON)
    g = np.log1p(y / cm.EPSILON)
    expected = {
        "Llog": np.mean(((h - g) / scale.numpy()) ** 2),
        "LX": np.mean(((a * e) / 0.2) ** 2),
        "LB": np.mean(((e @ a) / 2) ** 2),
        "LQ": np.mean(((e @ z) / 0.1) ** 2),
    }
    for name in expected:
        assert terms[name].item() == pytest.approx(expected[name], rel=2e-15)
    total = terms["Llog"] + terms["LX"] + terms["LB"] + terms["LQ"]
    total.backward()
    n, width = y.shape
    derivative = 2 * (h - g) / scale.numpy() ** 2 * (p / (p + cm.EPSILON)) / (n * width)
    derivative += 2 * a**2 * e * p / 0.2**2 / (n * width)
    derivative += 2 * (e @ a)[:, None] * a * p / 2**2 / n
    derivative += 2 * (e @ z)[:, None] * z * p / 0.1**2 / n
    np.testing.assert_allclose(u.grad.numpy(), derivative, rtol=2e-14, atol=1e-18)


def test_stable_log_kernel_underflow_and_overflowing_ratio():
    u = torch.tensor(
        [700.0, -746.0, -710.0, -80.0], dtype=torch.float64, requires_grad=True
    )
    h = cm.predicted_log(u)
    h.sum().backward()
    assert torch.isfinite(h).all() and torch.isfinite(u.grad).all()
    assert h[0].item() == pytest.approx(700 - math.log(cm.EPSILON))
    assert u.grad[0].item() == 1
    assert u.grad[1].item() > 0 and torch.exp(u[1]).item() == 0
    assert 0 < torch.exp(u[2]).item() < np.finfo(np.float64).tiny
    assert 0 < torch.exp(u[3]).item() < cm.FLOOR
    assert np.float32(cm.FLOOR) > np.finfo(np.float32).tiny
    assert np.float32(np.nextafter(0.0, 1.0)) == 0
    assert float(np.maximum(np.float32(0), np.float32(cm.FLOOR))) > 0


@pytest.mark.parametrize("layer,width", [(0, 160), (1, 160), (3, 16), (4, 16)])
def test_affine_overflow_cannot_be_hidden_by_tanh(layer, width):
    model = cm.CompositionAutoencoder(1)
    with torch.no_grad():
        for parameter in model.parameters():
            parameter.zero_()
        if layer in (0, 3):
            model.layers[layer].weight.fill_(1)
            x = torch.full((1, width), 1e308, dtype=torch.float64)
        else:
            model.layers[layer - 1].bias.fill_(1)
            model.layers[layer].weight.fill_(1e308)
            x = torch.ones((1, width), dtype=torch.float64)
    with pytest.raises(ValueError, match="affine"):
        (model.encode if width == 160 else model.decode)(x)


def test_paired_initialization_and_separate_seed_pairs():
    a, b, c = (cm.CompositionAutoencoder(i) for i in (1, 1, 2))
    assert all(
        torch.equal(x, y) for x, y in zip(a.parameters(), b.parameters(), strict=True)
    )
    assert any(
        not torch.equal(x, y)
        for x, y in zip(a.parameters(), c.parameters(), strict=True)
    )
    assert all(
        p.dtype == torch.float64 and p.device.type == "cpu" for p in a.parameters()
    )


def test_fixed_epoch_fit_train_only_statistics_pairing_and_no_fit_evaluation(
    monkeypatch,
):
    monkeypatch.setattr(cm, "EPOCHS", 2)
    y, za = inputs(257)
    traces = []
    arrays_a, summary_a = cm.fit(y, za, "A", 1, record_epoch=traces.append)
    traces_b = []
    arrays_b, summary_b = cm.fit(y, za, "B", 1, record_epoch=traces_b.append)
    assert summary_a["epochs"] == summary_a["selected_epoch"] == 2
    assert summary_a["initial_sha256"] == summary_b["initial_sha256"]
    assert [v["order_sha256"] for v in traces] == [v["order_sha256"] for v in traces_b]
    generator = torch.Generator(device="cpu").manual_seed(cm.SEEDS[0][1])
    for item in traces:
        order = torch.randperm(len(y), generator=generator).numpy()
        assert item["order_sha256"] == hashlib.sha256(order.tobytes()).hexdigest()
        assert item["counters"]["row_visits"] == len(y)
        assert item["counters"]["component_evaluations"] == y.size
    assert summary_a["training_counters"]["row_visits"] == 514
    assert summary_a["training_counters"]["optimizer_steps"] == 4
    for name in ("floor_mean", "floor_scale", "train_min", "train_max", "normalizers"):
        np.testing.assert_array_equal(arrays_a[name], arrays_b[name])
    heldout = y[:2].copy() * 4
    before = {k: v.copy() for k, v in arrays_a.items()}
    monkeypatch.setattr(
        cm, "fit", lambda *a, **kw: pytest.fail("evaluation called fit")
    )
    monkeypatch.setattr(
        torch.optim, "Adam", lambda *a, **kw: pytest.fail("evaluation built optimizer")
    )
    result = cm.evaluate(heldout, za, "A", arrays_a)
    assert result["latent"].shape == (2, 16)
    for name in ("latent", "u", "yhat"):
        assert result[name].dtype == np.float64 and np.isfinite(result[name]).all()
    assert set(result["terminal_terms"]) == {"Llog", "LX", "LB", "LQ"}
    assert len(result["timing"]["transform_encode_samples"]) == 3
    assert len(result["timing"]["decode_exp_samples"]) == 3
    for name in arrays_a:
        np.testing.assert_array_equal(arrays_a[name], before[name])
    json.dumps(
        [traces, summary_a, result["counters"], result["terminal_terms"]],
        allow_nan=False,
    )


@pytest.fixture
def artifact(monkeypatch):
    monkeypatch.setattr(cm, "EPOCHS", 1)
    y, za = inputs()
    return cm.fit(y, za, "D", 1, record_epoch=lambda item: None)[0]


@pytest.mark.parametrize(
    "change",
    [
        "extra",
        "missing",
        "shape",
        "dtype",
        "nan",
        "scale",
        "bounds",
        "normalizer",
        "intercept",
    ],
)
def test_artifact_independent_validation_rejects_mutations(artifact, change):
    arrays = {k: v.copy() for k, v in artifact.items()}
    if change == "extra":
        arrays["extra"] = np.zeros(1)
    elif change == "missing":
        arrays.pop("train_min")
    elif change == "shape":
        arrays["layers.0.weight"] = np.zeros((1, 1))
    elif change == "dtype":
        arrays["train_min"] = arrays["train_min"].astype(np.float32)
    elif change == "nan":
        arrays["layers.0.weight"][0, 0] = np.nan
    elif change == "scale":
        arrays["floor_scale"][0] = 0
    elif change == "bounds":
        arrays["train_min"][0] = arrays["train_max"][0] + 1
    elif change == "normalizer":
        arrays["normalizers"][0] = 0
    else:
        arrays["intercept"][0] = 1000
    with pytest.raises(ValueError, match="artifact"):
        cm.validate_artifact(arrays)


def test_decoder_exp_overflow_and_all_zero_inventory_rejected(artifact):
    y, za = inputs()
    for value, message in [(1000.0, "exp"), (-1000.0, "inventory")]:
        arrays = {k: v.copy() for k, v in artifact.items()}
        for name in arrays:
            if name.startswith("layers."):
                arrays[name].fill(0)
        arrays["layers.5.bias"].fill(value)
        with pytest.raises(ValueError, match=message):
            cm.evaluate(y, za, "A", arrays)


def test_invalid_arm_seed_and_overflow_statistics():
    y, za = inputs()
    for arm, seed in [("E", 1), ("A", 0), ("A", True), ("A", 3)]:
        with pytest.raises(ValueError):
            cm.fit(y, za, arm, seed, record_epoch=lambda row: None)
    y.fill(1e200)
    with pytest.raises(ValueError, match="nonfinite"):
        cm.fit_statistics(y, za)


def test_full_epoch_cap_and_repeated_fit_match_without_selection():
    y, za = inputs(2)
    traces_a, traces_b = [], []
    a, first = cm.fit(y, za, "D", 2, record_epoch=traces_a.append)
    b, second = cm.fit(y, za, "D", 2, record_epoch=traces_b.append)
    assert len(traces_a) == len(traces_b) == 300
    assert [item["epoch"] for item in traces_a] == list(range(1, 301))
    assert traces_a == traces_b
    assert first["selected_epoch"] == second["selected_epoch"] == 300
    assert first["reason"] == "fixed_epoch_cap"
    assert first["training_counters"]["optimizer_steps"] == 300
    for name in a:
        np.testing.assert_array_equal(a[name], b[name])


def test_public_kernel_loss_overflow_rejected():
    y, za = inputs(1)
    u = torch.full((1, 160), 400.0, dtype=torch.float64)
    # The exp itself is representable; the physical residual square is not.
    assert torch.isfinite(torch.exp(u)).all()
    with pytest.raises(ValueError, match="loss term"):
        cm.loss_terms(
            u,
            torch.from_numpy(y),
            torch.tensor(za, dtype=torch.float64),
            torch.ones(160, dtype=torch.float64),
            torch.ones(3, dtype=torch.float64),
        )


def test_terminal_underflow_counters_retain_positive_outputs_and_reference_loss(
    artifact,
):
    y, za = inputs(2)
    arrays = {k: v.copy() for k, v in artifact.items()}
    for name in arrays:
        if name.startswith("layers."):
            arrays[name].fill(0)
    # Keep ordinary components to give the decoded row a valid positive B.
    coordinates = np.array([-746.0, -710.0, -80.0])
    arrays["layers.5.bias"][:3] = coordinates - arrays["intercept"][:3]
    result = cm.evaluate(y, za, "D", arrays)
    counts = result["counters"]
    assert counts["underflow_components"] == counts["underflow_rows"] == 2
    assert counts["positive_reference_lost"] == 1
    assert counts["positive_subnormal_components"] == 2
    assert counts["positive_subfloor_components"] == 4
    assert counts["minimum_u"] == -746
    assert (result["yhat"][:, 0] == 0).all()
    assert (result["yhat"][:, 1:3] > 0).all()


@pytest.mark.parametrize("mutation", ["gradient", "parameter", "optimizer"])
def test_training_update_guards(monkeypatch, mutation):
    monkeypatch.setattr(cm, "EPOCHS", 1)
    y, za = inputs(2)
    original_init = cm.CompositionAutoencoder.__init__
    original_step = torch.optim.Adam.step

    def init_with_bad_gradient(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        next(self.parameters()).register_hook(lambda g: torch.full_like(g, math.inf))

    def bad_step(self, *args, **kwargs):
        answer = original_step(self, *args, **kwargs)
        if mutation == "parameter":
            with torch.no_grad():
                self.param_groups[0]["params"][0].fill_(math.inf)
        else:
            next(iter(self.state.values()))["exp_avg"].fill_(math.inf)
        return answer

    if mutation == "gradient":
        monkeypatch.setattr(
            cm.CompositionAutoencoder, "__init__", init_with_bad_gradient
        )
    else:
        monkeypatch.setattr(torch.optim.Adam, "step", bad_step)
    with pytest.raises(ValueError, match=mutation) as caught:
        cm.fit(y, za, "D", 1, record_epoch=lambda item: None)
    evidence = caught.value.evidence
    assert evidence["epoch"] == 1 and evidence["batch_start"] == 0
    assert evidence["training_counters"]["row_visits"] == 2
    assert evidence["training_counters"]["optimizer_steps"] == (
        0 if mutation == "gradient" else 1
    )


def test_online_objective_is_left_to_right_active_terms(monkeypatch):
    monkeypatch.setattr(cm, "EPOCHS", 1)
    y, za = inputs(257)
    for arm, active in cm.ACTIVE.items():
        trace = []
        _, summary = cm.fit(y, za, arm, 1, record_epoch=trace.append)
        assert set(trace[0]["losses"]) == {"objective", *active}
        expected = trace[0]["losses"]["Llog"]
        for term in active[1:]:
            expected += trace[0]["losses"][term]
        # Averaging each batch term and the batch sum can differ by rounding.
        assert trace[0]["losses"]["objective"] == pytest.approx(expected, rel=1e-15)
        assert summary["training_counters"]["optimizer_steps"] == 2


def test_log_only_training_does_not_compute_inactive_physical_squares(monkeypatch):
    monkeypatch.setattr(cm, "EPOCHS", 1)
    y, za = inputs(1)
    original_init = cm.CompositionAutoencoder.__init__

    def large_finite_decoder(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        with torch.no_grad():
            self.layers[5].weight.zero_()
            self.layers[5].bias.fill_(400)

    monkeypatch.setattr(cm.CompositionAutoencoder, "__init__", large_finite_decoder)
    arrays, _ = cm.fit(y, za, "A", 1, record_epoch=lambda item: None)
    # Terminal evaluation reports all four losses, so the physical square fails.
    with pytest.raises(ValueError, match="loss term"):
        cm.evaluate(y, za, "A", arrays)


def test_batch_row_weighting_and_every_row_visit(monkeypatch):
    monkeypatch.setattr(cm, "EPOCHS", 1)
    y, za = inputs(257)
    original_terms = cm.loss_terms
    observed, seen, trace = [], [], []

    def capture(u, batch, *args, **kwargs):
        terms = original_terms(u, batch, *args, **kwargs)
        observed.append(
            (len(batch), {name: value.item() for name, value in terms.items()})
        )
        seen.extend(batch[:, 0].numpy().tolist())
        return terms

    monkeypatch.setattr(cm, "loss_terms", capture)
    arrays, _ = cm.fit(y, za, "D", 1, record_epoch=trace.append)
    assert [n for n, _ in observed] == [256, 1]
    np.testing.assert_array_equal(np.sort(seen), y[:, 0])
    for term in cm.TERMS:
        expected = sum(n * values[term] for n, values in observed) / len(y)
        assert trace[0]["losses"][term] == expected
    observed.clear()
    result = cm.evaluate(y, za, "A", arrays)
    assert [n for n, _ in observed] == [256, 1]
    for term in cm.TERMS:
        assert result["terminal_terms"][term] == sum(
            n * values[term] for n, values in observed
        ) / len(y)


@pytest.mark.parametrize("field", ["floor_mean", "log_mean", "floor_std", "log_std"])
def test_artifact_transform_domains_follow_training_envelope(artifact, field):
    arrays = {k: v.copy() for k, v in artifact.items()}
    arrays[field][0] = 1e20
    if field.endswith("_std"):
        arrays[field.removesuffix("_std") + "_scale"][0] = 1e20
    with pytest.raises(ValueError, match="artifact"):
        cm.validate_artifact(arrays)


def test_restored_common_statistics_are_copied_without_refitting(artifact, monkeypatch):
    y, za = inputs()
    monkeypatch.setattr(
        cm, "fit_statistics", lambda *args: pytest.fail("refit shared statistics")
    )
    arrays, summary = cm.fit(
        y, za, "B", 1, record_epoch=lambda item: None, shared_statistics=artifact
    )
    assert summary["shared_statistics_restored"] is True
    for name in artifact:
        if not name.startswith("layers."):
            np.testing.assert_array_equal(arrays[name], artifact[name])
            assert not np.shares_memory(arrays[name], artifact[name])


def test_decoded_invalid_inventory_preserves_counts_and_training_context(
    artifact, monkeypatch
):
    y, za = inputs(2)
    arrays = {k: v.copy() for k, v in artifact.items()}
    for name in arrays:
        if name.startswith("layers."):
            arrays[name].fill(0)
    arrays["layers.5.bias"].fill(-1000)
    with pytest.raises(ValueError, match="inventory") as terminal:
        cm.evaluate(y, za, "A", arrays)
    assert terminal.value.evidence["decoded_inventory"] == {
        "rows": 2,
        "invalid_B": 2,
        "nonfinite_Q": 0,
        "undefined_Ye": 2,
        "out_of_range_Ye": 0,
    }
    original_init = cm.CompositionAutoencoder.__init__

    def zero_decoder(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        with torch.no_grad():
            self.layers[5].weight.zero_()
            self.layers[5].bias.fill_(-1000)

    monkeypatch.setattr(cm.CompositionAutoencoder, "__init__", zero_decoder)
    with pytest.raises(ValueError, match="inventory") as training:
        cm.fit(y, za, "D", 1, record_epoch=lambda item: None)
    assert (
        training.value.evidence["decoded_inventory"]
        == terminal.value.evidence["decoded_inventory"]
    )
    assert training.value.evidence["epoch"] == 1
    assert training.value.evidence["batch_start"] == 0
