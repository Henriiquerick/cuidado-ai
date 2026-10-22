"""Dependency-free, deterministic descriptive statistics with explicit tie handling."""

from bisect import bisect_left, bisect_right
import math


def average_ranks(values):
    ordered = sorted(values)
    return [(bisect_left(ordered, value) + bisect_right(ordered, value) + 1) / 2 for value in values]


def percentile_positions(values):
    """Mid-distribution percentile; ties share a position, a constant vector is 50."""
    return [100 * (rank - 0.5) / len(values) for rank in average_ranks(values)] if values else []


def spearman(left, right):
    if len(left) != len(right):
        raise ValueError('Rank vectors must have equal length.')
    if len(left) < 2:
        return None
    x, y = average_ranks(left), average_ranks(right)
    mx, my = sum(x) / len(x), sum(y) / len(y)
    covariance = sum((a-mx)*(b-my) for a, b in zip(x, y))
    variance = sum((a-mx)**2 for a in x) * sum((b-my)**2 for b in y)
    return covariance / math.sqrt(variance) if variance else None


def quantile(values, fraction):
    if not values or not 0 <= fraction <= 1:
        raise ValueError('Quantile requires data and a fraction in [0,1].')
    values = sorted(values)
    position = (len(values)-1)*fraction
    low, high = math.floor(position), math.ceil(position)
    return values[low] + (values[high]-values[low])*(position-low)


def log_positions(values, cap_quantile):
    cap = quantile(values, cap_quantile)
    return [100 * min(math.log1p(value) / math.log1p(cap), 1) if cap else 0 for value in values]


def smoothed_share(successes, count, global_share, strength):
    if not 0 <= successes <= count or not 0 <= global_share <= 1 or strength <= 0:
        raise ValueError('Invalid composition smoothing parameters.')
    return (successes + strength * global_share) / (count + strength)


def decayed_weight(age_days, half_life):
    if age_days < 0 or half_life <= 0:
        raise ValueError('Recency must be computed using past events and a positive half-life.')
    return 2 ** (-age_days / half_life)


def fractional_band(scores, future_counts, lower, upper):
    """Expected allocation of ties across a descending fractional rank band.

    No future outcome or cell ID breaks a score tie. Counts can be fractional.
    """
    if len(scores) != len(future_counts) or not 0 <= lower <= upper <= 1:
        raise ValueError('Invalid rank-band input.')
    groups = {}
    for score, count in zip(scores, future_counts):
        cells, events = groups.get(score, (0, 0))
        groups[score] = cells + 1, events + count
    start, stop, offset, allocated = len(scores)*lower, len(scores)*upper, 0, 0.0
    for score in sorted(groups, reverse=True):
        cells, events = groups[score]
        overlap = max(0, min(stop, offset+cells)-max(start, offset))
        allocated += events * overlap / cells
        offset += cells
    return {'weighted_cells': stop-start, 'future_events': allocated}
