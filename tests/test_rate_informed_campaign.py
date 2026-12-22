"""Drive the D-051 runner on checked, generated 160-species inputs."""

import copy
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from test_benchmark import local_view as local_view

from crucible import benchmark, rate_directions
from crucible import pca_reconstruction as pca
from crucible import rate_direction_campaign as d049
from crucible import rate_direction_metrics as d049_metrics
from crucible import rate_informed_campaign as campaign
from crucible import rate_informed_map as maps


def synthetic_baseline(data, basis):
    """Build the synthetic predecessor report with the D-049 measurement path."""
    train = data["train"]["Y"]
    pca_report = {"ranks": {}}
    predecessor = {"maps": {"PCA32": {}}}
    directions = {}
    for role, d in data.items():
        direction = directions[role] = rate_directions.pca_direction(
            d["Y"], d["fresh_rhs"], basis, 32
        )
        expected = pca.reconstruction_metrics(
            d, direction.Yhat, train.min(axis=0), train.max(axis=0)
        )
        pca_report["ranks"][role] = {"32": expected}
        snapshot, physical = d049._snapshot(d, direction.Yhat, expected)
        rates = d049_metrics.rate_measurements(d["fresh_rhs"], direction.H)
        rate, _ = d049_metrics.rate_report(d, direction.H, rates, pca=True)
        rate["max_PCA_orthogonality_residual_ratio"] = d049_metrics.pca_checks(
            d["fresh_rhs"], rates["residual"], basis["components"][:32]
        )
        outward = (d["Y"] == 0) & (d["fresh_rhs"] < 0)
        rate.update(
            original_outward_zero_components=int(outward.sum()),
            original_outward_zero_rows=int(outward.any(axis=1).sum()),
        )
        predecessor["maps"]["PCA32"][role] = dict(
            snapshot=snapshot, physical=physical, rate=rate
        )
    predecessor["maps"]["PCA32"]["neighbors"] = d049_metrics.neighbor_report(
        data["train"], data["validation"], directions["train"], directions["validation"]
    )[0]
    return pca_report, predecessor


@pytest.fixture
def public_campaign(local_view, monkeypatch):
    root = local_view[0]
    access = root / "access.json"
    pca.write_json(access, {"overlay": "overlay.json"})
    data = {role: d049.load_role(role, access) for role in campaign.ROLES}
    state = {
        role: {**d, "metadata": {**d["metadata"], "use": "state_training"}}
        for role, d in data.items()
    }
    contract = pca.data_contract(state)
    published = {k: contract[k] for k in ("shared", "roles")}
    monkeypatch.setattr(
        d049.ae,
        "check_contract",
        lambda actual: check_synthetic_shared(actual, contract),
    )
    _, inputs = d049.verify_inputs(data, published)
    basis = pca.fit_pca(data["train"]["Y"])
    archive = root / "frozen"
    archive.mkdir()
    pca.save_basis(archive, basis, contract)
    pca_report, predecessor = synthetic_baseline(data, basis)
    pca_report["inputs"] = published
    predecessor["bindings"] = {"inputs": inputs}
    pca.write_json(root / "3A.json", pca_report)
    pca.write_json(root / "D049.json", predecessor)
    pins = root / "pins.json"
    pca.write_json(
        pins,
        dict(
            overlay=benchmark._OVERLAY_SHA256,
            pca_files={
                p.name: pca.file_binding(p)["sha256"] for p in archive.iterdir()
            },
            pca_report=pca.file_binding(root / "3A.json")["sha256"],
            d049_report=pca.file_binding(root / "D049.json")["sha256"],
        ),
    )
    return root, data, pins


def check_synthetic_shared(actual, expected):
    if actual["shared"] != expected["shared"]:
        raise ValueError("synthetic shared input binding mismatch")


def synthetic_pins(pins, monkeypatch):
    """Substitute public trust roots and the synthetic source label."""
    values = json.loads(pins.read_bytes())
    monkeypatch.setattr(benchmark, "_OVERLAY_SHA256", values["overlay"])
    monkeypatch.setattr(d049, "PCA_FILES", values["pca_files"])
    monkeypatch.setattr(d049, "PCA_RESULTS_SHA256", values["pca_report"])
    monkeypatch.setattr(campaign, "D049_SHA256", values["d049_report"])
    contract = json.loads((pins.parent / "frozen" / "basis.json").read_bytes())[
        "contract"
    ]
    monkeypatch.setattr(
        d049.ae,
        "check_contract",
        lambda actual: check_synthetic_shared(actual, contract),
    )
    monkeypatch.setattr(
        campaign,
        "_environment",
        lambda source, base: dict(source=source, base=base, tree="public-synthetic"),
    )
    paths = {
        Path("experiments/pca_reconstruction/results.json"): pins.parent / "3A.json",
        Path("experiments/rate_directions/results.json"): pins.parent / "D049.json",
    }
    checked = d049._checked_bytes
    monkeypatch.setattr(
        d049,
        "_checked_bytes",
        lambda path, digest: checked(paths.get(path, path), digest),
    )


