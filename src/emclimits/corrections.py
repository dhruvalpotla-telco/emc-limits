"""Measurement transducer corrections used with raw receiver readings."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CorrectionTable:
    """Frequency/dB correction values, linearly interpolated on a log axis."""

    points: tuple[tuple[float, float], ...]

    def at(self, freq_mhz: float) -> float:
        """Return the correction at ``freq_mhz``; extrapolation is prohibited."""
        if freq_mhz <= 0 or freq_mhz < self.points[0][0] or freq_mhz > self.points[-1][0]:
            raise ValueError(f"{freq_mhz:g} MHz is outside correction-table range")
        for left, right in zip(self.points, self.points[1:]):
            if left[0] <= freq_mhz <= right[0]:
                if freq_mhz == left[0]:
                    return left[1]
                if freq_mhz == right[0]:
                    return right[1]
                fraction = math.log10(freq_mhz / left[0]) / math.log10(right[0] / left[0])
                return left[1] + (right[1] - left[1]) * fraction
        return self.points[-1][1]


def read_correction_table(path: str | Path) -> CorrectionTable:
    """Read a ``freq_mhz,value_db`` correction CSV with a synthetic-data header allowed."""
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(line for line in handle if not line.lstrip().startswith("#"))
        if reader.fieldnames is None or not {"freq_mhz", "value_db"}.issubset(reader.fieldnames):
            raise ValueError("correction table requires columns: freq_mhz, value_db")
        try:
            points = tuple(sorted((float(row["freq_mhz"]), float(row["value_db"])) for row in reader))
        except (TypeError, ValueError) as exc:
            raise ValueError("correction-table fields freq_mhz and value_db must be numeric") from exc
    if len(points) < 2 or any(freq <= 0 for freq, _ in points) or any(a[0] == b[0] for a, b in zip(points, points[1:])):
        raise ValueError("correction table needs at least two distinct positive frequencies")
    return CorrectionTable(points)


def corrected_level(
    reading_dbuv: float,
    freq_mhz: float,
    antenna_factor: CorrectionTable | None = None,
    cable_loss: CorrectionTable | None = None,
    preamp_gain: CorrectionTable | None = None,
) -> float:
    """Convert a receiver reading to field strength: reading + AF + cable − preamp."""
    return (reading_dbuv
            + (antenna_factor.at(freq_mhz) if antenna_factor else 0.0)
            + (cable_loss.at(freq_mhz) if cable_loss else 0.0)
            - (preamp_gain.at(freq_mhz) if preamp_gain else 0.0))
