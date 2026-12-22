"""Public controls for the D-051 reductions, pairing, and decision gates."""

import json
from copy import deepcopy
from dataclasses import replace

import numpy as np
import pytest

from crucible import pca_reconstruction as pca
from crucible import rate_direction_metrics as d049
from crucible import rate_informed_map as maps
from crucible import rate_informed_metrics as metrics
from crucible.rate_direction_campaign import _snapshot as original_snapshot
from crucible.rate_directions import Direction


def _data():
    species = [{"id": f"species_{i}", "A": 1, "Z": int(i == 1)} for i in range(32)]
    za = np.array([[s["Z"], s["A"]] for s in species])
    data = {}
    for role, t9, rho, groups in (
        ("train", [0.5, 0.5, 0.5, 2.0], [4e5, 4e5, 4e5, 2e6], [1, 1, 1, 2]),
        ("validation", [0.5, 2.0], [4e5, 2e6], [3, 4]),
    ):
        rows = len(t9)
        y = np.zeros((rows, 32))
        y[:, :2] = [0.75, 0.25]
        f = np.zeros_like(y)
        f[:, :2] = [-0.5, 0.5]
        data[role] = dict(
            Y=y,
            fresh_rhs=f,
            T9=np.array(t9),
            rho=np.array(rho),
            group=np.array(groups),
            particle0=np.arange(rows) + (1000 if role == "validation" else 0),
            record_id=np.array([f"private-{role}-{i}" for i in range(rows)]),
            species_Z_A=za,
            metadata={"ordered_species": species},
        )
    # An inventory difference on one of the two possible cool pairs.
    data["train"]["Y"][1, 0] += 0.125
    return data


def _arms(data):
    arms = {name: {} for name in metrics.ARMS}
    audit = deepcopy(arms)
    for role, row in data.items():
        y, f = row["Y"], row["fresh_rhs"]
        ab_z, cd_z = np.zeros_like(y), np.zeros_like(y)
        ab_z[:, 0] = [0, 1, 2, 3] if role == "train" else [0, 3]
        cd_z[:, 0] = [1, 0, 2, 3] if role == "train" else [0, 3]
        for name, z, factor in (
            ("A", ab_z, 0.5),
            ("B", ab_z, 0.0),
            ("C", cd_z, 1.0),
            ("D", cd_z, 1.0),
        ):
            decoded = y.copy()
            if name == "A":
                # Exercise both retained finite negatives and an invalid B row.
                decoded[0, 2] = -0.01
                decoded[-1, 0] = -0.5
            h = f * factor
            arms[name][role] = Direction(z, decoded, f.copy(), h)
            _, a = row["species_Z_A"].T
            audit[name][role] = dict(
                B0=y @ a, beta=f @ a, baryon_rate_residual=(h - f) @ a
            )
    return arms, audit


def _published_3a_snapshot(data, out):
    y = data["Y"]
    error = out.Yhat - y
    return {
        **pca.weighted_errors(error, data["particle0"], data["group"]),
        "per_species": [
            {"rms": float(np.sqrt(np.mean(column**2)))} for column in error.T
        ],
        "abundance_bins": {
            name: {"error": pca.scalar_errors(error[mask])}
            for name, mask in pca.reference_abundance_masks(y)
        },
    }


def _baseline(data):
    arms, _ = _arms(data)
    a_by_role = {
        role: replace(arms["A"][role], H=row["fresh_rhs"]) for role, row in data.items()
    }
    basis = {"components": np.eye(32)}
    pca_public, pca32 = {}, {}
    for role, row in data.items():
        out = a_by_role[role]
        pca_public[role] = {"32": _published_3a_snapshot(row, out)}
        snapshot, physical = original_snapshot(row, out.Yhat, pca_public[role]["32"])
        rates, _ = d049.rate_report(
            row, out.H, d049.rate_measurements(row["fresh_rhs"], out.H), pca=True
        )
        rates.update(
            max_PCA_orthogonality_residual_ratio=0.0,
            original_outward_zero_components=0,
            original_outward_zero_rows=0,
        )
        pca32[role] = dict(snapshot=snapshot, physical=physical, rate=rates)
    pca32["neighbors"], _, _ = d049.neighbor_report(
        data["train"], data["validation"], a_by_role["train"], a_by_role["validation"]
    )
    return a_by_role, {"ranks": pca_public}, {"maps": {"PCA32": pca32}}, basis


