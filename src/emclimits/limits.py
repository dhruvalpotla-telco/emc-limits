"""Limit lines transcribed from FCC 47 CFR Part 15."""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Literal

from .units import uv_m_to_dbuv_m

Detector = Literal["QP", "AV", "PK"]
Unit = Literal["dBuV/m", "dBuV"]


@dataclass(frozen=True)
class Segment:
    """An inclusive frequency interval, optionally log-interpolated."""

    start_mhz: float
    end_mhz: float | None
    start_db: float
    end_db: float | None = None
    distance_m: float | None = None

    def value_at(self, f_mhz: float) -> float:
        if self.end_db is None or self.end_mhz is None:
            return self.start_db
        return self.start_db + (self.end_db - self.start_db) * math.log10(
            f_mhz / self.start_mhz
        ) / math.log10(self.end_mhz / self.start_mhz)


@dataclass(frozen=True)
class LimitLine:
    name: str
    rule: str
    distance_m: float
    detector: Detector
    unit: Unit
    segments: tuple[Segment, ...]
    # A line can vary detector by frequency where the cited rule says so.
    detector_profile: str = "fixed"
    peak_from_average: bool = False
    average_source: LimitLine | None = field(default=None, compare=False)


def _db(uv: float) -> float:
    return uv_m_to_dbuv_m(uv)


def radiated_15_109(device_class: Literal["A", "B"] = "B") -> LimitLine:
    """§15.109(a) Class B at 3 m or §15.109(b) Class A at 10 m."""
    if device_class not in ("A", "B"):
        raise ValueError("device_class must be 'A' or 'B'")
    if device_class == "B":
        # 100, 150, 200, 500 µV/m from §15.109(a).
        values, distance, clause = (100, 150, 200, 500), 3.0, "47 CFR 15.109(a)"
    else:
        # 90, 150, 210, 300 µV/m from §15.109(b).
        values, distance, clause = (90, 150, 210, 300), 10.0, "47 CFR 15.109(b)"
    return LimitLine(
        f"FCC 15.109 Class {device_class}", clause, distance, "QP", "dBuV/m",
        (Segment(30, 88, _db(values[0])), Segment(88, 216, _db(values[1])),
         Segment(216, 960, _db(values[2])), Segment(960, None, _db(values[3]))),
        "15.35-radiated",
    )


def detector_at(f_mhz: float) -> Detector:
    """Detector specified by 47 CFR 15.209(d) for an intentional radiator."""
    if f_mhz < 0.009:
        raise ValueError("15.209 begins at 0.009 MHz")
    # §15.209(d): AV in 9–90 kHz, 110–490 kHz, and above 1000 MHz.
    if f_mhz <= 0.090 or (0.110 <= f_mhz <= 0.490) or f_mhz > 1000:
        return "AV"
    return "QP"


def radiated_15_209() -> LimitLine:
    """General intentional-radiator limits in §15.209(a), in dBµV/m."""
    # Formula values use F in kHz (§15.209(a)); other values are µV/m.
    return LimitLine(
        "FCC 15.209", "47 CFR 15.209(a)", 300.0, "QP", "dBuV/m",
        (Segment(.009, .490, _db(2400 / 9), _db(2400 / 490), 300),
         Segment(.490, 1.705, _db(24000 / 490), _db(24000 / 1705), 30),
         Segment(1.705, 30, _db(30), None, 30), Segment(30, 88, _db(100), None, 3),
         Segment(88, 216, _db(150), None, 3), Segment(216, 960, _db(200), None, 3),
         Segment(960, None, _db(500), None, 3)),
        "15.209",
    )


