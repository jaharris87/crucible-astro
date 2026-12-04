"""Public tests of campaign guards and receipts, without private input."""

import importlib
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import torch

from crucible import ae_reconstruction as ae
from crucible import ae_summary
from crucible import pca_reconstruction as pca


def test_attempts_require_reference_and_never_overwrite(tmp_path):
    campaign = importlib.import_module("crucible.ae_campaign")
    root = tmp_path / "campaign"
    with pytest.raises(ValueError, match="primary"):
        campaign.begin_attempt(root, "reload", "abc")
    first = campaign.begin_attempt(root, "primary", "abc")
    assert json.loads((first / "attempt.json").read_text())["status"] == "STARTED"
    with pytest.raises((FileExistsError, ValueError)):
        campaign.begin_attempt(root, "primary", "abc")
    with pytest.raises(ValueError, match="primary"):
        campaign.begin_attempt(root, "reproduction", "abc")


def test_attempt_rejects_unignored_private_output_inside_checkout():
    campaign = importlib.import_module("crucible.ae_campaign")
    unsafe = Path.cwd() / "unignored-private-ae-test"
    with pytest.raises(ValueError, match="ignored"):
        campaign.begin_attempt(unsafe, "primary", "abc")
    assert not unsafe.exists()


def test_public_split_evaluation_keeps_raw_and_projected_reports(tmp_path):
    campaign = importlib.import_module("crucible.ae_campaign")
    y = np.ones((2, 160), dtype=np.float64) * 1e-10
    data = dict(
        Y=y,
        particle0=np.array([1, 2]),
        group=np.array([1, 2]),
        category=np.array(["public", "public"]),
        T9=np.ones(2),
        rho=np.ones(2),
        species_Z_A=np.tile(np.array([0, 1]), (160, 1)),
    )
    fitted = ae.fit_transform(y)
    report, costs = campaign.evaluate_split(
        data, ae.Autoencoder(), fitted, y.min(axis=0), y.max(axis=0), tmp_path, "train"
    )
    assert report["raw"]["rows"] == 2 and report["projected"]["rows"] == 2
    assert len(costs["repeat_encode_decode"]) == 3
    with np.load(tmp_path / "train.npz", allow_pickle=False) as saved:
        assert saved["Yhat"].shape == (2, 160)
        np.testing.assert_array_equal(saved["projected"], np.maximum(saved["Yhat"], 0))
    assert json.loads((tmp_path / "train.json").read_text()) == report


def test_wrong_source_fails_before_fit_and_preserves_receipt(tmp_path, monkeypatch):
    campaign = importlib.import_module("crucible.ae_campaign")
    for name in (
        "OPENBLAS_NUM_THREADS",
        "OMP_NUM_THREADS",
        "MKL_NUM_THREADS",
        "VECLIB_MAXIMUM_THREADS",
        "BLIS_NUM_THREADS",
    ):
        monkeypatch.setenv(name, "1")
    root = tmp_path / "campaign"
    args = SimpleNamespace(
        mode="primary",
        campaign=root,
        source="not-the-current-commit",
        protocol="experiments/ae_reconstruction/PROTOCOL.md",
        access="unused",
    )
    with pytest.raises(ValueError, match="source"):
        campaign.run(args)
    failure = json.loads((root / "primary" / "failure.json").read_text())
    assert failure["fit_invocations"] == 0 and failure["status"] == "FAILED"
    assert not (root / "primary" / "fit-started.json").exists()


def test_reference_verification_detects_corrupt_run(tmp_path):
    campaign = importlib.import_module("crucible.ae_campaign")
    contract = {"species": ["one", "two"]}
    pca.write_json(tmp_path / "contract.json", contract)
    required = {
        "contract.json",
        "attempt.json",
        "fit-started.json",
        "fit.json",
        "trace.jsonl",
        "representation.npz",
        "representation.json",
        "train.npz",
        "train.json",
        "validation.npz",
        "validation.json",
        "costs.json",
        "environment.json",
    }
    for name in required - {"contract.json"}:
        (tmp_path / name).write_text("public fixture")
    manifest = {name: pca.file_binding(tmp_path / name) for name in required}
    pca.write_json(tmp_path / "manifest.json", manifest)
    pca.write_json(
        tmp_path / "result.json",
        {
            "status": "PASS",
            "source": "abc",
            "protocol_sha256": ae.PROTOCOL_SHA256,
            "manifest": pca.file_binding(tmp_path / "manifest.json"),
        },
    )
    campaign.verify_reference(tmp_path, contract, "abc")
    (tmp_path / "contract.json").write_text("{}")
    with pytest.raises(ValueError, match="artifact"):
        campaign.verify_reference(tmp_path, contract, "abc")


