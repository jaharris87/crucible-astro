"""D-051 paired snapshot, physical, rate, and neighbor measurements."""

from math import sumprod

import numpy as np

from crucible import pca_reconstruction as pca
from crucible import rate_direction_metrics as rate
from crucible.rate_direction_campaign import _snapshot as frozen_snapshot
from crucible.rate_directions import require

ROLES = ("train", "validation")
ARMS = ("A", "B", "C", "D")
COOL = "T9:[-inf,1)"
LOW_DENSITY = "rho:[-inf,1000000.0)"
INTERSECTION = "T9<1 and rho<1e6"


def _compare(actual, expected, path):
    """Require exact support/schema and tolerant binary64 leaves."""
    if isinstance(expected, dict):
        require(
            isinstance(actual, dict) and actual.keys() == expected.keys(),
            f"D-049 aggregate fields differ at {path}",
        )
        for key, value in expected.items():
            _compare(actual[key], value, f"{path}.{key}")
    elif isinstance(expected, list):
        require(
            isinstance(actual, list) and len(actual) == len(expected),
            f"D-049 aggregate list length differs at {path}",
        )
        for i, (value, original) in enumerate(zip(actual, expected, strict=True)):
            _compare(value, original, f"{path}[{i}]")
    else:
        matched = (
            type(actual) is float
            and np.isclose(actual, expected, rtol=1e-10, atol=1e-15)
            if type(expected) is float
            else type(actual) is type(expected) and actual == expected
        )
        require(matched, f"D-049 aggregate differs at {path}")


def _rate_report(data, out, *, affine):
    values = rate.rate_measurements(data["fresh_rhs"], out.H)
    require(
        not (out.u[~values["nonzero"]] != 0).any(),
        "nonzero latent rate for zero target",
    )
    report, details = rate.rate_report(data, out.H, values, pca=affine)
    outward = (data["Y"] == 0) & (data["fresh_rhs"] < 0)
    report["original_outward_zero_components"] = int(outward.sum())
    report["original_outward_zero_rows"] = int(outward.any(axis=1).sum())
    return report, details, values


def reconcile_baseline(data, a_by_role, published_3a, published_d049, *, basis):
    """Recompute D-049's PCA32 reports from A before the single new fit."""
    require(
        set(data) == set(a_by_role) == set(ROLES), "sealed or missing benchmark role"
    )
    expected = published_d049["maps"]["PCA32"]
    for role in ROLES:
        d, out = data[role], a_by_role[role]
        snapshot, physical = frozen_snapshot(
            d, out.Yhat, published_3a["ranks"][role]["32"]
        )
        rates, _, values = _rate_report(d, out, affine=True)
        rates["max_PCA_orthogonality_residual_ratio"] = rate.pca_checks(
            d["fresh_rhs"], values["residual"], basis["components"][:32]
        )
        for name, measured in (
            ("snapshot", snapshot),
            ("physical", physical),
            ("rate", rates),
        ):
            _compare(measured, expected[role][name], f"PCA32.{role}.{name}")
    neighbors, _, _ = rate.neighbor_report(
        data["train"], data["validation"], a_by_role["train"], a_by_role["validation"]
    )
    _compare(neighbors, expected["neighbors"], "PCA32.neighbors")
    return dict(
        status="MATCHED",
        splits=list(ROLES),
        snapshot=True,
        physical=True,
        rate=True,
        validation_against_train_neighbors=True,
        relative_tolerance=1e-10,
        absolute_tolerance=1e-15,
    )


def _condition_masks(data):
    for name, edges in (
        ("T9", (-np.inf, 1, 3, 5, np.inf)),
        ("rho", (-np.inf, 1e6, 1e8, np.inf)),
    ):
        values = data[name]
        for lo, hi in zip(edges[:-1], edges[1:], strict=True):
            yield f"{name}:[{lo},{hi})", (lo <= values) & (values < hi)
    yield INTERSECTION, (data["T9"] < 1) & (data["rho"] < 1e6)


