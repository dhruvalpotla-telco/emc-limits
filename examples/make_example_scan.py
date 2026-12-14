"""Create a deterministic synthetic, non-compliance-use Class B scan."""

from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from emclimits.corrections import corrected_level, read_correction_table

random.seed(2026)
output = Path(__file__).with_name("example_scan_classB.csv")
raw_output = Path(__file__).with_name("example_scan_classB_raw_readings.csv")
af = read_correction_table(Path(__file__).with_name("antenna_factor_example.csv"))
cable = read_correction_table(Path(__file__).with_name("cable_loss_example.csv"))
preamp = read_correction_table(Path(__file__).with_name("preamp_example.csv"))
rows: list[list[object]] = []
for frequency in range(30, 1001, 5):
    # A few low-level 25 MHz and 48 MHz clock harmonics, not every harmonic.
    harmonic = sum(7 * max(0, 1 - abs(frequency - h) / 8) for h in range(25, 301, 25))
    harmonic += sum(5 * max(0, 1 - abs(frequency - h) / 8) for h in range(48, 289, 48))
    level = 24 + random.random() * 5 + harmonic
    if frequency == 100:  # Deliberate 15.109(a) QP failure.
        level = 47
    rows.append([frequency, f"{level:.2f}", "QP", 3])
for frequency in range(1010, 6001, 10):
    base = 27 + random.random() * 5
    rows.append([frequency, f"{base:.2f}", "AV", 3])
    rows.append([frequency, f"{base + 11:.2f}", "PK", 3])

with output.open("w", newline="", encoding="utf-8") as handle:
    handle.write("# SYNTHETIC demonstration scan: corrected field strengths; not a compliance measurement.\n")
    writer = csv.writer(handle)
    writer.writerow(["freq_mhz", "level", "detector", "distance_m"])
    writer.writerows(rows)
with raw_output.open("w", newline="", encoding="utf-8") as handle:
    handle.write("# SYNTHETIC raw receiver readings; not a compliance measurement.\n")
    writer = csv.writer(handle)
    writer.writerow(["freq_mhz", "level", "detector", "distance_m"])
    for frequency, level, detector, distance in rows:
        correction = corrected_level(0, float(frequency), af, cable, preamp)
        writer.writerow([frequency, f"{float(level) - correction:.8f}", detector, distance])
