"""Text and optional graphical reports."""

from __future__ import annotations

from pathlib import Path

from .limits import LimitLine, limit_at
from .scan import MarginRow, ScanPoint


def text_table(rows: list[MarginRow]) -> str:
    """Format margin rows as a compact, human-readable table."""
    lines = ["freq MHz detector  level  limit margin result", "-------- -------- ------ ------ ------ ------------"]
    for row in rows:
        if row.margin_db is None:
            lines.append(f"{row.point.freq_mhz:8.3f} {row.point.detector:>8} {row.point.level:6.2f} {'--':>6} {'--':>6} SKIPPED: {row.reason}")
        else:
            lines.append(f"{row.point.freq_mhz:8.3f} {row.point.detector:>8} {(row.level if row.level is not None else row.point.level):6.2f} {row.limit:6.2f} {row.margin_db:6.2f} {row.result.upper()}")
    return "\n".join(lines)


def limit_curve(line: LimitLine, f_start: float, f_stop: float, points: int = 3000) -> tuple[list[float], list[float]]:
    """Sample a limit line on a log-frequency grid for plotting.

    Sampling limit_at() itself (instead of drawing steps between band edges) means the picture shows exactly
    the values the tests check, including the 15.107 log-sloped segment. Frequencies outside the line, or
    where a 15.35(b) peak line does not apply, give None so matplotlib leaves a gap.
    """
    ratio = (f_stop / f_start) ** (1 / (points - 1))
    freqs = [f_start * ratio**i for i in range(points)]
    values: list[float | None] = []
    for f in freqs:
        try:
            values.append(limit_at(line, f))
        except ValueError:
            values.append(None)
    return freqs, [float("nan") if v is None else v for v in values]


def plot(scan: list[ScanPoint], line: LimitLine, rows: list[MarginRow], output: str | Path,
         peak_line: LimitLine | None = None) -> None:
    """Scan traces per detector against the limit line(s), worst margins marked. matplotlib is lazy-imported."""
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(9, 5))
    colors = {"QP": "#1f77b4", "AV": "#2ca02c", "PK": "#bbbbbb"}
    for detector in ("PK", "QP", "AV"):
        pts = sorted((p for p in scan if p.detector == detector), key=lambda p: p.freq_mhz)
        if pts:
            ax.plot([p.freq_mhz for p in pts], [p.level for p in pts], color=colors[detector],
                    linewidth=0.8, label=f"scan, {detector}")
    f_lo = min(p.freq_mhz for p in scan)
    f_hi = max(p.freq_mhz for p in scan)
    ax.plot(*limit_curve(line, f_lo, f_hi), color="#d62728", linewidth=2, label=f"limit ({line.rule})")
    if peak_line is not None:
        ax.plot(*limit_curve(peak_line, f_lo, f_hi), color="#d62728", linewidth=1.5, linestyle="--",
                label="peak limit (47 CFR 15.35(b))")
    judged = sorted((r for r in rows if r.margin_db is not None), key=lambda r: r.margin_db)
    seen: set[int] = set()
    for row in judged:
        if id(row.point) in seen or len(seen) >= 5:
            continue
        seen.add(id(row.point))
        ax.annotate(f"{row.margin_db:+.1f} dB", (row.point.freq_mhz, row.point.level),
                    textcoords="offset points", xytext=(4, 6), fontsize=8,
                    color="#d62728" if row.margin_db < 0 else "black")
    ax.set(xscale="log", xlabel="Frequency (MHz)", ylabel=line.unit, title=line.name)
    ax.grid(True, which="both", alpha=.3)
    ax.legend(fontsize=8, loc="upper left")
    fig.tight_layout()
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=150)
    plt.close(fig)
