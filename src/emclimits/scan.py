"""CSV scan parsing and margin selection."""

from __future__ import annotations

import csv
from dataclasses import dataclass
import math
from pathlib import Path

from .distance import extrapolate
from .corrections import CorrectionTable, corrected_level
from .limits import LimitLine, limit_at, line_detector_at, line_distance_at


@dataclass(frozen=True)
class ScanPoint:
    freq_mhz: float
    level: float
    detector: str
    distance_m: float | None = None


@dataclass(frozen=True)
class MarginRow:
    point: ScanPoint
    limit: float | None
    margin_db: float | None
    passed: bool | None
    result: str = "pass"
    reason: str | None = None
    level: float | None = None


def read_scan(csv_path: str | Path) -> list[ScanPoint]:
    """Read CSV records with freq_mhz, level, detector, and optional distance_m."""
    with open(csv_path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(line for line in handle if not line.lstrip().startswith("#"))
        required = {"freq_mhz", "level", "detector"}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise ValueError("scan requires columns: freq_mhz, level, detector")
        result: list[ScanPoint] = []
        for row in reader:
            detector = row["detector"].strip().upper()
            if detector not in {"QP", "AV", "PK"}:
                raise ValueError(f"invalid detector: {detector}")
            try:
                distance = row.get("distance_m", "").strip()
                result.append(ScanPoint(float(row["freq_mhz"]), float(row["level"]), detector,
                                        float(distance) if distance else None))
            except (TypeError, ValueError) as exc:
                raise ValueError("scan fields freq_mhz, level, and distance_m must be numeric") from exc
    return result


def margins(scan: list[ScanPoint], line: LimitLine, *, pk_screen: bool = False,
            antenna_factor: CorrectionTable | None = None,
            cable_loss: CorrectionTable | None = None,
            preamp_gain: CorrectionTable | None = None) -> list[MarginRow]:
    """Calculate margins, retaining skipped points and their reasons.

    ``pk_screen`` permits a peak result to screen a QP/AV limit: a passing
    screen passes, while an excess is inconclusive and needs QP/AV remeasurement.
    Correction tables convert raw dBµV receiver readings before comparison.
    """
    rows: list[MarginRow] = []
    for point in scan:
        try:
            expected = line_detector_at(line, point.freq_mhz)
            screen = pk_screen and point.detector == "PK" and expected in {"QP", "AV"}
            if point.detector != expected and not screen:
                rows.append(MarginRow(point, None, None, None, "skipped",
                                      f"detector {point.detector} does not match required {expected}"))
                continue
            limit = limit_at(line, point.freq_mhz)
            level = corrected_level(point.level, point.freq_mhz, antenna_factor, cable_loss, preamp_gain)
            reference_distance = line_distance_at(line, point.freq_mhz)
            if point.distance_m is not None and reference_distance and point.distance_m != reference_distance:
                level = extrapolate(level, point.freq_mhz, point.distance_m, reference_distance)
            margin = limit - level
            if screen and margin < 0:
                rows.append(MarginRow(point, limit, margin, None, "inconclusive",
                                      "re-measure with QP/AV", level))
            else:
                rows.append(MarginRow(point, limit, margin, margin >= 0,
                                      "screen" if screen else ("pass" if margin >= 0 else "fail"), None, level))
        except ValueError as exc:
            rows.append(MarginRow(point, None, None, None, "skipped", str(exc)))
    return rows


def worst(rows: list[MarginRow], n: int = 6) -> list[MarginRow]:
    """Return smallest margins, reserving one point per decade where possible.

    The lowest-margin row from each occupied base-10 frequency decade is first
    selected (up to ``n``); remaining slots are filled globally by margin.
    This preserves broad spectral coverage while keeping the rule deterministic.
    """
    if n < 1:
        return []
    comparable = [row for row in rows if row.margin_db is not None]
    ordered = sorted(comparable, key=lambda r: r.margin_db if r.margin_db is not None else float("inf"))
    chosen: list[MarginRow] = []
    seen: set[int] = set()
    for row in ordered:
        decade = math.floor(math.log10(row.point.freq_mhz))
        if decade not in seen and len(chosen) < n:
            chosen.append(row)
            seen.add(decade)
    for row in ordered:
        if len(chosen) >= n:
            break
        if row not in chosen:
            chosen.append(row)
    return sorted(chosen, key=lambda r: r.margin_db)
