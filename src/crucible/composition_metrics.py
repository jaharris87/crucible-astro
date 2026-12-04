"""Physical evidence and paired development screens for the D-046 protocol.

Native-Y root fields retain the 3A definitions. ``A_weighted`` applies the
same reductions to A*(Yhat-Y); group RMS is sqrt(mean of history MSEs), never
an average of history RMSs. All quantiles use linear sample interpolation.

Reproduction must use atol=1e-24 (rtol=1e-8) for RMS, p99 and max at
``trace_bins.<name>`` (the four TRACE_BINS), ``trace_species.<index>`` and
``decoded_cross_tab.<trace-name>.<decoded-name>``; the relative-error and
inventory paths keep their separately specified tolerances. These stricter
paths include both ``maximum`` and ``absolute.quantiles.max``. Counts,
statuses, null reasons, bin populations and emitted-output masks require
exact comparisons. Per-component exp masks belong to the retained arrays,
not this anonymous aggregate schema.

Reports retain numerical failures with full reference population counts and
JSON nulls for undefined/nonfinite reductions. They never discard bad predicted
rows. The caller must stop an attempt whose numerical_status is FAIL.
"""

import copy
import math

import numpy as np
import torch

from crucible import pca_reconstruction as pca

TRACE_BINS = ("zero", "below_floor", "floor_equal", "above_floor_trace")
_REFERENCE_BINS = (*TRACE_BINS, "at_or_above_trace")
_DECODED_BINS = (
    "zero",
    "positive_subnormal",
    "positive_normal_below_floor",
    "at_or_above_floor",
)


def _quantiles(values):
    values = np.asarray(values).ravel()
    if not np.isfinite(values).all():
        return dict(
            count=values.size,
            status="NONFINITE_VALUES",
            quantiles=None,
            null_reason="nonfinite values",
        )
    result = pca.quantiles(values)
    if not values.size:
        result["null_reason"] = "reference-defined empty population"
    elif not all(math.isfinite(value) for value in result["quantiles"].values()):
        result.update(
            status="NONFINITE_REDUCTION",
            quantiles=None,
            null_reason="quantile overflow",
        )
    return result


def _scalar(values):
    values = np.asarray(values).ravel()
    result = dict(
        count=values.size,
        status="OK",
        bias=None,
        mae=None,
        mse=None,
        rms=None,
        maximum=None,
        absolute=_quantiles(abs(values)),
    )
    if not values.size:
        result.update(
            status="EMPTY_POPULATION", null_reason="reference-defined empty population"
        )
        return result
    if not np.isfinite(values).all():
        result.update(status="NONFINITE_VALUES", null_reason="nonfinite residuals")
        return result
    bias, mae = values.mean(), abs(values).mean()
    mse = np.mean(values * values)
    if not np.isfinite([bias, mae, mse]).all():
        result.update(
            status="NONFINITE_REDUCTION", null_reason="residual reduction overflow"
        )
        return result
    result.update(
        bias=float(bias),
        mae=float(mae),
        mse=float(mse),
        rms=float(np.sqrt(mse)),
        maximum=float(abs(values).max()),
    )
    return result


def _weighted(error, histories, groups):
    if np.isfinite(error).all():
        result = pca.weighted_errors(error, histories, groups)
        if not len(error):
            result["null_reason"] = "reference-defined empty population"
            return result
        reductions = ("pooled", "equal_history", "equal_group")
        if all(
            math.isfinite(value) for key in reductions for value in result[key].values()
        ):
            for key in reductions:
                result[key]["maximum"] = result["maximum"]
            return result
        status, reason = "NONFINITE_REDUCTION", "weighted reduction overflow"
    else:
        status, reason = "NONFINITE_VALUES", "nonfinite residuals"
    n, k = error.shape
    return dict(
        rows=n,
        components=n * k,
        histories=len(np.unique(histories)),
        groups=len(np.unique(groups)),
        status=status,
        pooled=None,
        equal_history=None,
        equal_group=None,
        maximum=None,
        null_reason=reason,
    )


