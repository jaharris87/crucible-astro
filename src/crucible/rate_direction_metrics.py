"""D-049 native rate and conditioned neighbor reductions."""

from fractions import Fraction
from math import fsum
from statistics import mean

import numpy as np

from crucible.rate_directions import require


def _scaled(values):
    peak = np.max(np.abs(values), axis=-1)
    return peak, values / np.where(peak == 0, 1, peak)[..., None]


def norm_parts(values):
    peak, scaled = _scaled(values)
    return peak, np.sqrt(np.sum(scaled * scaled, axis=-1)), scaled


def norm_ratio(numerator, denominator):
    """Compute a norm ratio without rounding either norm to zero or infinity."""
    high, nh, _ = norm_parts(numerator)
    low, nl, _ = norm_parts(denominator)
    require((low > 0).all(), "zero norm ratio denominator")
    hm, he = np.frexp(high)
    lm, le = np.frexp(low)
    with np.errstate(over="ignore", under="ignore"):
        return np.ldexp((hm * nh) / (lm * nl), he - le)


def _magnitudes(values):
    peak, norm, _ = norm_parts(values)
    with np.errstate(over="ignore"):
        return peak * norm


def _angle(left, right):
    _, ln, l_scaled = norm_parts(left)
    _, rn, r_scaled = norm_parts(right)
    return np.clip(
        ((l_scaled / ln[:, None]) * (r_scaled / rn[:, None])).sum(axis=1), -1, 1
    )


def _signed_mean(values):
    try:
        return fsum(values) / len(values)
    except OverflowError:
        # The sum can overflow even though the mean is always representable.
        return mean(values.tolist())


def _rms(values):
    peak, scaled = _scaled(values)
    return peak * np.sqrt(np.mean(scaled * scaled, axis=-1))


def _nonnegative_mean(values):
    if np.isposinf(values).any():
        return np.inf
    peak, scaled = _scaled(np.asarray(values))
    return float(peak * scaled.mean())


def distribution(values):
    """Linear sample quantiles extended to explicit positive overflow."""
    values = np.sort(values)
    if not len(values):
        return {"count": 0, "status": "EMPTY_POPULATION", "quantiles": None}
    overflow = int(np.isposinf(values).sum())
    require(
        np.isfinite(values[:-overflow] if overflow else values).all(),
        "invalid distribution",
    )
    finite = values[: len(values) - overflow]
    quantiles = {}
    for name, p in (("p50", 0.5), ("p90", 0.9), ("p99", 0.99), ("max", 1)):
        index = p * (len(values) - 1)
        lo, hi = int(np.floor(index)), int(np.ceil(index))
        if hi >= len(finite):
            quantiles[name] = None
        elif lo == hi or values[lo] == values[hi]:
            quantiles[name] = float(values[lo])
        else:
            # Round once so interpolation preserves subnormal values and cannot
            # overflow when finite endpoints have opposite signs.
            left, right = Fraction(float(values[lo])), Fraction(float(values[hi]))
            quantiles[name] = float(left + Fraction(index - lo) * (right - left))
    return dict(
        count=len(values),
        status="UNBOUNDED" if overflow else "OK",
        unbounded=overflow,
        quantiles=quantiles,
    )


def _relative_mean(values):
    if not len(values):
        return {"value": None, "status": "NO_NONZERO_REFERENCE"}
    mean = _nonnegative_mean(values)
    return {
        "value": float(mean) if np.isfinite(mean) else None,
        "status": "OK" if np.isfinite(mean) else "UNBOUNDED",
    }


def pca_checks(rate, residual, basis):
    nonzero = (rate != 0).any(axis=1)
    if not nonzero.any():
        return 0.0
    normality = norm_ratio(residual[nonzero] @ basis.T, rate[nonzero])
    maximum = float(normality.max())
    require(maximum <= 1e-12, "PCA residual orthogonality failure")
    return maximum