def arguments(pins, role, destination, primary_receipt_sha256=None):
    return dict(
        role=role,
        access=pins.parent / "access.json",
        pca=pins.parent / "frozen",
        campaign=destination,
        source="public-synthetic-head",
        base="public-synthetic-base",
        primary_receipt_sha256=primary_receipt_sha256,
    )


def child_run(pins, role, destination, digest):
    with pytest.MonkeyPatch.context() as mp:
        synthetic_pins(pins, mp)
        if role == "verify":
            # A second process must not reach either a fitting entry point or SVD.
            def fit_forbidden(*args, **kwargs):
                raise AssertionError("verification made a fit call")

            mp.setattr(maps, "fit_basis", fit_forbidden)
            mp.setattr(maps, "svd", fit_forbidden, raising=False)
            mp.setattr(pca, "svd", fit_forbidden)
        campaign.run(
            SimpleNamespace(**arguments(pins, role, destination, digest or None))
        )


def _subprocess(pins, role, destination, digest=""):
    result = subprocess.run(
        [sys.executable, "-B", __file__, str(pins), role, str(destination), digest],
        env={**os.environ, **dict.fromkeys(pca.THREAD_VARS, "1")},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("local_view", ["wide"], indirect=True)
def test_bounded_starts_and_fresh_process_artifact_checks(public_campaign, monkeypatch):
    root, data, pins = public_campaign
    destination = root / "campaign"
    _subprocess(pins, "primary", destination)
    previous = destination / "primary"
    digest = pca.file_binding(previous / campaign.RECEIPT)["sha256"]
    _subprocess(pins, "verify", destination, digest)
    primary = json.loads((previous / campaign.RECEIPT).read_bytes())
    verified = json.loads((destination / "verify" / campaign.RECEIPT).read_bytes())
    assert primary["fits"] == 1 and verified["fits"] == 0
    assert verified["primary_receipt_sha256"] == digest
    assert (
        primary["files"]["deterministic.json"]
        == verified["files"]["deterministic.json"]
    )
    assert primary["files"]["aggregates.json"] == verified["files"]["aggregates.json"]
    assert set(
        json.loads((previous / "deterministic.json").read_bytes())["maps"]
    ) == set("ABCD")
    for role in ("primary", "verify"):
        with pytest.raises(FileExistsError):
            campaign.run(SimpleNamespace(**arguments(pins, role, destination, digest)))

    synthetic_pins(pins, monkeypatch)
    monkeypatch.setattr(
        campaign,
        "_load_inputs",
        lambda *a: pytest.fail("opened inputs before rejecting tampering"),
    )
    for filename, field in (
        ("train-original.npz", "fresh_rhs"),
        ("D-validation.npz", "H"),
        (campaign.BASIS, "components"),
        (campaign.RECEIPT, "fits"),
    ):
        other = root / f"tampered-{field}"
        shutil.copytree(previous, other / "primary")
        changed = other / "primary" / filename
        if filename == campaign.RECEIPT:
            changed.write_text(json.dumps({**primary, field: 2}))
        else:
            with np.load(changed, allow_pickle=False) as archive:
                arrays = dict(archive)
            arrays[field].flat[0] += 1
            np.savez(changed, **arrays)
        with pytest.raises(ValueError, match="artifact integrity|digest mismatch"):
            campaign.run(SimpleNamespace(**arguments(pins, "verify", other, digest)))
        failure = json.loads((other / "verify" / "failure.json").read_bytes())
        assert failure["fits"] == 0
        assert failure["stage"] == "primary receipt and artifact authentication"


@pytest.mark.parametrize("local_view", ["wide"], indirect=True)
def test_provenance_and_reconciliation_stop_before_fit(public_campaign, monkeypatch):
    root, data, pins = public_campaign
    with monkeypatch.context() as mp:
        synthetic_pins(pins, mp)
        mp.setattr(
            d049.benchmark, "load_benchmark", lambda *a, **kw: pytest.fail("sealed I/O")
        )
        with pytest.raises(ValueError, match="sealed or unknown role"):
            d049.load_role("test", "inaccessible")
    synthetic_pins(pins, monkeypatch)
    replacements = copy.deepcopy(data)
    monkeypatch.setattr(d049, "load_role", lambda role, access: replacements[role])
    replacements["validation"]["species_Z_A"][[0, 1]] = replacements["validation"][
        "species_Z_A"
    ][[1, 0]]
    with pytest.raises(ValueError, match="ordered native species"):
        campaign._load_inputs(root / "access.json")
    replacements["validation"] = {
        **data["validation"],
        **{
            k: data["validation"][k][::-1]
            for k in ("Y", "fresh_rhs", *d049.CONDITIONS, *d049.ROW_BINDINGS)
        },
    }
    with pytest.raises(ValueError, match="3A state/membership"):
        campaign._load_inputs(root / "access.json")
    replacements["validation"] = {
        **data["validation"],
        "fresh_rhs": data["validation"]["fresh_rhs"] * -1,
    }
    with pytest.raises(ValueError, match="paired input identity"):
        campaign._load_inputs(root / "access.json")

    replacements["validation"] = data["validation"]
    report = root / "D049.json"
    expected = json.loads(report.read_bytes())
    expected["maps"]["PCA32"]["neighbors"]["matched"] += 1
    report.write_bytes(pca.json_bytes(expected))
    monkeypatch.setattr(campaign, "D049_SHA256", pca.file_binding(report)["sha256"])
    monkeypatch.setattr(
        maps, "fit_basis", lambda *a: pytest.fail("fit after baseline mismatch")
    )
    destination = root / "changed-baseline"
    with pytest.raises(ValueError, match="reconciliation|neighbor"):
        campaign.run(SimpleNamespace(**arguments(pins, "primary", destination)))
    failure = json.loads((destination / "primary" / "failure.json").read_bytes())
    assert failure["fits"] == 0
    assert failure["stage"] == "frozen PCA32 baseline reconciliation"


@pytest.mark.parametrize("local_view", ["wide"], indirect=True)
def test_validation_only_mutation_leaves_runner_fit_inputs_unchanged(
    public_campaign, monkeypatch
):
    root, data, pins = public_campaign
    synthetic_pins(pins, monkeypatch)
    original = campaign._load_inputs(root / "access.json")
    mutated = {
        **data,
        "validation": {
            **data["validation"],
            "Y": data["validation"]["Y"] * 2,
            "fresh_rhs": data["validation"]["fresh_rhs"] * -50,
        },
    }
    # Give the changed public fixture its own matching baseline. The production
    # loader still rejects these mutations against the original pinned inputs.
    basis = pca.load_basis(root / "frozen", original[1])
    published, d049_published = synthetic_baseline(mutated, basis)
    scenarios = [
        original,
        (mutated, original[1], original[2], published, d049_published),
    ]
    seen = []

    class ReachedFit(Exception):
        pass

    def capture(blocks):
        seen.append({key: pca.array_hash(value) for key, value in blocks.items()})
        raise ReachedFit

    monkeypatch.setattr(maps, "fit_basis", capture)
    for index, prepared in enumerate(scenarios):
        monkeypatch.setattr(campaign, "_load_inputs", lambda path: prepared)
        with pytest.raises(ReachedFit):
            campaign.run(
                SimpleNamespace(
                    **arguments(pins, "primary", root / f"train-only-{index}")
                )
            )
    assert len(seen) == 2 and seen[0] == seen[1]


@pytest.mark.parametrize("local_view", ["wide"], indirect=True)
def test_mandatory_row_stop_retains_completed_arms_and_attempted_case(
    public_campaign, monkeypatch
):
    root, data, pins = public_campaign
    synthetic_pins(pins, monkeypatch)
    checked = maps._tangent_residuals
    calls = 0

    def wrong_forward_tangent(values, mass, beta, signs, shift, tangent):
        nonlocal calls
        calls += 1
        if calls == 3:
            tangent = tangent.copy()
            tangent[np.flatnonzero(signs > 0)[0]] += 1e8
        return checked(values, mass, beta, signs, shift, tangent)

    monkeypatch.setattr(maps, "_tangent_residuals", wrong_forward_tangent)
    destination = root / "stopped-at-row"
    with pytest.raises(ValueError, match="B/train: tangent inventory residual"):
        campaign.run(SimpleNamespace(**arguments(pins, "primary", destination)))
    primary = destination / "primary"
    for role in campaign.ROLES:
        with np.load(primary / f"A-{role}.npz", allow_pickle=False) as archive:
            assert archive["H"].shape == data[role]["fresh_rhs"].shape
    failure = json.loads((primary / "failure.json").read_bytes())
    assert failure["fits"] == 1 and failure["status"] == "STOPPED"
    assert failure["attempted_case"] == dict(
        arm="B",
        split="train",
        planned_rows=len(data["train"]["Y"]),
        membership_index=1,
        check="projection and directional KKT",
        attempted_rows=2,
        completed_rows=1,
    )
    assert not (primary / "B-train.npz").exists()
    assert not (primary / campaign.RECEIPT).exists()
    with pytest.raises(ValueError, match="primary is incomplete"):
        campaign.run(
            SimpleNamespace(**arguments(pins, "verify", destination, "unused"))
        )
    assert not (destination / "verify").exists()


if __name__ == "__main__":
    _, pins, role, destination, digest = sys.argv
    child_run(Path(pins), role, Path(destination), digest)
