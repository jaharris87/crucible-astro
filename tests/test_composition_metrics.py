"""Independent public oracles for controlled composition reporting and screens."""

import copy
import json

import numpy as np
import pytest
import torch

from crucible import composition_metrics as m


def data(y, histories=None, groups=None):
    y = np.asarray(y, dtype=np.float64)
    n, k = y.shape
    return dict(
        Y=y,
        particle0=np.arange(n) if histories is None else np.asarray(histories),
        group=np.arange(n) if groups is None else np.asarray(groups),
        category=np.array(["synthetic"] * n),
        T9=np.array([0, 1, 3, 5, 8][:n]) if n <= 5 else np.ones(n),
        rho=np.ones(n) * 1e6,
        species_Z_A=np.column_stack((np.ones(k), np.arange(1, k + 1))),
    )


def report(d, yhat, arm="A", floor=1e-30):
    return m.physical_report(
        d,
        np.asarray(yhat, dtype=np.float64),
        d["Y"].min(axis=0),
        d["Y"].max(axis=0),
        arm=arm,
        floor=floor,
        floor_mean=np.zeros(d["Y"].shape[1]),
        floor_scale=np.ones(d["Y"].shape[1]),
    )


def test_history_first_oracle_full_native_and_a_weighted():
    d = data(np.full((4, 2), 10.0), [10, 10, 20, 30], [0, 0, 0, 1])
    error = np.array([1.0, -3.0, 5.0, 7.0])[:, None] * np.ones((1, 2))
    r = report(d, d["Y"] + error)
    for name, mse, bias, mae in (
        ("pooled", 21, 2.5, 4),
        ("equal_history", 79 / 3, 11 / 3, 14 / 3),
        ("equal_group", 32, 4.5, 21 / 4),
    ):
        assert r[name]["mse"] == pytest.approx(mse)
        assert r[name]["rms"] == pytest.approx(np.sqrt(mse))
        assert r[name]["bias"] == pytest.approx(bias)
        assert r[name]["mae"] == pytest.approx(mae)
        assert r["A_weighted"][name]["mse"] == pytest.approx(2.5 * mse)
        assert r["A_weighted"][name]["bias"] == pytest.approx(1.5 * bias)
    # Two histories in group 0 have MSE 5 and 25: average MSE first.
    assert r["by_group"]["0"]["equal_history"]["rms"] == pytest.approx(np.sqrt(15))
    assert r["history_rms"]["quantiles"]["p50"] == 5
    assert r["group_rms"]["quantiles"]["p50"] == pytest.approx((np.sqrt(15) + 7) / 2)
    assert r["worst_histories_rms"] == ["30", "20", "10"]
    assert r["state_rms"]["quantiles"]["p90"] == pytest.approx(6.4)
    assert r["A_weighted"]["state_L1"]["quantiles"]["max"] == 21
    json.dumps(r, allow_nan=False)


def test_cross_tab_boundary_signs_subnormals_collisions_and_trace_oracle():
    f = 1e-30
    sub = np.nextafter(0.0, 1.0)
    y = np.array([[1.0, 0.0, -0.0, f / 2, f, f * 2, 1e-12, 1e-6, sub]])
    yh = np.array([[1.0, sub, f / 2, 0.0, f, f / 2, 1e-12, 1e-6, sub]])
    r = report(data(y), yh, "B")
    table = r["decoded_cross_tab"]
    assert table["zero"]["positive_subnormal"]["count"] == 1
    assert table["zero"]["positive_normal_below_floor"]["count"] == 1
    assert table["below_floor"]["zero"]["count"] == 1
    assert table["below_floor"]["positive_subnormal"]["count"] == 1
    assert table["floor_equal"]["at_or_above_floor"]["count"] == 1
    assert r["trace_bins"]["zero"]["count"] == 2
    assert r["trace_bins"]["above_floor_trace"]["rms"] == pytest.approx(1.5e-30)
    assert r["floor_collisions"]["zero_components"] == 2
    assert r["floor_collisions"]["positive_below_components"] == 2
    assert r["floor_collisions"]["equal_components"] == 1
    assert r["floor_collisions"]["states_affected"] == 1
    assert r["decoded"]["positive_reference_lost_to_underflow"] == 1
    assert r["decoded"]["zero_reference_positive_leakage"] == 2
    assert r["decoded"]["positive_subfloor_components"] == 4
    assert r["squared_error_underflows"] == 1
    assert r["trace_species"][3]["count"] == 1
    assert r["trace_species"][0]["status"] == "EMPTY_POPULATION"
    assert sum(v["count"] for row in table.values() for v in row.values()) == y.size