def _snapshot(data, out):
    y = data["Y"]
    error = out.Yhat - y
    require(np.isfinite(error).all(), "nonfinite native-Y reconstruction residual")
    peak = float(abs(error).max())
    weighted = pca.weighted_errors(
        error / (peak or 1), data["particle0"], data["group"]
    )
    weighted["maximum"] = peak
    for name in ("pooled", "equal_history", "equal_group"):
        summary = weighted[name]
        del summary["mse"]
        for field in ("bias", "mae", "rms"):
            summary[field] *= peak

    def stratum(values):
        absolute = abs(values)
        scale = float(absolute.max(initial=0))
        result = pca.scalar_errors(values / (scale or 1))
        for field in ("bias", "mae", "rms"):
            if result[field] is not None:
                result[field] *= scale
        result["absolute"] = pca.quantiles(absolute)
        return result

    return dict(
        weighted=weighted,
        species=[
            dict(id=species["id"], rms=float(rms))
            for species, rms in zip(
                data["metadata"]["ordered_species"], rate._rms(error.T), strict=True
            )
        ],
        abundance_bins={
            name: stratum(error[mask])
            for name, mask in pca.reference_abundance_masks(y)
        },
    )


def _moments(y, f, za):
    z, a = (column.tolist() for column in za.T)
    b, q, bdot, qdot = np.empty((4, len(y)))
    for i, (state, tangent) in enumerate(zip(y, f, strict=True)):
        state, tangent = state.tolist(), tangent.tolist()
        b[i], q[i] = sumprod(a, state), sumprod(z, state)
        bdot[i], qdot[i] = sumprod(a, tangent), sumprod(z, tangent)
    require(
        all(np.isfinite(v).all() for v in (b, q, bdot, qdot)),
        "nonfinite baryon or charge moment",
    )
    valid = b > 0
    ye, yedot = np.full(len(b), np.nan), np.full(len(b), np.nan)
    with np.errstate(over="ignore", invalid="ignore"):
        ye[valid] = q[valid] / b[valid]
        numerator = np.fromiter(
            (sumprod((1.0, -ye[i]), (qdot[i], bdot[i])) for i in np.flatnonzero(valid)),
            dtype=np.float64,
        )
        yedot[valid] = numerator / b[valid]
    require(
        np.isfinite(ye[valid]).all() and np.isfinite(yedot[valid]).all(),
        "nonfinite electron fraction moment for positive B",
    )
    return dict(B=b, Q=q, Ye=ye, Bdot=bdot, Qdot=qdot, Yedot=yedot)


def _affine_physical_pass(physical):
    return (
        physical["minimum"] >= -1e-12
        and not physical["invalid_B"]
        and not physical["invalid_Ye"]
        and not physical["out_of_range_Ye"]
        and physical["B"]["absolute"]["quantiles"]["max"] <= 1e-3
        and physical["Ye"]["absolute"]["quantiles"]["max"] <= 1e-3
    )


def _physical(data, out, decoded, reference, b0, *, constrained):
    physical = pca.constraint_errors(data["Y"], out.Yhat, data["species_Z_A"])
    physical["inventory"] = {
        name: {
            key: pca.quantiles(values[np.isfinite(values)])
            for key, values in moments.items()
            if key in ("B", "Q", "Ye")
        }
        for name, moments in (("input", reference), ("decoded", decoded))
    }
    if constrained:
        b, ye = decoded["B"], decoded["Ye"]
        limits = dict(
            nonnegative=not physical["negative_components"],
            positive_B=not physical["invalid_B"],
            carried_B=bool((abs(b - b0) <= 1e-12 * b0).all()),
            Ye_in_range=bool(((ye >= -1e-12) & (ye <= 1 + 1e-12)).all()),
        )
        require(all(limits.values()), "invalid constrained decoded composition")
        limits["Ye_error"] = bool((abs(ye - reference["Ye"]) <= 1e-3).all())
        physical["limits"] = limits
        physical["pass"] = all(limits.values())
    else:
        physical["pass"] = _affine_physical_pass(physical)
    return physical