def rate_measurements(rate, h):
    with np.errstate(over="ignore", invalid="ignore"):
        residual = h - rate
    require(np.isfinite(residual).all(), "nonfinite native rate residual")
    nonzero = (rate != 0).any(axis=1)
    h_nonzero = (h != 0).any(axis=1)
    require(not h_nonzero[~nonzero].any(), "nonzero decoded rate for zero target")
    both = nonzero & h_nonzero
    rel = np.full(len(rate), np.nan)
    gain = np.full(len(rate), np.nan)
    cosine = np.full(len(rate), np.nan)
    rel[nonzero] = norm_ratio(residual[nonzero], rate[nonzero])
    gain[nonzero] = norm_ratio(h[nonzero], rate[nonzero])
    cosine[both] = _angle(h[both], rate[both])
    gate_cosine = np.where(nonzero & ~h_nonzero, 0.0, cosine)
    return dict(
        residual=residual,
        nonzero=nonzero,
        h_nonzero=h_nonzero,
        L=rel,
        gain=gain,
        cosine=cosine,
        gate_cosine=gate_cosine,
    )


def _native_rms(values, mask, weights=None):
    peaks, q = values
    peak = np.max(peaks[mask])
    terms = q[mask] * (peaks[mask] / (peak if peak else 1)) ** 2
    mean = terms.mean() if weights is None else np.average(terms, weights=weights)
    return float(peak * np.sqrt(mean))


def _rate_population(mask, metrics, values):
    nz = mask & metrics["nonzero"]
    cosine = metrics["cosine"][nz & metrics["h_nonzero"]]
    gate_cosine = metrics["gate_cosine"][nz]
    return dict(
        rows=int(mask.sum()),
        native_rms=_native_rms(values, mask) if mask.any() else None,
        directional_contributors=int(nz.sum()),
        directional_eligible=int(nz.sum()),
        zero_F=int((mask & ~metrics["nonzero"]).sum()),
        complete_loss=int((nz & ~metrics["h_nonzero"]).sum()),
        cosine_defined_rows=len(cosine),
        cosine_ge_0_8=int((gate_cosine >= 0.8).sum()),
        L=distribution(metrics["L"][nz]),
        gain=distribution(metrics["gain"][nz]),
        cosine=distribution(cosine),
        gate_cosine=distribution(gate_cosine),
        mean_L=_relative_mean(metrics["L"][nz]),
        status="OK" if mask.any() else "EMPTY_POPULATION",
    )


def _by_identity(identities):
    return {int(key): identities == key for key in np.unique(identities)}


def _worst(rows, field):
    def order(key):
        row = rows[key]
        if field == "mean_L":
            metric = row[field]
            value = np.inf if metric["status"] == "UNBOUNDED" else metric["value"]
        else:
            value = row[field]
        return (value is None, -value if value is not None else 0, key)

    return sorted(rows, key=order)[:5]


