# Shared helper utilities for iot_mpy


def median(values):
    """Return the median of a non-empty sequence of numbers."""
    if not values:
        raise ValueError("median() requires at least one value")
    s = sorted(values)
    n = len(s)
    mid = n // 2
    if n % 2 == 1:
        return s[mid]
    return (s[mid - 1] + s[mid]) / 2.0


def clamp(value, lo, hi):
    """Clamp numeric value into [lo, hi]."""
    if value < lo:
        return lo
    if value > hi:
        return hi
    return value