def test_rounding_collision_above_floor_uses_both_coordinates():
    f = 1e-30
    y = np.array([[1.0, f, np.nextafter(f, np.inf)]])
    r = report(data(y), y, "B")
    coordinates = torch.tensor(y, dtype=torch.float64)
    floor_coordinates = torch.full_like(coordinates, f)
    expected = (coordinates > f) & (
        torch.log(torch.clamp(coordinates, min=f)) == torch.log(floor_coordinates)
    )
    assert int(expected.sum()) == 1
    assert r["floor_collisions"]["above_floor_log_components"] == int(expected.sum())
    assert r["floor_collisions"]["above_floor_standardized_components"] == int(
        expected.sum()
    )


def test_inventory_not_unit_b_and_stratum_edges_empty_counts_and_ties():
    d = data(
        [[2.0, 1.0], [2.0, 1.0], [2.0, 1.0], [2.0, 1.0]], [9, 2, 7, 4], [0, 0, 1, 1]
    )
    yh = np.array([[1.0, 2.0], [1.0, 2.0], [1.0, 2.0], [1.0, 2.0]])
    r = report(d, yh)
    c = r["constraints"]
    assert c["B"]["bias"] == 1
    assert c["B_relative"]["bias"] == 0.25
    assert c["Q"]["bias"] == 0
    assert c["Ye"]["bias"] == pytest.approx(3 / 5 - 3 / 4)
    assert r["worst_histories_rms"] == ["2", "4", "7", "9"]
    assert [
        r["strata"][k]["rows"]
        for k in ("T9:[0,1)", "T9:[1,3)", "T9:[3,5)", "T9:[5,inf)")
    ] == [1] * 4
    assert r["strata"]["envelope_outside"]["status"] == "EMPTY_POPULATION"
    assert r["trace_bins"]["below_floor"]["rms"] is None
    assert r["trace_bins"]["below_floor"]["count"] == 0


@pytest.mark.parametrize(
    "bad",
    [
        np.array([[0.0, 0.0]]),
        np.array([[-1.0, 2.0]]),
        np.array([[np.inf, 2.0]]),
        np.array([[1e308, 1e308]]),
    ],
)
def test_numerical_failure_retains_counts_and_json_evidence(bad):
    r = report(data([[1.0, 2.0]]), bad)
    assert r["numerical_status"] == "FAIL"
    assert r["numerical_failures"]
    assert r["rows"] == 1 and r["components"] == 2
    assert r["trace_bins"]["at_or_above_trace"]["count"] == 2
    population = r["decoded_cross_tab_populations"]["at_or_above_trace"]
    assert population["reference_count"] == 2
    assert population["classified_count"] + population["invalid_prediction_count"] == 2
    if population["invalid_prediction_count"]:
        assert (
            "joint reference/decoded population"
            in r["decoded_cross_tab"]["at_or_above_trace"]["positive_subnormal"][
                "null_reason"
            ]
        )
    json.dumps(r, allow_nan=False)


def synthetic_reports():
    # Complete valid reports, then adjust endpoint fields independently so each
    # guard has an algebraic public oracle unrelated to an optimizer.
    d = data([[1.0, 2.0], [2.0, 1.0]], [10, 20], [100, 200])
    base = report(d, d["Y"] + 0.1)
    # Include all four trace populations with explicit reference counts.
    for entry in base["trace_bins"].values():
        entry.update(count=1, status="OK", rms=1e-11)
        entry["absolute"] = dict(
            count=1,
            status="OK",
            quantiles=dict(p50=1e-11, p90=1e-11, p99=1e-11, max=1e-11),
        )
    for entry in base["trace_species"]:
        entry.update(count=1, status="OK", rms=1e-11)
    return {(seed, arm): copy.deepcopy(base) for seed in (1, 2) for arm in "ABCD"}


