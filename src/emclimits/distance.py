"""Measurement-distance conversions under 47 CFR 15.31(f)."""

from __future__ import annotations

import math
from dataclasses import replace

from .limits import LimitLine, Segment


def extrapolate(level_db: float, f_mhz: float, from_m: float, to_m: float) -> float:
    """Move a measured field strength to another distance.

    47 CFR 15.31(f)(1) says measurements at/above 30 MHz use "an
    extrapolation factor of 20 dB/decade".  Paragraph (f)(2) says below 30
    MHz, when using that alternative, to use the square of inverse linear
    distance: 40 dB/decade.  This function applies those stated factors.
    """
    if f_mhz <= 0 or from_m <= 0 or to_m <= 0:
        raise ValueError("frequency and distances must be positive")
    db_per_decade = 20 if f_mhz >= 30 else 40
    return level_db + db_per_decade * math.log10(from_m / to_m)


def normalize_line(line: LimitLine, to_m: float) -> LimitLine:
    """Return a radiated limit line expressed at ``to_m`` under §15.31(f)."""
    if line.distance_m <= 0:
        raise ValueError("a conducted line has no measurement distance")
    if to_m <= 0:
        raise ValueError("distance must be positive")
    return replace(line, distance_m=to_m, segments=tuple(
        Segment(s.start_mhz, s.end_mhz,
                extrapolate(s.start_db, s.start_mhz, s.distance_m or line.distance_m, to_m),
                None if s.end_db is None else extrapolate(s.end_db, s.end_mhz or s.start_mhz, s.distance_m or line.distance_m, to_m),
                to_m)
        for s in line.segments
    ))