def rate_report(data, h, metrics, *, pca):
    f = data["fresh_rhs"]
    error = metrics["residual"]
    peaks, scaled = _scaled(error)
    values = peaks, np.mean(scaled * scaled, axis=1)
    all_rows = np.ones(len(f), dtype=bool)
    pooled = _rate_population(all_rows, metrics, values)
    pooled["bias"] = _signed_mean(error.ravel())
    pooled["maximum"] = float(peaks.max())
    if pca:
        nz = metrics["nonzero"]
        pooled["retained_squared_norm_fraction"] = distribution(
            metrics["gain"][nz] ** 2
        )
    histories, groups = data["particle0"], data["group"]
    by_history, by_group, histories_in_group = {}, {}, {}
    history_weights = np.empty(len(f))
    group_weights = np.empty(len(f))
    for key, mask in _by_identity(histories).items():
        group = np.unique(groups[mask])
        require(len(group) == 1, "history crosses groups")
        histories_in_group.setdefault(int(group[0]), []).append(key)
        by_history[key] = _rate_population(mask, metrics, values)
        history_weights[mask] = 1 / mask.sum()
    group_l = []
    for key, mask in _by_identity(groups).items():
        group_histories = histories_in_group[key]
        group_weights[mask] = history_weights[mask] / len(group_histories)
        row = _rate_population(mask, metrics, values)
        row["pooled_native_rms"] = row["native_rms"]
        row["pooled_mean_L"] = row["mean_L"]
        row["native_rms"] = _native_rms(values, mask, history_weights[mask])
        means = [by_history[k]["mean_L"] for k in group_histories]
        contributed = [m for m in means if m["status"] != "NO_NONZERO_REFERENCE"]
        rates = [
            np.inf if m["status"] == "UNBOUNDED" else m["value"] for m in contributed
        ]
        row["mean_L"] = _relative_mean(rates)
        row["contributing_histories"] = len(contributed)
        row["eligible_histories"] = len(group_histories)
        if rates:
            group_l.append(_nonnegative_mean(rates))
        by_group[key] = row
    pooled["equal_history_rms"] = _native_rms(values, all_rows, history_weights)
    pooled["equal_group_rms"] = _native_rms(values, all_rows, group_weights)
    pooled["contributing_groups"] = len(group_l)
    pooled["eligible_groups"] = len(by_group)
    pooled["M"] = _relative_mean(group_l)
    worst_groups_l = _worst(by_group, "mean_L")
    pooled["worst_group_mean_L"] = by_group[worst_groups_l[0]]["mean_L"]
    species = [
        dict(
            id=element["id"],
            reference_rms=float(ref),
            residual_rms=float(rms),
            bias=float(bias),
            maximum=float(maximum),
            sign_reversal=int(rev),
            zero_to_nonzero=int(leak),
            nonzero_to_zero=int(loss),
        )
        for element, ref, rms, bias, maximum, rev, leak, loss in zip(
            data["metadata"]["ordered_species"],
            _rms(f.T),
            _rms(error.T),
            map(_signed_mean, error.T),
            abs(error).max(axis=0),
            (((f < 0) & (h > 0)) | ((f > 0) & (h < 0))).sum(axis=0),
            ((f == 0) & (h != 0)).sum(axis=0),
            ((f != 0) & (h == 0)).sum(axis=0),
            strict=True,
        )
    ]
    for counter in ("sign_reversal", "zero_to_nonzero", "nonzero_to_zero"):
        pooled[counter] = sum(row[counter] for row in species)
    strata = {}
    for key, edges in (
        ("T9", (-np.inf, 1, 3, 5, np.inf)),
        ("rho", (-np.inf, 1e6, 1e8, np.inf)),
    ):
        for lo, hi in zip(edges[:-1], edges[1:], strict=True):
            v = data[key]
            strata[f"{key}:[{lo},{hi})"] = _rate_population(
                (v >= lo) & (v < hi), metrics, values
            )
    worst_ids = {
        "history_rms": _worst(by_history, "native_rms"),
        "history_L": _worst(by_history, "mean_L"),
        "group_rms": _worst(by_group, "native_rms"),
        "group_L": worst_groups_l,
    }
    worst = {
        kind: [(by_history if kind.startswith("history") else by_group)[i] for i in ids]
        for kind, ids in worst_ids.items()
    }
    worst["species_rms"] = sorted(species, key=lambda row: -row["residual_rms"])[:5]
    report = dict(pooled=pooled, species=species, conditions=strata, worst=worst)
    return report, dict(history=by_history, group=by_group, worst_identities=worst_ids)


def train_distance_scales(train_z):
    constant = (train_z == train_z[0]).all(axis=0)
    center = train_z.min(axis=0) / 2 + train_z.max(axis=0) / 2
    scale, normalized = _scaled((train_z - center).T)
    std = scale * normalized.std(axis=1, ddof=0)
    std[constant] = 0
    require(
        np.isfinite(std).all() and (std[~constant] > 0).all(),
        "invalid latent distance scale",
    )
    return std


def _condition_log_ratio(query, reference):
    # Ratios outside the representable range cannot pass the condition window.
    with np.errstate(over="ignore", under="ignore", divide="ignore"):
        return abs(np.log10(query / reference))


def find_neighbors(train, val, train_z, val_z):
    std = train_distance_scales(train_z)
    varying = std > 0
    positive = (train["T9"] > 0) & (train["rho"] > 0)
    reference = np.flatnonzero(positive)
    no_condition = np.zeros(len(val_z), dtype=bool)
    no_neighbor = np.zeros_like(no_condition)
    matched = []
    for i, z in enumerate(val_z):
        if val["T9"][i] == 0:
            continue
        dt = _condition_log_ratio(val["T9"][i], train["T9"][reference])
        drho = _condition_log_ratio(val["rho"][i], train["rho"][reference])
        eligible = (
            (dt <= 0.05)
            & (drho <= 0.10)
            & (train["group"][reference] != val["group"][i])
            & (train["particle0"][reference] != val["particle0"][i])
        )
        if not eligible.any():
            no_condition[i] = True
            continue
        candidates = reference[eligible]
        same_constants = (train_z[candidates][:, ~varying] == z[~varying]).all(axis=1)
        selected = candidates[same_constants]
        if not len(selected):
            no_neighbor[i] = True
            continue
        if varying.any():
            with np.errstate(over="ignore"):
                delta = (train_z[selected][:, varying] - z[varying]) / std[varying]
            distance = np.full(len(selected), np.inf)
            finite = np.isfinite(delta).all(axis=1)
            distance[finite] = _rms(delta[finite])
        else:
            distance = np.zeros(len(selected))
        best = int(np.argmin(distance))  # candidate order is training membership order
        if distance[best] > 0.25:
            no_neighbor[i] = True
            continue
        position = np.flatnonzero(eligible)[same_constants][best]
        matched.append(
            (i, selected[best], distance[best], dt[position], drho[position])
        )
    pairs = np.array(matched, dtype=np.float64).reshape(-1, 5)
    return dict(
        query=pairs[:, 0].astype(np.int64),
        reference=pairs[:, 1].astype(np.int64),
        distance=pairs[:, 2],
        abs_log10_T9_ratio=pairs[:, 3],
        abs_log10_rho_ratio=pairs[:, 4],
        no_condition=no_condition,
        no_neighbor=no_neighbor,
        train_std=std,
    )


