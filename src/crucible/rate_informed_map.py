"""D-051 train-only basis and the affine and baryon-simplex maps."""

from fractions import Fraction
from itertools import accumulate, groupby
from math import frexp, fsum, isfinite, ldexp, log2, sumprod

import numpy as np
from scipy.linalg import svd

from crucible import pca_reconstruction as pca
from crucible.rate_direction_metrics import norm_parts
from crucible.rate_directions import Direction, pca_direction, require

RANK = 32
_KKT_LIMIT = 1e-12


def _rate_weights(groups, histories, rows):
    require(groups.shape == histories.shape == (rows,), "training identities shape")
    require(
        groups.dtype.kind in "iu" and histories.dtype.kind in "iu",
        "training identities must be integers",
    )
    group_ids = np.unique(groups)
    exact = [None] * rows
    seen = set()
    for group in group_ids:
        in_group = groups == group
        group_histories = np.unique(histories[in_group])
        for history in group_histories:
            require(history not in seen, "history crosses groups")
            seen.add(history)
            indices = np.flatnonzero(in_group & (histories == history))
            weight = Fraction(1, len(group_ids) * len(group_histories) * len(indices))
            for i in indices:
                exact[i] = weight
    return exact


def _half_trace(values, weights):
    peak = float(abs(values).max())
    require(peak > 0 and isfinite(peak), "invalid training block peak")
    scaled = values / peak
    energy = fsum(weights * np.sum(scaled * scaled, axis=1))
    mantissa, exponent = frexp(peak)
    try:
        physical_energy = ldexp(energy * mantissa**2, 2 * exponent)
    except OverflowError as error:
        raise ValueError("training block energy overflows binary64") from error
    require(
        physical_energy > 0 and isfinite(physical_energy),
        "invalid training block energy",
    )
    block = np.sqrt(0.5 * weights / energy)[:, None] * scaled
    require(
        np.isfinite(block).all()
        and abs(fsum(np.sum(block * block, axis=1)) - 0.5) <= _KKT_LIMIT,
        "training block cannot be trace-normalized",
    )
    return block, np.array(physical_energy)


def _normalize_rates(rate, exact_weights):
    peaks, residual_norms, scaled = norm_parts(rate)
    peak_mantissa, peak_exponent = np.frexp(peaks)
    norm_mantissa, exponent_shift = np.frexp(peak_mantissa * residual_norms)
    norm_exponent = peak_exponent + exponent_shift
    # Keep norms as mantissa/exponent pairs until the weighted median is known.
    # This preserves the ordering and unit directions at the ends of binary64.
    positive = np.flatnonzero(peaks)
    require(len(positive) > 0, "no positive training rate norms")
    order = np.lexsort((norm_mantissa[positive], norm_exponent[positive]))
    positive = positive[order]
    weights = [exact_weights[i] for i in positive]
    total = sum(weights)
    selected = next(
        i
        for i, partial in zip(positive, accumulate(weights), strict=True)
        if 2 * partial >= total
    )
    mantissa, exponent = norm_mantissa[selected], norm_exponent[selected]
    with np.errstate(over="ignore", under="ignore", divide="ignore"):
        rate_cap = np.ldexp(mantissa, exponent)
        factors = np.minimum(
            1 / residual_norms,
            np.ldexp(peak_mantissa / mantissa, peak_exponent - exponent),
        )
        normalized = scaled * factors[:, None]
    require(isfinite(rate_cap) and rate_cap > 0, "invalid training rate cap")
    require(
        np.isfinite(normalized).all() and (normalized[positive] != 0).any(axis=1).all(),
        "training rate scaling loses a nonzero direction",
    )
    return normalized, rate_cap, mantissa, exponent