def conducted_15_107(device_class: Literal["A", "B"], detector: Detector = "QP") -> LimitLine:
    """Conducted AC-line limits in §15.107(a) or (b)."""
    if device_class not in ("A", "B") or detector not in ("QP", "AV"):
        raise ValueError("conducted limits require class A/B and QP/AV detector")
    if device_class == "B":
        # §15.107(a): 66→56 / 56→46 dBµV, then 56/46 and 60/50.
        first, second, third = ((66, 56), (56, 46), (56, 46)) if detector == "QP" else ((56, 46), (46, 46), (46, 46))
        final = 60 if detector == "QP" else 50
        segments = (Segment(.15, .5, *first), Segment(.5, 5, second[0]), Segment(5, 30, final))
    else:
        # §15.107(b): 79/66 to 0.5 MHz; 73/60 thereafter.
        low, high = (79, 73) if detector == "QP" else (66, 60)
        segments = (Segment(.15, .5, low), Segment(.5, 30, high))
    return LimitLine(f"FCC 15.107 Class {device_class} {detector}", f"47 CFR 15.107({'a' if device_class == 'B' else 'b'})", 0.0, detector, "dBuV", segments)


def limit_at(line: LimitLine, f_mhz: float) -> float:
    """Return a limit, selecting the lower value at every shared band edge."""
    if f_mhz <= 0:
        raise ValueError("frequency must be positive")
    if line.peak_from_average and line.average_source is not None and line_detector_at(line.average_source, f_mhz) != "AV":
        raise ValueError("the §15.35(b) peak line applies only where the source line uses an average detector")
    return _governing_segment(line, f_mhz).value_at(f_mhz)


def _governing_segment(line: LimitLine, f_mhz: float) -> Segment:
    """The segment whose limit applies at f; at a shared band edge, the tighter one.

    §15.109(c), §15.209(b) and §15.107(a)/(b) say the tighter limit applies at band edges. Two segments can be
    specified at different distances (§15.209(a) changes from 300 m to 30 m at 0.490 MHz), so their values are
    compared after moving both to a common distance with the §15.31(f) factor: 40 dB/decade below 30 MHz,
    20 dB/decade at and above.
    """
    matching = [s for s in line.segments if f_mhz >= s.start_mhz and (s.end_mhz is None or f_mhz <= s.end_mhz)]
    if not matching:
        raise ValueError(f"{f_mhz} MHz is outside {line.name}")
    slope = 40.0 if f_mhz < 30 else 20.0  # §15.31(f)(2) / (f)(1)

    def at_one_metre(s: Segment) -> float:
        d = s.distance_m if s.distance_m is not None else line.distance_m
        return s.value_at(f_mhz) + (slope * math.log10(d) if d else 0.0)

    return min(matching, key=at_one_metre)


def line_distance_at(line: LimitLine, f_mhz: float) -> float:
    """Reference distance at a frequency, including §15.209(a)'s band table."""
    segment = _governing_segment(line, f_mhz)
    return segment.distance_m if segment.distance_m is not None else line.distance_m


def line_detector_at(line: LimitLine, f_mhz: float) -> Detector:
    """Return the detector applicable to this particular line and frequency."""
    if line.peak_from_average:
        return "PK"
    if line.detector_profile == "15.209":
        return detector_at(f_mhz)
    if line.detector_profile == "15.35-radiated" and f_mhz > 1000:
        return "AV"  # §15.35(b); QP applies at or below 1000 MHz under §15.35(a).
    return line.detector


def peak_from_average(line: LimitLine) -> LimitLine:
    """Make the §15.35(b) peak line: 20 dB above each applicable AV limit."""
    if line.unit != "dBuV/m":
        raise ValueError("§15.35(b) applies to radiated field-strength limits")
    # 20 dB is the stated §15.35(b) peak offset, including specified AV bands below 1000 MHz.
    return LimitLine(line.name + " peak", "47 CFR 15.35(b)", line.distance_m, "PK", line.unit,
                     tuple(Segment(s.start_mhz, s.end_mhz, s.start_db + 20,
                                   None if s.end_db is None else s.end_db + 20, s.distance_m) for s in line.segments),
                     line.detector_profile, True, line)
