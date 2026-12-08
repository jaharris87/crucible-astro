"""Public-only tests of the transformed PCA boundary and reload checks."""

from pathlib import Path

import numpy as np
import pytest

from crucible import pca_transforms as transformed


def test_forward_inverse_domains_and_floor_collisions():
    y = np.array([[0.0, 1e-34, 1e-30, 1e-19, 0.25]])
    a = np.array([1, 4, 13, 16, 56])
    x = transformed.forward(y, a, "mass_fraction")
    np.testing.assert_array_equal(x, [[0, 4e-34, 13e-30, 16e-19, 14]])
    np.testing.assert_allclose(transformed.inverse(x, a, "mass_fraction"), y, atol=0)
    offset = transformed.forward(y, a, "offset_log")
    assert offset[0, 0] == np.log(1e-10)
    restored = transformed.inverse(offset, a, "offset_log")
    assert restored[0, 0] == 0
    assert restored[0, 3] == pytest.approx(1e-19, rel=2e-6, abs=0)
    assert restored[0, 4] == pytest.approx(0.25)
    assert transformed.inverse(np.array([[np.log(1e-11)]]), a[:1], "offset_log")[
        0, 0
    ] == pytest.approx(-9e-11, rel=1e-13, abs=0)
    assert transformed.inverse(np.array([[np.log(1e300)]]), a[:1], "offset_log")[
        0, 0
    ] == pytest.approx(1e300)
    floored = transformed.forward(y, a, "floor_log")
    np.testing.assert_array_equal(floored[0, :3], np.full(3, np.log(1e-30)))
    np.testing.assert_allclose(
        transformed.inverse(floored, a, "floor_log"),
        np.maximum(y, 1e-30),
        atol=0,
    )
    decoded = transformed.inverse(np.array([[-90.0, -720.0]]), a[:2], "floor_log")
    assert 0 < decoded[0, 0] < 1e-30
    assert 0 < decoded[0, 1] < np.finfo(np.float64).tiny
    with pytest.raises(ValueError, match="underflowed to zero"):
        transformed.inverse(np.array([[-800.0]]), a[:1], "floor_log")
    with pytest.raises(FloatingPointError, match="overflow"):
        transformed.inverse(np.array([[740.0]]), a[:1], "floor_log")
    with pytest.raises(ValueError, match="negative input Y"):
        transformed.forward(np.array([[-1.0, 2.0]]), a[:2], "offset_log")
    with pytest.raises(ValueError, match="mass numbers"):
        transformed.forward(y, np.zeros(5, dtype=int), "mass_fraction")


def snapshot(y, start):
    n, m = y.shape
    ids = np.arange(start, start + n)
    return dict(
        Y=y,
        species_Z_A=np.column_stack((np.ones(m, dtype=int), np.arange(1, m + 1))),
        particle0=ids,
        group=ids,
        category=np.array(["synthetic"] * n),
        T9=np.ones(n),
        rho=np.ones(n),
    )


@pytest.mark.parametrize("arm", transformed.ARMS)
def test_reload_does_not_fit_and_rejects_corruption(arm, tmp_path, monkeypatch):
    rng = np.random.default_rng(454)
    train = snapshot(rng.uniform(0.001, 0.02, size=(44, 36)), 100)
    validation = snapshot(rng.uniform(0.001, 0.02, size=(5, 36)), 200)
    data = dict(train=train, validation=validation)
    primary = tmp_path / "primary"
    record, public = transformed.run_arm(data, arm, primary)
    assert set(public["validation"]["16"]["abundance_bins"]) == {
        "zero",
        "tiny",
        "small",
        "large",
    }
    assert "by_history" not in public["validation"]["16"]
    assert "by_group" not in public["validation"]["16"]
    assert (primary / "fit-start.json").is_file()

    changed = dict(data, validation=snapshot(validation["Y"] * 2, 200))
    repeat, _ = transformed.run_arm(changed, arm, tmp_path / "changed")
    assert record["basis_arrays"] == repeat["basis_arrays"]
    assert record["verified"]["validation"] != repeat["verified"]["validation"]

    def unexpected_fit(*_args, **_kwargs):
        pytest.fail("reload fitted another basis")

    monkeypatch.setattr(transformed.pca, "fit_coordinate_pca", unexpected_fit)
    reload = tmp_path / "reload"
    loaded, reloaded_public = transformed.run_arm(
        data, arm, reload, reference=primary, expected=record
    )
    assert not (reload / "fit-start.json").exists()
    assert loaded["verified"] == record["verified"]
    assert reloaded_public == public

    (primary / "validation-16.json").write_text("{}")
    with pytest.raises(ValueError, match="retained report identity"):
        transformed.run_arm(
            data, arm, tmp_path / "bad-report", reference=primary, expected=record
        )
    (primary / "basis.npz").write_bytes(b"invalid")
    with pytest.raises(ValueError, match="basis file identity"):
        transformed.run_arm(
            data, arm, tmp_path / "bad-basis", reference=primary, expected=record
        )


def test_inputs_load_only_approved_roles_and_require_frozen_bindings(monkeypatch):
    calls = []

    def loader(name, version, *, use, split, config):
        calls.append((name, version, use, split, config))
        return split

    def contract(data):
        assert data == dict(train="train", validation="validation")
        return dict(roles={"train": "exact"}, shared={"species": "exact"})

    monkeypatch.setattr(transformed.benchmark, "load_benchmark", loader)
    monkeypatch.setattr(transformed.pca, "data_contract", contract)
    access = Path("public-fixture.json")
    transformed.resolve_inputs(
        access, dict(roles={"train": "exact"}, shared={"species": "exact"})
    )
    assert [c[2:] for c in calls] == [
        ("state_training", "train", access),
        ("state_training", "validation", access),
    ]
    with pytest.raises(ValueError, match="differ from frozen 3A"):
        transformed.resolve_inputs(
            access, dict(roles={"train": "wrong"}, shared={"species": "exact"})
        )