def _errors(error, histories, groups, *, details):
    report = _weighted(error, histories, groups)
    report["component_absolute"] = _quantiles(abs(error))
    report["state_rms"] = _quantiles(np.sqrt(np.mean(error * error, axis=1)))
    report["state_L1"] = _quantiles(abs(error).sum(axis=1))
    report["per_species"] = [dict(index=i, **_scalar(e)) for i, e in enumerate(error.T)]
    if not details:
        return report
    for key, ids in (("history", histories), ("group", groups)):
        report["by_" + key] = {
            str(int(identity)): _weighted(
                error[mask := ids == identity], histories[mask], groups[mask]
            )
            for identity in np.unique(ids)
        }
    by_h, by_g = report["by_history"], report["by_group"]
    for suffix, value in (
        ("rms", lambda r: _get(r, "pooled.rms")),
        ("max", lambda r: r["maximum"]),
    ):
        report["worst_histories_" + suffix] = sorted(
            by_h,
            key=lambda h: (
                -(value(by_h[h]) if value(by_h[h]) is not None else math.inf),
                int(h),
            ),
        )[:5]
    history_rms = [_get(r, "pooled.rms") for r in by_h.values()]
    group_rms = [_get(r, "equal_history.rms") for r in by_g.values()]
    report["history_rms"] = _quantiles(
        [np.nan if v is None else v for v in history_rms]
    )
    report["group_rms"] = _quantiles([np.nan if v is None else v for v in group_rms])
    return report


def _constraints(y, yhat, za):
    z, a = za.T
    b, q = y @ a, y @ z
    bhat, qhat = yhat @ a, yhat @ z
    valid_b = np.isfinite(bhat) & (bhat > 0)
    yehat = np.full(len(y), np.nan)
    np.divide(qhat, bhat, out=yehat, where=valid_b)
    valid_ye = valid_b & np.isfinite(qhat) & np.isfinite(yehat)
    # Ye uses the explicitly reported finite-positive-B population, as in 3A;
    # missing values remain visible through invalid_Ye and numerical_status.
    residual = yehat[valid_ye] - (q / b)[valid_ye]
    ye_report = _scalar(residual)
    if not valid_ye.any() and len(y):
        ye_report["null_reason"] = (
            "no valid predicted Ye; numerical failure, not empty reference"
        )
        ye_report["status"] = "INVALID_PREDICTION_POPULATION"
    ye_report.update(reference_count=len(y), invalid_count=int((~valid_ye).sum()))
    negative, large = yhat < 0, yhat < -1e-12
    weighted = (yhat - y) * a
    return dict(
        B=_scalar(bhat - b),
        B_relative=_scalar((bhat - b) / b),
        Q=_scalar(qhat - q),
        Ye=ye_report,
        invalid_B=int((bhat <= 0).sum()),
        nonfinite_B=int((~np.isfinite(bhat)).sum()),
        nonfinite_Q=int((~np.isfinite(qhat)).sum()),
        invalid_Ye=int((~valid_ye).sum()),
        out_of_range_Ye=int((valid_ye & ((yehat < 0) | (yehat > 1))).sum()),
        input_negative_components=int((y < 0).sum()),
        negative_components=int(negative.sum()),
        negative_states=int(negative.any(axis=1).sum()),
        large_negative_components=int(large.sum()),
        large_negative_states=int(large.any(axis=1).sum()),
        minimum=float(yhat.min()) if np.isfinite(yhat).all() else None,
        negative_magnitude=_quantiles(-yhat[negative]),
        A_weighted_rms=_scalar(weighted)["rms"],
        A_weighted_state_rms=_quantiles(np.sqrt(np.mean(weighted * weighted, axis=1))),
        A_weighted_state_L1=_quantiles(abs(weighted).sum(axis=1)),
    )


def _get(value, path):
    for key in path.split("."):
        if isinstance(value, list):
            value = value[int(key)]
        elif isinstance(value, dict):
            value = value.get(key)
        else:
            return None
    return value