def training_blocks(train, center):
    """Prepare the two equally weighted trace-normalized blocks without fitting."""
    y = pca.physical_y(train["Y"])
    rate = pca.coordinate_matrix(train["fresh_rhs"])
    require(rate.shape == y.shape, "training state/rate shape mismatch")
    require(
        center.dtype == np.float64
        and center.shape == (y.shape[1],)
        and np.isfinite(center).all(),
        "invalid frozen center",
    )
    exact = _rate_weights(
        np.asarray(train["group"]), np.asarray(train["particle0"]), len(y)
    )
    normalized, rate_cap, cap_mantissa, cap_exponent = _normalize_rates(rate, exact)
    rate_weights = np.array(exact, dtype=np.float64)
    with np.errstate(over="ignore"):
        centered = y - center
    state_block, state_energy = _half_trace(centered, np.full(len(y), 1 / len(y)))
    rate_block, rate_energy = _half_trace(normalized, rate_weights)
    return dict(
        center=center.copy(),
        rate_cap=np.array(rate_cap),
        rate_cap_mantissa=np.array(cap_mantissa),
        rate_cap_exponent=np.array(cap_exponent),
        state_energy=state_energy,
        rate_energy=rate_energy,
        rate_weights=rate_weights,
        n_train=np.array(len(y), dtype=np.int64),
        state_block=state_block,
        rate_block=rate_block,
    )


def _stack(blocks):
    return np.vstack((blocks["state_block"], blocks["rate_block"]))


def fit_basis(blocks):
    """Execute the one thin gesdd fit. The campaign enforces one BLAS thread."""
    values = _stack(blocks)
    require(min(values.shape) > RANK, "no singular value beyond rank 32")
    _, singular_values, right = svd(
        values, full_matrices=False, lapack_driver="gesdd", check_finite=True
    )
    components = right[:RANK].copy(order="C")
    pivots = components[np.arange(RANK), np.argmax(abs(components), axis=1)]
    components *= np.sign(pivots)[:, None]
    saved = {
        key: value.copy() for key, value in blocks.items() if not key.endswith("_block")
    }
    saved.update(components=components, singular_values=singular_values)
    return validate_basis(saved, blocks)


def validate_basis(saved, blocks):
    """Recheck an authenticated numeric archive and the fit inputs without SVD."""
    inputs = set(blocks) - {"state_block", "rate_block"}
    require(set(saved) == inputs | {"components", "singular_values"}, "basis fields")
    for key in sorted(inputs):
        expected, actual = blocks[key], saved[key]
        require(
            actual.dtype == expected.dtype
            and actual.shape == expected.shape
            and actual.tobytes() == expected.tobytes(),
            f"basis {key} does not match training preparation",
        )
    values = _stack(blocks)
    components, singular = saved["components"], saved["singular_values"]
    require(
        components.dtype == singular.dtype == np.float64
        and components.shape == (RANK, values.shape[1])
        and singular.shape == (min(values.shape),)
        and len(singular) > RANK
        and np.isfinite(components).all()
        and np.isfinite(singular).all(),
        "invalid basis dimensions or values",
    )
    require(
        (singular >= 0).all() and (np.diff(singular) <= 0).all(), "invalid spectrum"
    )
    require(
        singular[RANK - 1] - singular[RANK] > _KKT_LIMIT * singular[0],
        "unresolved rank-32 cutoff",
    )
    require(
        abs(components @ components.T - np.eye(RANK)).max() <= _KKT_LIMIT,
        "basis Gram error",
    )
    pivots = components[np.arange(RANK), np.argmax(abs(components), axis=1)]
    require((pivots > 0).all(), "noncanonical basis loading sign")
    modes = values @ components.T
    require(
        abs(values.T @ modes - components.T * singular[:RANK] ** 2).max() <= _KKT_LIMIT
        and abs(fsum(singular**2) - fsum(np.sum(values * values, axis=1)))
        <= _KKT_LIMIT,
        "basis does not satisfy training-block spectrum checks",
    )
    return saved


def _fraction_vector(values):
    return tuple(Fraction(float(value)) for value in values)


def _binary64(value):
    try:
        converted = float(value)
    except OverflowError as error:
        raise ValueError("map result overflows binary64") from error
    require(isfinite(converted), "nonfinite map result")
    return converted


def _exact_shift(values, mass, target, free, switchable):
    """Solve the mass equation by breakpoint intervals using exact sums."""
    numerator = sum((mass[i] * values[i] for i in free), -target)
    denominator = sum(mass[i] ** 2 for i in free)
    breaks = sorted(((values[i] / mass[i], i) for i in switchable), reverse=True)
    for breakpoint, tied in groupby(breaks, key=lambda row: row[0]):
        if denominator and numerator >= breakpoint * denominator:
            break
        for _, i in tied:
            numerator += mass[i] * values[i]
            denominator += mass[i] ** 2
    require(denominator > 0, "empty positive support")
    return numerator / denominator