def test_favorable_same_endpoint_both_seeds_and_seed_metadata():
    rs = synthetic_reports()
    for seed in (1, 2):
        rs[seed, "B"]["equal_group"]["rms"] *= 0.9
    s = m.development_screen(rs)
    b = s["contrasts"]["B_vs_A"]
    assert b["classification"] == "FAVORABLE"
    assert b["same_endpoint_improvements"] == ["equal_group_rms"]
    assert len(b["seeds"]) == 2
    assert b["seeds"][0]["primary"]["equal_group_rms"]["delta"] == pytest.approx(-0.01)
    assert b["seeds"][0]["all_guards_pass"]
    assert b["seeds"][0]["by_group"]["100"]["margin"] > 0
    assert b["seeds"][0]["metrics"]


def test_b_different_endpoints_zero_controls_and_missing_pair_cannot_pass():
    rs = synthetic_reports()
    rs[1, "B"]["equal_group"]["rms"] *= 0.89
    rs[2, "B"]["trace_bins"]["above_floor_trace"]["rms"] *= 0.89
    b = m.development_screen(rs)["contrasts"]["B_vs_A"]
    assert b["classification"] == "INCONCLUSIVE"
    assert b["same_endpoint_improvements"] == []
    for seed in (1, 2):
        rs[seed, "A"]["equal_group"]["rms"] = 0.0
        rs[seed, "B"]["equal_group"]["rms"] = 0.0
    b = m.development_screen(rs)["contrasts"]["B_vs_A"]
    assert not b["seeds"][0]["primary"]["equal_group_rms"]["passed"]
    assert b["seeds"][0]["primary"]["equal_group_rms"]["percentage_delta"] is None
    del rs[2, "A"]
    b = m.development_screen(rs)["contrasts"]["B_vs_A"]
    assert b["classification"] == "INCONCLUSIVE"
    assert b["seeds"][1]["status"] == "INCOMPLETE"
    assert b["seeds"][1]["missing_arms"] == ["A"]


def test_group_trace_tail_guards_have_exact_allowances_and_regressions():
    rs = synthetic_reports()
    for seed in (1, 2):
        rs[seed, "B"]["equal_group"]["rms"] *= 0.89
        rs[seed, "B"]["by_group"]["100"]["equal_history"]["rms"] += 0.010001
    b = m.development_screen(rs)["contrasts"]["B_vs_A"]
    assert b["classification"] == "INCONCLUSIVE"
    g = b["seeds"][0]["by_group"]["100"]
    assert g["limit"] == pytest.approx(0.11)
    assert not g["passed"]
    assert b["seeds"][0]["group_extremes"]["worst_regression"][
        "delta"
    ] == pytest.approx(0.010001)
    rs = synthetic_reports()
    boundary = 1e-11 + 2e-12
    rs[1, "B"]["trace_bins"]["zero"]["rms"] = boundary
    b = m.development_screen(rs)["contrasts"]["B_vs_A"]
    guard = b["seeds"][0]["guards"]["trace_bins.zero.rms"]
    assert guard["limit"] == pytest.approx(1.2e-11)
    assert guard["passed"]
    rs[1, "B"]["trace_bins"]["zero"]["rms"] = np.nextafter(boundary, np.inf)
    assert not m.development_screen(rs)["contrasts"]["B_vs_A"]["seeds"][0]["guards"][
        "trace_bins.zero.rms"
    ]["passed"]


def test_c_requires_strict_a_weighted_gain_and_d_both_inventory_gains():
    rs = synthetic_reports()
    for seed in (1, 2):
        rs[seed, "C"]["equal_group"]["rms"] *= 0.89
    c = m.development_screen(rs)["contrasts"]["C_vs_B"]
    assert c["classification"] != "FAVORABLE"
    for seed in (1, 2):
        rs[seed, "C"]["A_weighted"]["pooled"]["rms"] *= 0.99
        rs[seed, "D"] = copy.deepcopy(rs[seed, "C"])
        for inventory in ("B", "Q"):
            rs[seed, "D"]["constraints"][inventory]["absolute"]["quantiles"]["p99"] *= (
                0.89
            )
    s = m.development_screen(rs)
    assert s["contrasts"]["C_vs_B"]["classification"] == "FAVORABLE"
    assert s["contrasts"]["D_vs_C"]["classification"] == "FAVORABLE"
    rs[2, "D"]["constraints"]["Ye"]["absolute"]["quantiles"]["max"] *= 1.11
    assert (
        m.development_screen(rs)["contrasts"]["D_vs_C"]["classification"] != "FAVORABLE"
    )