def _json_ready(value):
    if isinstance(value, dict):
        return {str(k): _json_ready(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_ready(v) for v in value]
    if isinstance(value, np.generic):
        return value.item()
    return value


def _numerical_reductions(value, prefix=""):
    failures = []
    if isinstance(value, dict):
        if value.get("status") in {"NONFINITE_VALUES", "NONFINITE_REDUCTION"}:
            failures.append(prefix or "report")
        for key, item in value.items():
            failures.extend(_numerical_reductions(item, f"{prefix}.{key}".strip(".")))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            failures.extend(_numerical_reductions(item, f"{prefix}.{index}"))
    return failures


def physical_report(
    data, yhat, train_min, train_max, *, arm, floor, floor_mean, floor_scale
):
    """Report raw decoded composition without projection or dropped predictions.

    ``floor_mean`` and ``floor_scale`` are the frozen train-only mean/effective
    scale of log(max(Y,f)), used only to diagnose additional rounded collisions.
    Arm A retains the same reference populations, labelled as unapplied floor.
    Additional rounded collisions use the actual CPU float64 Torch encoder
    log/clamp/subtraction/division kernels, not NumPy logarithm ties.
    """
    y, yhat = np.asarray(data["Y"]), np.asarray(yhat)
    if y.ndim != 2 or not all(y.shape) or y.dtype != np.float64:
        raise ValueError("nonempty binary64 reference Y required")
    if not np.isfinite(y).all() or (y < 0).any():
        raise ValueError("finite nonnegative reference Y required")
    if yhat.shape != y.shape or yhat.dtype != np.float64:
        raise ValueError("binary64 prediction shape required")
    if arm not in "ABCD" or len(arm) != 1 or not (0 < floor < 1e-12):
        raise ValueError("invalid arm or floor")
    n, k = y.shape
    histories, groups = np.asarray(data["particle0"]), np.asarray(data["group"])
    for key in ("particle0", "group", "category", "T9", "rho"):
        if np.asarray(data[key]).shape != (n,):
            raise ValueError("metadata shape")
    za = np.asarray(data["species_Z_A"])
    if (
        za.shape != (k, 2)
        or not np.isfinite(za).all()
        or (za[:, 1] <= 0).any()
        or (za[:, 0] < 0).any()
        or (za[:, 0] > za[:, 1]).any()
        or (za != np.floor(za)).any()
    ):
        raise ValueError("invalid ordered nuclear Z/A")
    vectors = [np.asarray(v) for v in (train_min, train_max, floor_mean, floor_scale)]
    if any(v.shape != (k,) or not np.isfinite(v).all() for v in vectors):
        raise ValueError("invalid train-only diagnostic statistics")
    train_min, train_max, floor_mean, floor_scale = vectors
    if (train_min > train_max).any() or (floor_scale < 1).any():
        raise ValueError("invalid train-only envelope/scale")
    with np.errstate(over="ignore", invalid="ignore", divide="ignore", under="ignore"):
        b, q = y @ za[:, 1], y @ za[:, 0]
        ye = q / b
        if (
            not np.isfinite(b).all()
            or (b <= 0).any()
            or not np.isfinite(ye).all()
            or ((ye < 0) | (ye > 1)).any()
        ):
            raise ValueError("invalid reference inventory")
        error = yhat - y
        ae = error * za[:, 1]
        report = _errors(error, histories, groups, details=True)
        report.update(
            schema="crucible.composition.physical.v1", arm=arm, floor=float(floor)
        )
        report["A_weighted"] = _errors(ae, histories, groups, details=True)
        relative = abs(error) / np.maximum(y, 1e-12)
        report["floored_relative"] = dict(
            rms=_scalar(relative)["rms"],
            status=_scalar(relative)["status"],
            count=relative.size,
            absolute=_quantiles(relative),
            floor=1e-12,
            at_or_below_floor=int((y <= 1e-12).sum()),
        )
        report["abundance_bins"] = {
            name: dict(
                error=_scalar(error[mask]),
                absolute=_quantiles(abs(error[mask])),
                relative=_scalar(relative[mask]),
            )
            for name, mask in (
                ("zero", y == 0),
                ("tiny", (y > 0) & (y < 1e-12)),
                ("small", (y >= 1e-12) & (y < 1e-6)),
                ("large", y >= 1e-6),
            )
        }
        references = dict(
            zip(
                _REFERENCE_BINS,
                (
                    y == 0,
                    (y > 0) & (y < floor),
                    y == floor,
                    (y > floor) & (y < 1e-12),
                    y >= 1e-12,
                ),
                strict=True,
            )
        )
        report["trace_bins"] = {
            name: _scalar(error[mask]) for name, mask in references.items()
        }
        trace = (y > 0) & (y < 1e-12)
        report["trace_species"] = [
            dict(index=i, **_scalar(error[:, i][trace[:, i]])) for i in range(k)
        ]
        finite = np.isfinite(yhat)
        tiny = np.finfo(np.float64).tiny
        decoded = dict(
            zip(
                _DECODED_BINS,
                (
                    finite & (yhat == 0),
                    finite & (yhat > 0) & (yhat < tiny),
                    finite & (yhat >= tiny) & (yhat < floor),
                    finite & (yhat >= floor),
                ),
                strict=True,
            )
        )
        report["decoded_cross_tab"] = {
            name: {
                out: _scalar(error[mask & outmask]) for out, outmask in decoded.items()
            }
            for name, mask in references.items()
        }
        report["decoded_cross_tab_populations"] = {}
        for name, mask in references.items():
            reference_count = int(mask.sum())
            report["decoded_cross_tab_populations"][name] = dict(
                reference_count=reference_count,
                classified_count=int((mask & finite & (yhat >= 0)).sum()),
                invalid_prediction_count=int((mask & (~finite | (yhat < 0))).sum()),
            )
            for cell in report["decoded_cross_tab"][name].values():
                if cell["count"] == 0:
                    cell["null_reason"] = (
                        "reference-defined empty population"
                        if reference_count == 0
                        else "empty joint reference/decoded population; see invalid prediction count"
                    )
        zero, subfloor = finite & (yhat == 0), finite & (yhat > 0) & (yhat < floor)
        report["decoded"] = dict(
            component_evaluations=n * k,
            rows=n,
            zero_components=int(zero.sum()),
            zero_states=int(zero.any(axis=1).sum()),
            positive_reference_lost_to_underflow=int((zero & (y > 0)).sum()),
            positive_reference_loss_states=int((zero & (y > 0)).any(axis=1).sum()),
            zero_reference_positive_leakage=int(((y == 0) & finite & (yhat > 0)).sum()),
            positive_subnormal_components=int(decoded["positive_subnormal"].sum()),
            positive_subfloor_components=int(subfloor.sum()),
            positive_subfloor_states=int(subfloor.any(axis=1).sum()),
            positive_reference_retained_subfloor=int((subfloor & (y > 0)).sum()),
            nonfinite_components=int((~finite).sum()),
            nonfinite_states=int((~finite).any(axis=1).sum()),
            negative_components=int((yhat < 0).sum()),
            minimum=float(yhat.min()) if finite.all() else None,
            cross_tab_unclassified_components=int((~finite | (yhat < 0)).sum()),
        )
        # Rounding collisions concern the *executed encoder kernels*. Scalar
        # NumPy log may have a different final bit from vector Torch log.
        # Use equal-shaped CPU binary64 arrays for both sides of each test.
        with torch.no_grad():
            torch_y = torch.as_tensor(y, dtype=torch.float64, device="cpu")
            torch_mean = torch.as_tensor(floor_mean, dtype=torch.float64, device="cpu")
            torch_scale = torch.as_tensor(
                floor_scale, dtype=torch.float64, device="cpu"
            )
            log_floor = torch.log(torch.full_like(torch_y, floor))
            logarithms = torch.log(torch.clamp(torch_y, min=floor))
            standardized = (logarithms - torch_mean) / torch_scale
            floor_coordinate = (log_floor - torch_mean) / torch_scale
            log_ties = (logarithms == log_floor).numpy()
            standardized_ties = (standardized == floor_coordinate).numpy()
        collision_masks = dict(
            zero_components=y == 0,
            positive_below_components=(y > 0) & (y < floor),
            equal_components=y == floor,
            above_floor_log_components=(y > floor) & log_ties,
            above_floor_standardized_components=(y > floor) & standardized_ties,
        )
        collisions = (
            (y <= floor)
            | collision_masks["above_floor_log_components"]
            | collision_masks["above_floor_standardized_components"]
        )
        report["floor_collisions"] = dict(
            applied=arm != "A",
            reference_components=int((y <= floor).sum()),
            states_affected=int(collisions.any(axis=1).sum()),
            **{key: int(mask.sum()) for key, mask in collision_masks.items()},
            per_species=[
                dict(
                    index=i,
                    states_affected=int(collisions[:, i].sum()),
                    **{
                        key: int(mask[:, i].sum())
                        for key, mask in collision_masks.items()
                    },
                )
                for i in range(k)
            ],
        )
        report["constraints"] = _constraints(y, yhat, za)
        strata = {
            "category:" + str(c): np.asarray(data["category"]) == c
            for c in np.unique(data["category"])
        }
        for key, edges in (
            ("T9", (0, 1, 3, 5, np.inf)),
            ("rho", (0, 1e6, 1e8, np.inf)),
        ):
            for lo, hi in zip(edges[:-1], edges[1:], strict=True):
                strata[f"{key}:[{lo},{hi})"] = (np.asarray(data[key]) >= lo) & (
                    np.asarray(data[key]) < hi
                )
        outside = ((y < train_min) | (y > train_max)).any(axis=1)
        strata.update(envelope_inside=~outside, envelope_outside=outside)
        report["strata"] = {}
        for name, mask in strata.items():
            population = _errors(
                error[mask], histories[mask], groups[mask], details=False
            )
            population["A_weighted"] = _errors(
                ae[mask], histories[mask], groups[mask], details=False
            )
            population["constraints"] = (
                _constraints(y[mask], yhat[mask], za) if mask.any() else None
            )
            report["strata"][name] = population
        report["squared_error_underflows"] = int(
            ((error != 0) & np.isfinite(error) & (error * error == 0)).sum()
        )
        report["A_weighted_squared_error_underflows"] = int(
            ((ae != 0) & np.isfinite(ae) & (ae * ae == 0)).sum()
        )
    failures = _numerical_reductions(report)
    c = report["constraints"]
    for key in (
        "negative_components",
        "invalid_B",
        "nonfinite_B",
        "nonfinite_Q",
        "invalid_Ye",
        "out_of_range_Ye",
    ):
        if c[key]:
            failures.append("constraints." + key)
    if report["decoded"]["nonfinite_components"]:
        failures.append("decoded.nonfinite_components")
    report["numerical_failures"] = sorted(set(failures))
    report["numerical_status"] = "FAIL" if failures else "PASS"
    return _json_ready(report)


def _paired(
    control,
    candidate,
    *,
    factor=1.1,
    increment=0.0,
    improvement=False,
    strict=False,
    control_count=None,
    candidate_count=None,
):
    """One exact inequality with a signed remaining allowance (margin)."""
    result = dict(
        control=control,
        candidate=candidate,
        delta=None,
        percentage_delta=None,
        direction=None,
        limit=None,
        margin=None,
        passed=False,
        status="UNDEFINED_METRIC",
    )
    if control_count is not None or candidate_count is not None:
        result.update(control_count=control_count, candidate_count=candidate_count)
        if control_count != candidate_count:
            result["status"] = "POPULATION_MISMATCH"
            return result
        if control_count == 0:
            result.update(
                status="OMITTED_EMPTY_REFERENCE",
                passed=True,
                null_reason="reference-defined empty population",
            )
            return result
    if any(
        v is None or not isinstance(v, (int, float)) or not math.isfinite(v)
        for v in (control, candidate)
    ):
        return result
    delta = candidate - control
    limit = control + max(0.10 * control, increment) if increment else factor * control
    result.update(
        delta=delta,
        direction="DECREASE" if delta < 0 else "INCREASE" if delta > 0 else "UNCHANGED",
        percentage_delta=100 * delta / control if control > 0 else None,
        limit=limit,
        margin=limit - candidate,
        status="OK",
    )
    result["passed"] = bool(
        (not improvement or control > 0)
        and (candidate < limit if strict else candidate <= limit)
    )
    if improvement and control <= 0:
        result["status"] = "NO_POSITIVE_CONTROL"
    return result


def _numeric_leaves(value, prefix=""):
    result = {}
    if isinstance(value, dict):
        for key, item in value.items():
            result.update(_numeric_leaves(item, f"{prefix}.{key}".strip(".")))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            result.update(_numeric_leaves(item, f"{prefix}.{index}"))
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        result[prefix] = value
    elif value is None:
        result[prefix] = None
    return result


def _metric_deltas(control, candidate):
    a, b = _numeric_leaves(control), _numeric_leaves(candidate)
    result = {}
    for key in sorted(a.keys() | b.keys()):
        av, bv = a.get(key), b.get(key)
        valid = av is not None and bv is not None
        result[key] = dict(
            control=av,
            candidate=bv,
            delta=bv - av if valid else None,
            percentage_delta=100 * (bv - av) / av if valid and av > 0 else None,
        )
    return result


def _extremes(pairs, *, identity):
    populated = [
        (key, entry) for key, entry in pairs.items() if entry["delta"] is not None
    ]
    if not populated:
        return dict(
            count=len(pairs),
            maximum_control=None,
            maximum_candidate=None,
            worst_regression=None,
            null_reason="no defined paired metrics",
        )
    worst = sorted(populated, key=lambda kv: (-kv[1]["delta"], int(kv[0])))[0]
    return dict(
        count=len(pairs),
        maximum_control=max(v["control"] for _, v in populated),
        maximum_candidate=max(v["candidate"] for _, v in populated),
        worst_regression={identity: worst[0], **copy.deepcopy(worst[1])},
    )


def _screen_seed(reports, seed, control_arm, candidate_arm):
    result = dict(
        seed_index=seed,
        control_arm=control_arm,
        candidate_arm=candidate_arm,
        status="INCOMPLETE",
        missing_arms=[],
        primary={},
        guards={},
        by_group={},
        trace_species={},
        all_guards_pass=False,
        metrics={},
    )
    control, candidate = (
        reports.get((seed, control_arm)),
        reports.get((seed, candidate_arm)),
    )
    for arm, report in ((control_arm, control), (candidate_arm, candidate)):
        if report is None:
            result["missing_arms"].append(arm)
    if result["missing_arms"]:
        result["null_reason"] = "missing validation report; no complete paired evidence"
        return result
    result["status"] = "COMPLETE"
    result["numerical_status"] = dict(
        control=control.get("numerical_status"),
        candidate=candidate.get("numerical_status"),
    )
    result["numerical_failures"] = dict(
        control=control.get("numerical_failures", []),
        candidate=candidate.get("numerical_failures", []),
    )
    if any(r.get("numerical_status") != "PASS" for r in (control, candidate)):
        result["status"] = "NUMERICAL_FAILURE"
    result["reference_population"] = {
        key: dict(control=control.get(key), candidate=candidate.get(key))
        for key in ("rows", "components", "histories", "groups")
    }
    if any(
        v["control"] != v["candidate"] for v in result["reference_population"].values()
    ):
        result["status"] = "POPULATION_MISMATCH"
    result["metrics"] = _metric_deltas(control, candidate)

    def pair(path, **kwargs):
        return _paired(_get(control, path), _get(candidate, path), **kwargs)

    guards = result["guards"]
    for prefix in ("", "A_weighted."):
        for reduction in ("pooled", "equal_group"):
            path = prefix + reduction + ".rms"
            guards[path] = pair(path)
        for quantile in ("p99", "max"):
            path = prefix + "state_rms.quantiles." + quantile
            guards[path] = pair(path)
    for inventory in ("B", "Q", "Ye"):
        for quantile in ("p99", "max"):
            path = f"constraints.{inventory}.absolute.quantiles.{quantile}"
            guards[path] = pair(path)
    group_control, group_candidate = (
        control.get("by_group", {}),
        candidate.get("by_group", {}),
    )
    for group in sorted(group_control.keys() | group_candidate.keys(), key=int):
        value = _paired(
            _get(group_control.get(group), "equal_history.rms"),
            _get(group_candidate.get(group), "equal_history.rms"),
            increment=1e-5,
        )
        if group not in group_control or group not in group_candidate:
            value.update(passed=False, status="POPULATION_MISMATCH")
        value["A_weighted_rms"] = _paired(
            _get(control, f"A_weighted.by_group.{group}.equal_history.rms"),
            _get(candidate, f"A_weighted.by_group.{group}.equal_history.rms"),
        )
        for field in ("rows", "components", "histories"):
            if _get(group_control.get(group), field) != _get(
                group_candidate.get(group), field
            ):
                value.update(passed=False, status="POPULATION_MISMATCH")
        result["by_group"][group] = value
    if not result["by_group"]:
        guards["group_population"] = dict(
            passed=False, status="MISSING_REFERENCE_GROUPS"
        )
    result["group_extremes"] = _extremes(result["by_group"], identity="group_id")
    for name in TRACE_BINS:
        for metric in ("rms", "absolute.quantiles.p99"):
            path = f"trace_bins.{name}.{metric}"
            guards[path] = pair(
                path,
                increment=2e-12,
                control_count=_get(control, f"trace_bins.{name}.count"),
                candidate_count=_get(candidate, f"trace_bins.{name}.count"),
            )
    ca, cb = control.get("trace_species", []), candidate.get("trace_species", [])
    for index in range(max(len(ca), len(cb))):
        a = ca[index] if index < len(ca) else {}
        b = cb[index] if index < len(cb) else {}
        value = _paired(
            a.get("rms"),
            b.get("rms"),
            increment=2e-12,
            control_count=a.get("count"),
            candidate_count=b.get("count"),
        )
        if a.get("index") != b.get("index") or not a or not b:
            value.update(passed=False, status="POPULATION_MISMATCH")
        result["trace_species"][str(index)] = value
    if not result["trace_species"]:
        guards["trace_species_population"] = dict(
            passed=False, status="MISSING_REFERENCE_SPECIES"
        )
    result["trace_species_extremes"] = _extremes(
        result["trace_species"], identity="species_index"
    )
    primary = result["primary"]
    if candidate_arm == "B":
        primary["above_floor_trace_rms"] = pair(
            "trace_bins.above_floor_trace.rms", factor=0.9, improvement=True
        )
        primary["equal_group_rms"] = pair(
            "equal_group.rms", factor=0.9, improvement=True
        )
        guards["decoded.positive_reference_lost_to_underflow"] = pair(
            "decoded.positive_reference_lost_to_underflow", factor=1.0
        )
    elif candidate_arm == "C":
        primary["equal_group_rms"] = pair(
            "equal_group.rms", factor=0.9, improvement=True
        )
        primary["pooled_A_weighted_rms"] = pair(
            "A_weighted.pooled.rms", factor=1.0, improvement=True, strict=True
        )
    else:
        for inventory in ("B", "Q"):
            primary[inventory + "_p99"] = pair(
                f"constraints.{inventory}.absolute.quantiles.p99",
                factor=0.9,
                improvement=True,
            )
    if any(
        v.get("status") == "POPULATION_MISMATCH"
        for population in (guards, result["by_group"], result["trace_species"])
        for v in population.values()
    ):
        result["status"] = "POPULATION_MISMATCH"
    result["all_guards_pass"] = bool(
        result["status"] == "COMPLETE"
        and all(
            v["passed"]
            for population in (guards, result["by_group"], result["trace_species"])
            for v in population.values()
        )
    )
    result["primary_passed"] = (any if candidate_arm == "B" else all)(
        v["passed"] for v in primary.values()
    )
    return result


def development_screen(reports):
    """Describe three paired validation contrasts without selecting a model.

    Missing arms (absent keys or None) and numerical failures produce incomplete
    evidence. Individual seed records contain all numeric deltas and exact
    control/candidate/limit/margin values, including private group counterexamples.
    Both seeds must improve the *same* prespecified endpoint for B versus A.
    AGAINST_TESTED_CHANGE requires defined positive controls and no primary
    decrease on either seed. Opposing directions, gains below the proposed
    margin, or competing primary metrics remain INCONCLUSIVE.
    """
    result = dict(
        schema="crucible.composition.development-screen.v1",
        contrasts={},
        scope="reused validation groups; proposed development margins, not physical tolerances",
    )
    for candidate_arm, control_arm in (("B", "A"), ("C", "B"), ("D", "C")):
        seeds = [
            _screen_seed(reports, seed, control_arm, candidate_arm) for seed in (1, 2)
        ]
        same = []
        if all(s["status"] == "COMPLETE" for s in seeds):
            same = [
                name
                for name in seeds[0]["primary"]
                if all(s["primary"][name]["passed"] for s in seeds)
            ]
        primary = (
            bool(same)
            if candidate_arm == "B"
            else bool(same and len(same) == len(seeds[0]["primary"]))
        )
        classification = "INCONCLUSIVE"
        if primary and all(s["all_guards_pass"] for s in seeds):
            classification = "FAVORABLE"
        elif all(
            s["status"] == "COMPLETE"
            and all(
                p["status"] == "OK" and p["delta"] >= 0 for p in s["primary"].values()
            )
            for s in seeds
        ):
            classification = "AGAINST_TESTED_CHANGE"
        result["contrasts"][f"{candidate_arm}_vs_{control_arm}"] = dict(
            control_arm=control_arm,
            candidate_arm=candidate_arm,
            classification=classification,
            same_endpoint_improvements=same,
            seeds=seeds,
            limitation="two paired seeds on shared development groups; no physical qualification or later-phase authority",
        )
    return result


_PRIVATE_KEYS = {
    "by_history",
    "by_group",
    "worst_histories_rms",
    "worst_histories_max",
    "history_id",
    "group_id",
    "record_ids",
    "history_ids",
    "group_ids",
    "particle0",
    "row_arrays",
    "record_id",
    "paths",
}


def _sanitize(value):
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            if any(part in _PRIVATE_KEYS for part in key.split(".")) or key.startswith(
                "_private"
            ):
                continue
            result[key] = _sanitize(item)
        if "by_group" in value and "seed_index" in value:
            checks = list(value["by_group"].values())
            result["group_guard_counts"] = dict(
                total=len(checks),
                passing=sum(bool(v["passed"]) for v in checks),
                failing=sum(not v["passed"] for v in checks),
            )
        if "by_history" in value:
            histories = value["by_history"]
            for suffix, label, path in (
                ("rms", "RMS", "pooled.rms"),
                ("max", "maximum", "maximum"),
            ):
                result[f"worst_history_{label}_values"] = [
                    _get(histories.get(h), path)
                    for h in value.get("worst_histories_" + suffix, [])
                ]
        return result
    if isinstance(value, list):
        return [_sanitize(item) for item in value]
    if isinstance(value, str):
        parts = value.split(".")
        for index, part in enumerate(parts[:-1]):
            if part in {"by_history", "by_group"}:
                parts[index] = (
                    "history_detail" if part == "by_history" else "group_detail"
                )
                parts[index + 1] = "anonymous"
        return ".".join(parts)
    return copy.deepcopy(value)


def sanitize_report(report):
    """Return anonymous aggregates, preserving species and worst-history values."""
    return _sanitize(report)


def sanitize_screen(screen):
    """Retain per-seed limits/extremes/deltas while removing group/history IDs."""
    return _sanitize(screen)