def _exact_projection(values, mass, inventory):
    require(inventory > 0, "nonpositive baryon inventory")
    shift = _exact_shift(values, mass, inventory, (), range(len(mass)))
    slack = tuple(value - shift * a for value, a in zip(values, mass, strict=True))
    return shift, slack


def _mass_residual(mass, values, target):
    # Keeping the subtraction inside the compensated dot avoids rounding away
    # the residual when the inventory and the dot product round to the same value.
    try:
        result = sumprod([*mass.tolist(), -1.0], [*values.tolist(), float(target)])
        if isfinite(result):
            return result
    except OverflowError:
        pass
    return _binary64(
        sum(
            a * value
            for a, value in zip(
                _fraction_vector(mass), _fraction_vector(values), strict=True
            )
        )
        - Fraction(float(target))
    )


def _projection_residuals(values, mass, inventory, shift, decoded):
    require(
        isfinite(shift) and np.isfinite(decoded).all() and (decoded >= 0).all(),
        "invalid projection output",
    )
    residual = _mass_residual(mass, decoded, inventory)
    require(abs(residual) / inventory <= _KKT_LIMIT, "projection inventory residual")
    with np.errstate(over="ignore", invalid="ignore"):
        adjusted = shift * mass
        stationarity = abs(decoded - np.maximum(values - adjusted, 0)).max()
    scale = max(abs(values).max(), abs(adjusted).max(), abs(decoded).max())
    require(
        isfinite(scale) and stationarity <= _KKT_LIMIT * scale,
        "projection KKT residual",
    )
    return residual, stationarity


def _audit_secants(values, mass, inventory, slack, v, beta, signed_tangents):
    """Reproject each signed path at two steps strictly inside its local branch."""
    steps, logs, errors = (np.zeros((2, 2)) for _ in range(3))
    statuses = np.ones(2, dtype=np.int8)
    v_approx = np.array([float(value) for value in v])
    peak = max(abs(v_approx).max(), abs(float(beta)))
    if peak == 0:
        require(
            all(not tangent.any() for _, tangent in signed_tangents),
            "nonzero zero-input secant",
        )
        statuses[:] = 2
        return steps, logs, errors, statuses

    # Compute the normalizer with scaled norms, then keep the event calculation
    # and secant subtraction exact even when the step is below binary64 range.
    a_norm = np.linalg.norm([float(a) for a in mass])
    relative_d = max(
        np.linalg.norm(v_approx / peak), (abs(float(beta)) / peak) / a_norm
    )
    d = Fraction(float(peak)) * Fraction(float(relative_d))
    base = tuple(max(q, 0) for q in slack)
    for index, ((shift, tangent), sign) in enumerate(
        zip(signed_tangents, (1, -1), strict=True)
    ):
        slope = tuple(sign * value / d for value in v)
        inventory_slope = sign * beta / d
        h = Fraction("0.0001")
        if inventory_slope < 0:
            h = min(h, -inventory / (4 * inventory_slope))
        for q, dy0, a in zip(slack, slope, mass, strict=True):
            dq = dy0 - shift / d * a
            if q * dq < 0:
                h = min(h, -q / (4 * dq))
        expected = np.array(
            [_binary64(value / d) for value in _fraction_vector(tangent)]
        )
        for decade, step in enumerate((h, h / 10)):
            require(step > 0, "unresolved secant step")
            moved_values = tuple(
                y0 + step * dy for y0, dy in zip(values, slope, strict=True)
            )
            _, moved_slack = _exact_projection(
                moved_values, mass, inventory + step * inventory_slope
            )
            quotient = np.array(
                [
                    _binary64((max(moved, 0) - original) / step)
                    for original, moved in zip(base, moved_slack, strict=True)
                ]
            )
            error = np.linalg.norm(quotient - expected)
            require(
                error <= 1e-7 * max(1, np.linalg.norm(expected)),
                "one-sided secant failure",
            )
            steps[index, decade] = float(step)
            logs[index, decade] = log2(step.numerator) - log2(step.denominator)
            errors[index, decade] = error
    return steps, logs, errors, statuses