def _scalar_reductions(error, mask, data):
    values = error[mask]
    if not len(values):
        return dict(
            count=0,
            histories=0,
            groups=0,
            nonzero_errors=0,
            bias=None,
            rms=None,
            p99_absolute=None,
            equal_history=None,
            equal_group=None,
        )
    peak = float(abs(values).max())
    energies = pca.weighted_errors(
        (values / (peak or 1))[:, None],
        data["particle0"][mask],
        data["group"][mask],
    )
    return dict(
        count=len(values),
        histories=energies["histories"],
        groups=energies["groups"],
        nonzero_errors=int(np.count_nonzero(values)),
        bias=float(rate._signed_mean(values)),
        rms=float(rate._rms(values)),
        p99_absolute=rate.distribution(abs(values))["quantiles"]["p99"],
        equal_history={
            field: peak * energies["equal_history"][field] for field in ("bias", "rms")
        },
        equal_group={
            field: peak * energies["equal_group"][field] for field in ("bias", "rms")
        },
    )


def _scalar_report(error, mask, data):
    valid = mask & np.isfinite(error)
    report = _scalar_reductions(error, valid, data)
    return dict(
        rows=int(mask.sum()),
        undefined_rows=int((mask & np.isnan(error)).sum()),
        unbounded_rows=int((mask & np.isinf(error)).sum()),
        **report,
    )


def _moment_report(data, reference, decoded, populations):
    error = {name: decoded[name] - values for name, values in reference.items()}
    require(
        not any(np.isinf(v).any() for v in error.values()),
        "unrepresentable physical-moment residual",
    )
    summary = {}
    for population, mask in populations.items():
        summary[population] = {}
        for name, values in reference.items():
            zero = mask & (values == 0)
            valid = zero & np.isfinite(decoded[name])
            summary[population][name] = dict(
                **_scalar_report(error[name], mask, data),
                zero_reference=dict(
                    **_scalar_report(error[name], zero, data),
                    zero_to_nonzero=int((valid & (decoded[name] != 0)).sum()),
                ),
            )
    return summary, error


def _json_array(values):
    return np.where(np.isfinite(values), values, None).tolist()


def _arm(data, out, audit, reference, *, constrained):
    y, f = data["Y"], data["fresh_rhs"]
    for name, array, shape in (
        ("Yhat", out.Yhat, y.shape),
        ("H", out.H, f.shape),
        ("z", out.z, (len(y), 32)),
        ("u", out.u, (len(y), 32)),
        *(
            (name, audit[name], (len(y),))
            for name in ("B0", "beta", "baryon_rate_residual")
        ),
    ):
        require(
            array.shape == shape and np.isfinite(array).all(),
            f"invalid {name} in arm measurement",
        )
    require((audit["B0"] > 0).all(), "invalid original B0 for arm measurement")

    rate_report, rate_detail, values = _rate_report(data, out, affine=not constrained)
    all_rows = np.ones(len(y), dtype=bool)
    populations = dict(pooled=all_rows, **dict(_condition_masks(data)))
    peak, scaled = rate._scaled(values["residual"])
    rate_report["conditions"][INTERSECTION] = rate._rate_population(
        populations[INTERSECTION], values, (peak, np.mean(scaled * scaled, axis=1))
    )
    for population in (rate_report["pooled"], *rate_report["conditions"].values()):
        eligible = population["directional_eligible"]
        population["cosine_attainment"] = (
            population["cosine_ge_0_8"] / eligible if eligible else None
        )
    rate_report["beta"] = rate.distribution(audit["beta"])
    rate_report["baryon_rate_residual"] = _scalar_report(
        audit["baryon_rate_residual"], all_rows, data
    )

    decoded = _moments(out.Yhat, out.H, data["species_Z_A"])
    moments, moment_errors = _moment_report(data, reference, decoded, populations)
    report = dict(
        attempted_rows=len(y),
        measured_rows=len(y),
        snapshot=_snapshot(data, out),
        physical=_physical(
            data, out, decoded, reference, audit["B0"], constrained=constrained
        ),
        moments=moments,
        rate=rate_report,
    )
    paired = dict(
        snapshot_native_Y_RMS=rate._rms(out.Yhat - y),
        rate_native_RMS=rate._rms(values["residual"]),
        relative_rate_L=values["L"],
        **{
            f"absolute_{name}_error": abs(error)
            for name, error in moment_errors.items()
        },
    )
    return (
        report,
        dict(
            rate=rate_detail,
            signed_moment_errors={
                name: _json_array(error) for name, error in moment_errors.items()
            },
        ),
        paired,
    )


