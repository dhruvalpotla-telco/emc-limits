"""Measurement scopes from 47 CFR 15.33."""

from __future__ import annotations


def upper_frequency_mhz(highest_mhz: float) -> float:
    """Return the §15.33(b)(1) upper range for an unintentional radiator.

    Shared boundaries belong to the lower table row: 1.705, 108, 500, and
    1000 MHz therefore select 30, 1000, 2000, and 5000 MHz respectively.
    """
    if highest_mhz <= 0:
        raise ValueError("highest frequency must be positive")
    # 30, 1000, 2000, and 5000 MHz are the §15.33(b)(1) table values.
    if highest_mhz <= 1.705:
        return 30
    if highest_mhz <= 108:
        return 1000
    if highest_mhz <= 500:
        return 2000
    if highest_mhz <= 1000:
        return 5000
    return min(5 * highest_mhz, 40000)  # fifth harmonic or 40 GHz.