def test_invalid_or_changed_reference_population_is_not_empty_omission():
    rs = synthetic_reports()
    rs[1, "B"]["trace_bins"]["zero"]["count"] = 0
    rs[1, "B"]["trace_bins"]["zero"]["status"] = "EMPTY_POPULATION"
    s = m.development_screen(rs)
    guard = s["contrasts"]["B_vs_A"]["seeds"][0]["guards"]["trace_bins.zero.rms"]
    assert not guard["passed"] and guard["status"] == "POPULATION_MISMATCH"
    rs = synthetic_reports()
    rs[1, "B"]["numerical_status"] = "FAIL"
    assert (
        m.development_screen(rs)["contrasts"]["B_vs_A"]["classification"]
        == "INCONCLUSIVE"
    )


def test_public_sanitizers_are_recursive_nonmutating_and_preserve_evidence():
    rs = synthetic_reports()
    original = copy.deepcopy(rs[1, "A"])
    clean = m.sanitize_report(original)
    assert original == rs[1, "A"]
    assert "by_group" not in clean and "by_history" not in clean
    assert "worst_histories_rms" not in clean
    assert clean["worst_history_RMS_values"] == pytest.approx([0.1, 0.1])
    assert clean["trace_species"] == original["trace_species"]
    assert clean["group_rms"] == original["group_rms"]
    s = m.development_screen(rs)
    before = copy.deepcopy(s)
    public = m.sanitize_screen(s)
    assert s == before
    text = json.dumps(public, allow_nan=False)
    assert "by_group" not in text and "by_history" not in text
    assert '"group_id"' not in text and '"history_id"' not in text
    assert (
        public["contrasts"]["B_vs_A"]["seeds"][0]["group_extremes"]["worst_regression"][
            "delta"
        ]
        == 0
    )
    assert public["contrasts"]["B_vs_A"]["seeds"][0]["seed_index"] == 1


@pytest.mark.parametrize(
    "path",
    [
        "pooled.rms",
        "equal_group.rms",
        "A_weighted.pooled.rms",
        "A_weighted.equal_group.rms",
        "state_rms.quantiles.p99",
        "state_rms.quantiles.max",
        "A_weighted.state_rms.quantiles.p99",
        "A_weighted.state_rms.quantiles.max",
        "constraints.B.absolute.quantiles.p99",
        "constraints.B.absolute.quantiles.max",
        "constraints.Q.absolute.quantiles.p99",
        "constraints.Q.absolute.quantiles.max",
        "constraints.Ye.absolute.quantiles.p99",
        "constraints.Ye.absolute.quantiles.max",
    ],
)
def test_every_global_guard_uses_multiplicative_bound(path):
    rs = synthetic_reports()
    target = rs[1, "B"]
    keys = path.split(".")
    for key in keys[:-1]:
        target = target[key]
    control = target[keys[-1]]
    target[keys[-1]] = 1.10 * control
    seed = m.development_screen(rs)["contrasts"]["B_vs_A"]["seeds"][0]
    assert seed["guards"][path]["passed"]
    target[keys[-1]] = np.nextafter(1.10 * control, np.inf)
    seed = m.development_screen(rs)["contrasts"]["B_vs_A"]["seeds"][0]
    assert not seed["guards"][path]["passed"]


def test_empty_reference_trace_guards_are_explicit_omissions():
    d = data([[1.0, 2.0]])
    rs = {
        (seed, arm): report(d, d["Y"] + 0.1, arm) for seed in (1, 2) for arm in "ABCD"
    }
    s = m.development_screen(rs)
    seed = s["contrasts"]["B_vs_A"]["seeds"][0]
    g = seed["guards"]["trace_bins.zero.rms"]
    assert g["passed"] and g["status"] == "OMITTED_EMPTY_REFERENCE"
    assert g["control_count"] == 0 and g["candidate_count"] == 0
    assert seed["primary"]["above_floor_trace_rms"]["status"] == "UNDEFINED_METRIC"
    assert not seed["primary"]["above_floor_trace_rms"]["passed"]