def _contrast(data, paired, arms, *, interaction):
    public, private = {}, {}
    all_rows = np.ones(len(data["Y"]), dtype=bool)
    groups = rate._by_identity(data["group"])
    for name in paired[arms[0]]:
        inputs = [paired[arm][name] for arm in arms]
        defined = np.isfinite(inputs).all(axis=0)
        # Inf - Inf is undefined, so preserve each arm's overflow in the rate
        # evidence and record the lost joint support here.
        unbounded = np.isinf(inputs).any(axis=0) & ~np.isnan(inputs).any(axis=0)
        difference = np.full(len(all_rows), np.nan)
        difference[unbounded] = np.inf
        with np.errstate(over="ignore", invalid="ignore"):
            delta = inputs[0][defined] - inputs[1][defined]
            if interaction:
                delta -= inputs[2][defined] - inputs[3][defined]
        require(np.isfinite(delta).all(), "unrepresentable paired error contrast")
        difference[defined] = delta
        public[name] = _scalar_report(difference, all_rows, data)
        private[name] = dict(
            paired_differences=_json_array(difference),
            unbounded_indices=np.flatnonzero(unbounded).tolist(),
            by_group={
                key: _scalar_report(difference, mask, data)
                for key, mask in groups.items()
            },
        )
    return public, private


def _basis_neighbors(data, arms, audit, names):
    train, val = (data[role] for role in ROLES)
    first, second = names
    for role in ROLES:
        for field in ("z", "u"):
            require(
                np.array_equal(
                    getattr(arms[first][role], field),
                    getattr(arms[second][role], field),
                ),
                f"{first}/{second} {field} differs in {role}",
            )
    reports, by_group, matches = rate.neighbor_report(
        train, val, arms[first]["train"], arms[first]["validation"]
    )
    q, r = matches["query"], matches["reference"]
    decoded = {
        arm: rate.pair_values(arms[arm]["validation"].H[q], arms[arm]["train"].H[r])
        for arm in names
    }
    b0_delta = abs(audit[first]["validation"]["B0"][q] - audit[first]["train"]["B0"][r])

    def supplementary(selected):
        return dict(
            decoded={
                arm: rate._pair_report(values, selected)
                for arm, values in decoded.items()
            },
            absolute_delta_B0=rate.distribution(b0_delta[selected]),
        )

    public = {**reports, **supplementary(np.ones(len(q), dtype=bool))}
    each_group = {
        key: {**by_group[key], **supplementary(mask[q])}
        for key, mask in rate._by_identity(val["group"]).items()
    }
    detail = dict(
        by_group=each_group,
        pairs={
            **{key: _json_array(values) for key, values in matches.items()},
            "query_record": val["record_id"][q].tolist(),
            "reference_record": train["record_id"][r].tolist(),
            "absolute_delta_B0": b0_delta.tolist(),
            **{
                f"decoded_{arm}_{key}": _json_array(values)
                for arm, space in decoded.items()
                for key, values in space.items()
            },
        },
    )
    return public, detail, (matches, decoded, b0_delta)


