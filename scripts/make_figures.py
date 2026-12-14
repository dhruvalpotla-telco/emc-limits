"""Generate the package's deterministic example figures."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import matplotlib.pyplot as plt

from emclimits.distance import normalize_line
from emclimits.limits import conducted_15_107, peak_from_average, radiated_15_109
from emclimits.report import limit_curve, plot
from emclimits.scan import margins, read_scan


root = Path(__file__).parents[1]
figures = root / "figures"
scan = read_scan(root / "examples" / "example_scan_classB.csv")
line_b = radiated_15_109("B")
peak_b = peak_from_average(line_b)
rows = margins(scan, line_b) + margins(scan, peak_b)
plot(scan, line_b, rows, figures / "example_margin_plot.png", peak_line=peak_b)

def draw_lines(lines, f_start, f_stop, filename, title, unit="dBµV/m"):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for label, line, style in lines:
        ax.plot(*limit_curve(line, f_start, f_stop), style, linewidth=2, label=label)
    ax.set(xscale="log", xlabel="Frequency (MHz)", ylabel=unit, title=title)
    ax.grid(True, which="both", alpha=.3)
    ax.legend()
    fig.tight_layout()
    figures.mkdir(exist_ok=True)
    fig.savefig(figures / filename, dpi=150)
    plt.close(fig)

draw_lines([("Class B, 3 m", line_b, "-"), ("Class A, moved from 10 m to 3 m (15.31(f))", normalize_line(radiated_15_109("A"), 3), "-")],
           30, 6000, "class_a_vs_b_at_3m.png", "FCC 15.109 radiated limits at 3 m: Class A vs Class B")

draw_lines([(f"Class {cls} {det}", conducted_15_107(cls, det), "-" if det == "QP" else "--")
            for cls in ("A", "B") for det in ("QP", "AV")],
           0.15, 30, "conducted_limits.png", "FCC 15.107 conducted limits (AC power line)", unit="dBµV")