class RowCheckError(ValueError):
    """Identify the checked membership row without exposing its record key."""

    def __init__(self, error, index, check, attempted, completed):
        super().__init__(str(error))
        self.progress = dict(
            membership_index=index,
            check=check,
            attempted_rows=attempted,
            completed_rows=completed,
        )


def _constrain(y0, v, mass, inventory, beta):
    rows, species = y0.shape
    require(
        np.isfinite(inventory).all() and (inventory > 0).all(),
        "nonpositive or nonfinite baryon inventory",
    )
    y = np.empty_like(y0)
    h = np.empty_like(v)
    log = {
        "lambda": np.empty(rows),
        "slack": np.empty_like(y0),
        "slack_sign": np.empty((rows, species), dtype=np.int8),
        "lambda_forward": np.empty(rows),
        "lambda_backward": np.empty(rows),
        "H_backward": np.empty_like(v),
        "kink_mask": np.zeros((rows, species), dtype=np.bool_),
        "projection_mass_residual": np.empty(rows),
        "projection_kkt_residual": np.empty(rows),
        "forward_mass_residual": np.empty(rows),
        "forward_kkt_residual": np.empty(rows),
        "backward_mass_residual": np.empty(rows),
        "backward_kkt_residual": np.empty(rows),
        "secant_steps": np.zeros((rows, 2, 2)),
        "secant_steps_log2": np.zeros((rows, 2, 2)),
        "secant_errors": np.zeros((rows, 2, 2)),
        "secant_status": np.zeros((rows, 2), dtype=np.int8),
    }
    exact_mass = _fraction_vector(mass)
    nearest = None
    attempted = completed = 0
    try:
        for i in range(rows):
            attempted = i + 1
            check = "projection and directional KKT"
            values = _fraction_vector(y0[i])
            target = Fraction(float(inventory[i]))
            shift, slack = _exact_projection(values, exact_mass, target)
            signs = np.array([(q > 0) - (q < 0) for q in slack], dtype=np.int8)
            log["slack_sign"][i] = signs
            log["slack"][i] = [_binary64(q) for q in slack]
            log["lambda"][i] = _binary64(shift)
            y[i] = np.maximum(log["slack"][i], 0)
            log["projection_mass_residual"][i], log["projection_kkt_residual"][i] = (
                _projection_residuals(y0[i], mass, inventory[i], log["lambda"][i], y[i])
            )

            exact_v = _fraction_vector(v[i])
            exact_beta = Fraction(float(beta[i]))
            free, ties = np.flatnonzero(signs > 0), np.flatnonzero(signs == 0)
            forward_shift, forward = _exact_tangent(
                exact_v, exact_mass, exact_beta, free, ties
            )
            if len(ties):
                minus_shift, minus = _exact_tangent(
                    tuple(-dv for dv in exact_v), exact_mass, -exact_beta, free, ties
                )
                log["kink_mask"][i] = [
                    a != -b for a, b in zip(forward, minus, strict=True)
                ]
            else:
                minus_shift, minus = -forward_shift, tuple(-dh for dh in forward)

            h[i] = [_binary64(dh) for dh in forward]
            backward = np.array([_binary64(-dh) for dh in minus])
            log["H_backward"][i] = backward
            log["lambda_forward"][i] = _binary64(forward_shift)
            log["lambda_backward"][i] = _binary64(-minus_shift)
            log["forward_mass_residual"][i], log["forward_kkt_residual"][i] = (
                _tangent_residuals(
                    v[i], mass, beta[i], signs, log["lambda_forward"][i], h[i]
                )
            )
            log["backward_mass_residual"][i], log["backward_kkt_residual"][i] = (
                _tangent_residuals(
                    -v[i], mass, -beta[i], signs, -log["lambda_backward"][i], -backward
                )
            )

            arguments = (
                values,
                exact_mass,
                target,
                slack,
                exact_v,
                exact_beta,
                ((forward_shift, h[i]), (minus_shift, -backward)),
            )
            if len(ties):
                check = "one-sided secants at a tie"
                _record_secants(i, log, arguments)
            else:
                distance = min(
                    abs(q) / a for q, a in zip(slack, exact_mass, strict=True)
                )
                if nearest is None or distance < nearest[0]:
                    nearest = distance, i, arguments
            completed = i + 1

        if nearest is not None:
            _, i, arguments = nearest
            check = "one-sided secants nearest a tie"
            completed -= 1
            _record_secants(i, log, arguments)
    except (ArithmeticError, ValueError) as error:
        raise RowCheckError(error, i, check, attempted, completed) from error
    return y, h, log