def test_prefit_reconciliation_checks_the_published_pca32_neighbor_count():
    data = _data()
    a, pca_public, d049_public, basis = _baseline(data)
    receipt = metrics.reconcile_baseline(data, a, pca_public, d049_public, basis=basis)
    assert receipt["status"] == "MATCHED"
    neighbors = d049_public["maps"]["PCA32"]["neighbors"]
    assert neighbors["matched"] == 2
    neighbors["matched"] += 1
    with pytest.raises(ValueError, match=r"PCA32\.neighbors\.matched"):
        metrics.reconcile_baseline(data, a, pca_public, d049_public, basis=basis)


def test_snapshot_gate_preserves_representable_rms_when_squares_underflow():
    y = np.zeros((1, 160))
    y[0, [0, 32, 33]] = [1 / 64, 1e-170, 2e-170]
    za = np.ones((160, 2), dtype=int)
    za[[0, 32, 33], 1] = [64, 33, 34]
    data = dict(
        Y=y,
        fresh_rhs=np.zeros_like(y),
        species_Z_A=za,
        particle0=np.array([0]),
        group=np.array([0]),
        metadata={"ordered_species": [{"id": str(i)} for i in range(160)]},
    )
    axes = np.eye(160)
    center = np.zeros(160)
    snapshots = {}
    for name, components in (
        ("B", axes[[0, 32, 33, *range(1, 30)]]),
        ("D", axes[:32]),
    ):
        decoded, _ = maps.direction(data, center, components, constrained=True)
        residual = decoded.Yhat - y
        expected = np.sqrt(np.mean((residual / 1e-170) ** 2)) * 1e-170
        assert expected > 0
        snapshot = snapshots[name] = metrics._snapshot(data, decoded)
        for key in ("pooled", "equal_history", "equal_group"):
            assert snapshot["weighted"][key]["rms"] / expected == pytest.approx(1)
        assert any(
            value["rms"] and value["rms"] > 0
            for value in snapshot["abundance_bins"].values()
        )

    public_data = _data()
    arms, audit = _arms(public_data)
    reports, _ = metrics.evaluate(public_data, arms, audit=audit)
    for name in ("B", "D"):
        reports["arms"][name]["validation"]["snapshot"] = snapshots[name]
    screen = metrics._screens(reports["arms"], reports["neighbors"]["CD"])["snapshot"]
    assert screen == dict(passed=False, checks=dict(pooled=False, equal_group=False))


@pytest.mark.parametrize(
    "path",
    [
        ("train", "snapshot", "weighted", "rows"),
        ("train", "physical", "invalid_B"),
        ("train", "rate", "pooled", "zero_F"),
        ("validation", "snapshot", "weighted", "components"),
        ("validation", "physical", "invalid_Ye"),
        ("validation", "rate", "pooled", "eligible_groups"),
    ],
)
def test_prefit_reconciliation_checks_all_three_measurements_in_both_roles(path):
    data = _data()
    a, pca_public, d049_public, basis = _baseline(data)
    leaf = d049_public["maps"]["PCA32"]
    for key in path[:-1]:
        leaf = leaf[key]
    leaf[path[-1]] += 1
    with pytest.raises(ValueError, match=r"PCA32\." + r"\.".join(path)):
        metrics.reconcile_baseline(data, a, pca_public, d049_public, basis=basis)


def test_reports_keep_physical_undefined_rates_and_public_private_boundaries():
    data = _data()
    arms, audit = _arms(data)
    public, private = metrics.evaluate(data, arms, audit=audit)
    a = public["arms"]["A"]["validation"]
    assert a["attempted_rows"] == a["measured_rows"] == 2
    assert a["physical"]["negative_states"] == 2
    assert a["physical"]["invalid_B"] == a["physical"]["invalid_Ye"] == 1
    assert a["rate"]["pooled"]["rows"] == 2
    assert a["moments"]["pooled"]["Qdot"]["count"] == 2
    assert a["moments"]["pooled"]["Ye"]["undefined_rows"] == 1
    assert a["moments"]["pooled"]["Yedot"]["undefined_rows"] == 1
    assert a["moments"]["pooled"]["Bdot"]["zero_reference"]["count"] == 2
    assert a["moments"]["pooled"]["Qdot"]["bias"] == -0.25
    # First affine decode has B=0.99, Q=0.25, Bdot=0, Qdot=0.25.
    assert a["moments"]["pooled"]["Yedot"]["bias"] == pytest.approx(0.25 / 0.99 - 0.5)
    assert a["rate"]["conditions"][metrics.INTERSECTION]["rows"] == 1
    assert a["rate"]["conditions"][metrics.INTERSECTION]["directional_eligible"] == 1
    assert a["rate"]["conditions"][metrics.INTERSECTION]["L"]["quantiles"]["p99"] == 0.5
    assert public["neighbors"]["AB"]["absolute_delta_B0"]["quantiles"]["max"] == 0
    assert public["neighbors"]["CD"]["absolute_delta_B0"]["quantiles"]["max"] == 0.125
    assert public["neighbors"]["common_queries"]["same_training_reference"] == 1
    assert private["neighbors"]["CD"]["pairs"]["reference_record"] == [
        "private-train-1",
        "private-train-3",
    ]
    assert "private-" not in json.dumps(public, allow_nan=False)
    assert "private-train-1" in json.dumps(private, allow_nan=False)
    assert public["validation_screens"][
        "eligible_to_recommend_separate_learned_RHS_protocol"
    ]