def test_reference_verification_rejects_incomplete_manifest(tmp_path):
    campaign = importlib.import_module("crucible.ae_campaign")
    pca.write_json(tmp_path / "contract.json", {})
    pca.write_json(
        tmp_path / "manifest.json",
        {"contract.json": pca.file_binding(tmp_path / "contract.json")},
    )
    pca.write_json(
        tmp_path / "result.json",
        {
            "status": "PASS",
            "source": "abc",
            "protocol_sha256": ae.PROTOCOL_SHA256,
            "manifest": pca.file_binding(tmp_path / "manifest.json"),
        },
    )
    with pytest.raises(ValueError, match="manifest"):
        campaign.verify_reference(tmp_path, {}, "abc")


def test_model_reproduction_rejects_changed_weights():
    campaign = importlib.import_module("crucible.ae_campaign")
    transform = ae.fit_transform(np.ones((2, 160), dtype=np.float64) * 1e-10)
    first, second = ae.Autoencoder(), ae.Autoencoder()
    assert (
        campaign.compare_models(first, transform, second, transform, "reload")[
            "max_parameter_error"
        ]
        == 0
    )
    with torch.no_grad():
        second.layers[0].weight[0, 0] += 0.01
    with pytest.raises(ValueError, match="parameter"):
        campaign.compare_models(first, transform, second, transform, "reproduction")


def test_synthetic_primary_reload_and_clean_refit(tmp_path):
    campaign = importlib.import_module("crucible.ae_campaign")
    train_y = np.tile(np.linspace(1e-12, 1e-8, 160), (3, 1))
    val_y = np.tile(np.linspace(2e-12, 8e-9, 160), (2, 1))

    def split(y, offset):
        n = len(y)
        return dict(
            Y=y,
            particle0=np.arange(n) + offset,
            group=np.arange(n) + offset,
            category=np.array(["public"] * n),
            T9=np.ones(n),
            rho=np.ones(n),
            species_Z_A=np.tile(np.array([0, 1]), (160, 1)),
        )

    data = {"train": split(train_y, 0), "validation": split(val_y, 10)}
    root, contract = tmp_path / "campaign", {"synthetic": True}
    primary = campaign.begin_attempt(root, "primary", "abc")
    campaign.execute_data(data, primary, "primary", "abc", contract, {})
    for mode in ("reload", "reproduction"):
        output = campaign.begin_attempt(root, mode, "abc")
        result = campaign.execute_data(data, output, mode, "abc", contract, {})
        assert result["status"] == "PASS"
        assert (
            json.loads((output / "comparison.json").read_text())["train"][
                "max_absolute_error"
            ]
            == 0
        )
    verification = ae_summary.verify_campaign(root, "abc")
    assert verification["fit_invocations"] == 2
    extra = root / "unaccounted-attempt"
    extra.mkdir()
    with pytest.raises(ValueError, match="unaccounted"):
        ae_summary.verify_campaign(root, "abc")
    extra.rmdir()
    (root / "reload" / "train.json").write_text("{}")
    with pytest.raises(ValueError, match="artifact"):
        ae_summary.verify_campaign(root, "abc")


def test_preprocessing_failure_records_started_fit(tmp_path):
    campaign = importlib.import_module("crucible.ae_campaign")
    output = campaign.begin_attempt(tmp_path / "campaign", "primary", "abc")
    invalid = np.full((1, 160), -1.0)
    data = {"train": {"Y": invalid}, "validation": {"Y": invalid}}
    with pytest.raises(ValueError, match="negative"):
        campaign.execute_data(data, output, "primary", "abc", {}, {})
    assert json.loads((output / "fit-started.json").read_text())["invocation"] == 1