def _record_secants(i, log, arguments):
    for key, value in zip(
        ("secant_steps", "secant_steps_log2", "secant_errors", "secant_status"),
        _audit_secants(*arguments),
        strict=True,
    ):
        log[key][i] = value


def direction(data, center, components, *, constrained):
    """Apply a map and its forward differential at the original ordered rows."""
    y, rate = data["Y"], data["fresh_rhs"]
    require(
        components.dtype == center.dtype == np.float64
        and components.ndim == 2
        and center.shape == (components.shape[1],)
        and np.isfinite(center).all()
        and np.isfinite(components).all(),
        "invalid affine basis",
    )
    affine = pca_direction(
        y, rate, dict(mean=center, components=components), len(components)
    )
    mass = data["species_Z_A"][:, 1].astype(np.float64)
    require(
        mass.shape == center.shape and np.isfinite(mass).all() and (mass > 0).all(),
        "invalid ordered mass numbers",
    )
    inventory = np.array([_mass_residual(mass, row, 0.0) for row in y])
    beta = np.array([_mass_residual(mass, row, 0.0) for row in rate])
    require((inventory > 0).all(), "nonpositive input baryon inventory")
    log = dict(B0=inventory, beta=beta, outward_mask=(y == 0) & (rate < 0))
    if constrained:
        decoded, tangent, simplex = _constrain(
            affine.Yhat, affine.H, mass, inventory, beta
        )
        log.update(simplex, baryon_rate_residual=simplex["forward_mass_residual"])
        result = Direction(affine.z, decoded, affine.u, tangent)
    else:
        result = affine
        log["baryon_rate_residual"] = np.array(
            [
                _mass_residual(mass, row, target)
                for row, target in zip(affine.H, beta, strict=True)
            ]
        )
    require(
        not (result.H[(rate == 0).all(axis=1)] != 0).any(),
        "nonzero direction for zero F",
    )
    return result, log


def _exact_tangent(values, mass, target, free, ties):
    shift = _exact_shift(values, mass, target, free, ties)
    result = [Fraction(0)] * len(mass)
    for i in free:
        result[i] = values[i] - shift * mass[i]
    for i in ties:
        result[i] = max(values[i] - shift * mass[i], Fraction(0))
    return shift, tuple(result)


def _tangent_residuals(values, mass, beta, signs, shift, tangent):
    require(
        isfinite(shift)
        and np.isfinite(tangent).all()
        and (tangent[signs < 0] == 0).all()
        and (tangent[signs == 0] >= 0).all(),
        "invalid tangent support or direction",
    )
    residual = _mass_residual(mass, tangent, beta)
    magnitude = max(abs(tangent).max(), abs(beta))
    if magnitude:
        mass_scaled = np.linalg.norm(mass) * np.linalg.norm(tangent / magnitude)
        valid = abs(residual) / magnitude <= _KKT_LIMIT * (
            mass_scaled + abs(beta) / magnitude
        )
    else:
        valid = residual == 0
    require(valid, "tangent inventory residual")
    with np.errstate(over="ignore", invalid="ignore"):
        adjusted = shift * mass
        slack_rate = values - adjusted
        expected = np.where(
            signs > 0, slack_rate, np.where(signs == 0, np.maximum(slack_rate, 0), 0)
        )
        stationarity = abs(tangent - expected).max()
    scale = max(abs(values).max(), abs(adjusted).max(), abs(tangent).max())
    require(
        isfinite(scale) and stationarity <= _KKT_LIMIT * scale,
        "tangent KKT residual",
    )
    return residual, stationarity