def test_group_allowance_absolute_branch_and_species_allowance():
    rs = synthetic_reports()
    for arm in "AB":
        rs[1, arm]["by_group"]["100"]["equal_history"]["rms"] = 1e-6
    rs[1, "B"]["by_group"]["100"]["equal_history"]["rms"] = 1e-6 + 1e-5
    rs[1, "B"]["trace_species"][0]["rms"] = 1e-11 + 2e-12
    seed = m.development_screen(rs)["contrasts"]["B_vs_A"]["seeds"][0]
    assert seed["by_group"]["100"]["passed"]
    assert seed["by_group"]["100"]["limit"] == 1e-6 + 1e-5
    assert seed["trace_species"]["0"]["passed"]
    rs[1, "B"]["trace_species"][0]["rms"] = np.nextafter(1e-11 + 2e-12, np.inf)
    assert not m.development_screen(rs)["contrasts"]["B_vs_A"]["seeds"][0][
        "trace_species"
    ]["0"]["passed"]


def test_reporting_only_overflow_fails_and_sanitizes_failure_paths():
    # Native residual squares remain finite; reporting-relative squares overflow.
    d = data([[1.0, 0.0]], [7519], [9101])
    r = report(d, [[1.0, 1e150]])
    assert r["pooled"]["mse"] is not None
    assert r["floored_relative"]["rms"] is None
    assert r["numerical_status"] == "FAIL"
    assert "floored_relative" in r["numerical_failures"]
    bad = report(d, [[float("inf"), 0.0]])
    text = json.dumps(m.sanitize_report(bad), allow_nan=False)
    assert "7519" not in text and "9101" not in text
    assert "numerical_failures" in text


def test_a_comparison_floor_population_and_inputs_unchanged():
    f = 1e-30
    d = data([[1.0, 0.0, f / 2, f]])
    before = {key: value.copy() for key, value in d.items()}
    yh = d["Y"].copy()
    r = report(d, yh, "A")
    assert not r["floor_collisions"]["applied"]
    assert r["floor_collisions"]["reference_components"] == 3
    for key in d:
        np.testing.assert_array_equal(d[key], before[key])
    np.testing.assert_array_equal(yh, d["Y"])


def test_public_seed_evidence_has_counts_not_stable_group_pseudonyms():
    rs = synthetic_reports()
    private = m.development_screen(rs)
    public = m.sanitize_screen(private)
    seed = public["contrasts"]["B_vs_A"]["seeds"][0]
    assert "group_checks" not in seed
    assert seed["group_guard_counts"] == dict(total=2, passing=2, failing=0)
    assert len(private["contrasts"]["B_vs_A"]["seeds"][0]["by_group"]) == 2
    # Swapping the numeric IDs cannot leave stable ordering pseudonyms in
    # public per-group rows, even when their metrics are distinguishable.
    for r in rs.values():
        for table in (r["by_group"], r["A_weighted"]["by_group"]):
            table["100"], table["200"] = table.pop("200"), table.pop("100")
    assert m.sanitize_screen(m.development_screen(rs)) == public


def test_opposing_below_margin_seed_directions_remain_inconclusive():
    rs = synthetic_reports()
    rs[1, "B"]["equal_group"]["rms"] *= 0.95
    rs[2, "B"]["equal_group"]["rms"] *= 1.05
    b = m.development_screen(rs)["contrasts"]["B_vs_A"]
    assert not any(s["primary_passed"] for s in b["seeds"])
    assert b["seeds"][0]["primary"]["equal_group_rms"]["direction"] == "DECREASE"
    assert b["seeds"][1]["primary"]["equal_group_rms"]["direction"] == "INCREASE"
    assert b["classification"] == "INCONCLUSIVE"


def test_consistent_primary_regression_counts_against_tested_change():
    rs = synthetic_reports()
    for seed in (1, 2):
        rs[seed, "B"]["equal_group"]["rms"] *= 1.01
        rs[seed, "B"]["trace_bins"]["above_floor_trace"]["rms"] *= 1.01
    assert (
        m.development_screen(rs)["contrasts"]["B_vs_A"]["classification"]
        == "AGAINST_TESTED_CHANGE"
    )


def test_competing_c_primary_metrics_remain_inconclusive():
    rs = synthetic_reports()
    for seed in (1, 2):
        rs[seed, "C"]["equal_group"]["rms"] *= 0.95
        rs[seed, "C"]["A_weighted"]["pooled"]["rms"] *= 1.05
    assert (
        m.development_screen(rs)["contrasts"]["C_vs_B"]["classification"]
        == "INCONCLUSIVE"
    )