def _common_neighbors(left, right):
    left_matches, _, _ = left
    right_matches, _, _ = right
    _, il, ir = np.intersect1d(
        left_matches["query"],
        right_matches["query"],
        assume_unique=True,
        return_indices=True,
    )
    common = dict(
        queries=len(il),
        same_training_reference=int(
            (left_matches["reference"][il] == right_matches["reference"][ir]).sum()
        ),
        matching_unit="validation query; training reference selected by each basis",
    )
    for label, (matches, decoded, b0_delta), indices in (
        ("AB", left, il),
        ("CD", right, ir),
    ):
        mask = np.zeros(len(matches["query"]), dtype=bool)
        mask[indices] = True
        common[label] = dict(
            native=rate._pair_report(
                {
                    key.removeprefix("native_"): v
                    for key, v in matches.items()
                    if key.startswith("native_")
                },
                mask,
            ),
            latent=rate._pair_report(
                {
                    key.removeprefix("latent_"): v
                    for key, v in matches.items()
                    if key.startswith("latent_")
                },
                mask,
            ),
            decoded={
                arm: rate._pair_report(values, mask) for arm, values in decoded.items()
            },
            absolute_delta_B0=rate.distribution(b0_delta[indices]),
        )
    return common


def _quantile(population, name):
    return (population["L"]["quantiles"] or {}).get(name)


def _at_most(actual, limit):
    return actual is not None and limit is not None and actual <= limit


def _within(actual, reference, factor):
    return _at_most(actual, None if reference is None else factor * reference)


def _screens(measurements, neighbors):
    a, b, d = (measurements[name]["validation"] for name in ("A", "B", "D"))
    snapshot = {
        name: _within(
            d["snapshot"]["weighted"][name]["rms"],
            b["snapshot"]["weighted"][name]["rms"],
            1.10,
        )
        for name in ("pooled", "equal_group")
    }
    physical = {name: row["physical"]["pass"] for name, row in (("B", b), ("D", d))}
    rates = d["rate"]["pooled"]
    m = rates["M"]["value"]
    worst = rates["worst_group_mean_L"]["value"]
    rate_checks = dict(
        group_coverage=rates["contributing_groups"] == rates["eligible_groups"],
        bounded_relative=rates["L"].get("unbounded", 0)
        == rates["gain"].get("unbounded", 0)
        == 0,
        M=_at_most(m, 0.5),
        p90_L=_at_most(_quantile(rates, "p90"), 1),
        worst_group_L=_at_most(worst, 1),
        cosine_attainment=bool(
            rates["cosine_attainment"] is not None and rates["cosine_attainment"] >= 0.9
        ),
    )
    for name, arm in (("A", a), ("B", b)):
        control = arm["rate"]["pooled"]
        control_m = control["M"]["value"]
        rate_checks[f"strictly_smaller_M_vs_{name}"] = (
            m is not None and control_m is not None and m < control_m
        )
        rate_checks[f"M_reduction_20_percent_vs_{name}"] = _within(m, control_m, 0.80)
        rate_checks[f"p99_L_vs_{name}"] = _at_most(
            _quantile(rates, "p99"), _quantile(control, "p99")
        )
        rate_checks[f"worst_group_L_vs_{name}"] = _at_most(
            worst, control["worst_group_mean_L"]["value"]
        )
        for label, key in (("cool", COOL), ("low_density", LOW_DENSITY)):
            population, reference = (row["rate"]["conditions"][key] for row in (d, arm))
            rate_checks[f"{label}_p90_L_vs_{name}"] = (
                population["directional_eligible"] > 0
                and reference["directional_eligible"] > 0
                and _within(
                    _quantile(population, "p90"), _quantile(reference, "p90"), 0.90
                )
            )
    for name in ("Qdot", "Yedot"):
        obs_d, obs_b = (row["moments"]["pooled"][name] for row in (d, b))
        group_d, group_b = (obs["equal_group"] for obs in (obs_d, obs_b))
        rate_checks[f"{name}_equal_group_RMS_vs_B"] = (
            group_d is not None
            and group_b is not None
            and _within(group_d["rms"], group_b["rms"], 1.10)
            and (group_b["rms"] != 0 or obs_d["nonzero_errors"] == 0)
        )
    different = neighbors["latent"]["materially_different_fraction"]
    nearest = dict(
        matched_fraction=neighbors["matched_fraction"] >= 0.5,
        group_coverage=neighbors["groups_with_matches"] == neighbors["eligible_groups"],
        latent_disagreement=_at_most(different, 0.1),
    )
    snapshot_pass, physical_pass, rate_pass, neighbor_pass = (
        all(checks.values()) for checks in (snapshot, physical, rate_checks, nearest)
    )
    representation = snapshot_pass and physical_pass and rate_pass
    return dict(
        snapshot=dict(passed=snapshot_pass, checks=snapshot),
        physical=dict(passed=physical_pass, checks=physical),
        rate=dict(passed=rate_pass, checks=rate_checks),
        near_neighbor=dict(
            passed=neighbor_pass,
            checks=nearest,
            support="SUFFICIENT"
            if nearest["matched_fraction"] and nearest["group_coverage"]
            else "INCONCLUSIVE",
        ),
        finite_representation=representation,
        eligible_to_recommend_separate_learned_RHS_protocol=representation
        and neighbor_pass,
    )