def pair_values(query, reference):
    scale = np.maximum(abs(query).max(axis=1), abs(reference).max(axis=1))
    safe_scale = np.where(scale == 0, 1, scale)[:, None]
    left, right = query / safe_scale, reference / safe_scale
    denominator = np.maximum(_magnitudes(left), _magnitudes(right))
    disagreement = _magnitudes(left - right) / np.where(
        denominator == 0, 1, denominator
    )
    both = (query != 0).any(axis=1) & (reference != 0).any(axis=1)
    angle = np.full(len(query), np.nan)
    angle[both] = np.arccos(_angle(query[both], reference[both]))
    return dict(
        disagreement=disagreement,
        query_norm=_magnitudes(query),
        reference_norm=_magnitudes(reference),
        angle_radians=angle,
    )


def _pair_report(values, mask):
    selected = {name: v[mask] for name, v in values.items()}
    d = selected["disagreement"]
    count = int((d > 0.5).sum())
    return dict(
        measures={name: distribution(v[~np.isnan(v)]) for name, v in selected.items()},
        undefined_angles=int(np.isnan(selected["angle_radians"]).sum()),
        materially_different=count,
        materially_different_fraction=count / len(d) if len(d) else None,
    )


def neighbor_report(train, val, train_direction, val_direction):
    matches = find_neighbors(train, val, train_direction.z, val_direction.z)
    query, reference = matches["query"], matches["reference"]
    native = pair_values(val["fresh_rhs"][query], train["fresh_rhs"][reference])
    latent = pair_values(val_direction.u[query], train_direction.u[reference])
    conditions = {
        name: matches[name]
        for name in ("distance", "abs_log10_T9_ratio", "abs_log10_rho_ratio")
    }
    for key in ("T9", "rho"):
        conditions["delta_" + key] = val[key][query] - train[key][reference]
    matches.update(
        {
            f"{space}_{key}": v
            for space, values in (("native", native), ("latent", latent))
            for key, v in values.items()
        }
    )
    matches.update(conditions)

    def summary(rows):
        selected = rows[query]
        n = int(selected.sum())
        eligible = int(rows.sum())
        return dict(
            queries=eligible,
            matched=n,
            matched_fraction=n / eligible,
            unsupported_zero_temperature=int((rows & (val["T9"] == 0)).sum()),
            no_condition_support=int((rows & matches["no_condition"]).sum()),
            no_near_neighbor=int((rows & matches["no_neighbor"]).sum()),
            conditions={
                key: distribution(v[selected]) for key, v in conditions.items()
            },
            native=_pair_report(native, selected),
            latent=_pair_report(latent, selected),
        )

    rows = np.ones(len(val["T9"]), dtype=bool)
    pooled = summary(rows)
    by_group = {key: summary(mask) for key, mask in _by_identity(val["group"]).items()}
    pooled["train_zero_temperature_references"] = int((train["T9"] == 0).sum())
    pooled["groups_with_matches"] = sum(row["matched"] > 0 for row in by_group.values())
    pooled["eligible_groups"] = len(by_group)
    # Publish a de-identified lowest-coverage group summary.
    pooled["lowest_coverage_groups"] = [
        by_group[i]
        for i in sorted(by_group, key=lambda i: (by_group[i]["matched_fraction"], i))[
            :5
        ]
    ]
    return pooled, by_group, matches