def test_paired_interaction_retains_a_rate_gain_lost_under_the_constraint():
    data = _data()
    arms, audit = _arms(data)
    f = data["validation"]["fresh_rhs"]
    arms["D"]["validation"] = replace(arms["D"]["validation"], H=0.25 * f)
    public, private = metrics.evaluate(data, arms, audit=audit)
    interactions = public["contrasts"]["(D-C)-(B-A)"]
    assert interactions["effect"] == "interaction"
    assert interactions["validation"]["relative_rate_L"]["equal_group"]["bias"] == 0.25
    assert public["contrasts"]["C-A"]["validation"]["relative_rate_L"]["bias"] == -0.5
    assert private["contrasts"]["(D-C)-(B-A)"]["validation"]["relative_rate_L"][
        "paired_differences"
    ] == [0.25, 0.25]
    assert not public["validation_screens"]["finite_representation"]


def test_representation_pass_can_be_separate_from_neighbor_failure():
    data = _data()
    arms, audit = _arms(data)
    for name in ("C", "D"):
        u = arms[name]["validation"].u.copy()
        u[0] *= -1
        arms[name]["validation"] = replace(arms[name]["validation"], u=u)
    public, _ = metrics.evaluate(data, arms, audit=audit)
    decision = public["validation_screens"]
    assert decision["finite_representation"]
    assert decision["near_neighbor"]["support"] == "SUFFICIENT"
    assert not decision["near_neighbor"]["checks"]["latent_disagreement"]
    assert not decision["eligible_to_recommend_separate_learned_RHS_protocol"]


def test_zero_rate_or_missing_cool_support_cannot_pass_a_tail_gate():
    data = _data()
    data["validation"]["fresh_rhs"][0] = 0
    arms, audit = _arms(data)
    public, _ = metrics.evaluate(data, arms, audit=audit)
    cool = public["arms"]["D"]["validation"]["rate"]["conditions"][metrics.COOL]
    assert cool["rows"] == cool["zero_F"] == 1
    assert cool["directional_eligible"] == 0
    assert cool["L"]["quantiles"] is None
    assert not public["validation_screens"]["rate"]["checks"]["cool_p90_L_vs_A"]


def test_excessive_ye_error_is_a_scientific_miss_and_negative_y_is_invalid():
    data = _data()
    arms, audit = _arms(data)
    out = arms["D"]["validation"]
    changed = out.Yhat.copy()
    changed[0, :2] += [-0.002, 0.002]
    arms["D"]["validation"] = replace(out, Yhat=changed)
    public, _ = metrics.evaluate(data, arms, audit=audit)
    gates = public["validation_screens"]
    assert not gates["physical"]["checks"]["D"]
    assert not gates["finite_representation"]
    changed[0, [0, 2]] += [1e-15, -1e-15]
    with pytest.raises(ValueError, match="invalid constrained decoded composition"):
        metrics.evaluate(data, arms, audit=audit)


def test_electron_fraction_rate_retains_cancellation_in_signed_baryon_rate():
    y = np.array([[0.50, 0.25, 0.25]])
    f = np.array([[1e16, 1.0, -1e16]])
    za = np.array([[0, 1], [1, 1], [0, 1]])
    result = metrics._moments(y, f, za)
    np.testing.assert_array_equal(result["Bdot"], [1.0])
    np.testing.assert_array_equal(result["Qdot"], [1.0])
    np.testing.assert_array_equal(result["Yedot"], [0.75])