def evaluate(data, arms, *, audit):
    """Return allowlisted public aggregates and private identified detail."""
    require(set(data) == set(ROLES), "sealed or missing benchmark role")
    require(set(arms) == set(audit) == set(ARMS), "incomplete four-arm measurement")
    reference = {
        role: _moments(row["Y"], row["fresh_rhs"], row["species_Z_A"])
        for role, row in data.items()
    }
    require(
        all((moments["B"] > 0).all() for moments in reference.values()),
        "invalid reference baryon inventory",
    )
    maps, details, paired = {}, {}, {role: {} for role in ROLES}
    for name in ARMS:
        require(set(arms[name]) == set(audit[name]) == set(ROLES), "invalid arm roles")
        maps[name], details[name] = {}, {}
        for role in ROLES:
            maps[name][role], details[name][role], paired[role][name] = _arm(
                data[role],
                arms[name][role],
                audit[name][role],
                reference[role],
                constrained=name in ("B", "D"),
            )

    contrasts, contrast_detail = {}, {}
    for label, names in (
        ("B-A", ("B", "A")),
        ("D-C", ("D", "C")),
        ("C-A", ("C", "A")),
        ("D-B", ("D", "B")),
        ("(D-C)-(B-A)", ("D", "C", "B", "A")),
    ):
        interaction = len(names) == 4
        contrasts[label] = {
            "effect": "interaction" if interaction else "paired_difference"
        }
        contrast_detail[label] = {}
        for role in ROLES:
            contrasts[label][role], contrast_detail[label][role] = _contrast(
                data[role], paired[role], names, interaction=interaction
            )

    ab, ab_detail, ab_matched = _basis_neighbors(data, arms, audit, ("A", "B"))
    cd, cd_detail, cd_matched = _basis_neighbors(data, arms, audit, ("C", "D"))
    public = dict(
        arms=maps,
        contrasts=contrasts,
        neighbors=dict(
            AB=ab, CD=cd, common_queries=_common_neighbors(ab_matched, cd_matched)
        ),
        validation_screens=_screens(maps, cd),
    )
    private = dict(
        arms=details,
        contrasts=contrast_detail,
        neighbors=dict(AB=ab_detail, CD=cd_detail),
    )
    return public, private
