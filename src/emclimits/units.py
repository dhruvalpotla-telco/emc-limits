"""Conversions used by radiated-emissions reports."""

from __future__ import annotations

import math


def uv_m_to_dbuv_m(value_uv_m: float) -> float:
    """Convert a field strength in microvolts/meter to dBµV/m."""
    if value_uv_m <= 0:
        raise ValueError("field strength must be positive")
    return 20 * math.log10(value_uv_m)


def dbuv_m_to_uv_m(value_dbuv_m: float) -> float:
    """Convert a field strength in dBµV/m to microvolts/meter."""
    return 10 ** (value_dbuv_m / 20)


def field_to_eirp_dbm(e_dbuv_m: float, d_m: float) -> float:
    """Return isotropic EIRP from field strength and distance.

    In the far field, ``E = sqrt(30 P G) / d``.  With ``G=1``, converting E
    from V/m to dBµV/m and P from W to dBm gives
    ``P = E + 20 log10(d) - (90 + 10 log10(30))``; the final constant is
    104.7712 dB.
    """
    if d_m <= 0:
        raise ValueError("distance must be positive")
    return e_dbuv_m + 20 * math.log10(d_m) - (90 + 10 * math.log10(30))


def eirp_dbm_to_field(eirp_dbm: float, d_m: float) -> float:
    """Inverse of :func:`field_to_eirp_dbm`."""
    if d_m <= 0:
        raise ValueError("distance must be positive")
    return eirp_dbm - 20 * math.log10(d_m) + (90 + 10 * math.log10(30))
