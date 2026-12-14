"""Command-line interface for emc-limits."""

from __future__ import annotations

import argparse
import sys

from .limits import conducted_15_107, limit_at, peak_from_average, radiated_15_109, radiated_15_209
from .corrections import read_correction_table
from .report import plot, text_table
from .scan import margins, read_scan, worst
from .scope import upper_frequency_mhz


def _rule(value: str):
    code = value.upper()
    if code == "15.109A":
        return radiated_15_109("A")
    if code == "15.109B":
        return radiated_15_109("B")
    if code == "15.209":
        return radiated_15_209()
    if code in {"15.107AQP", "15.107AAV", "15.107BQP", "15.107BAV"}:
        return conducted_15_107(code[6], code[-2:])
    raise ValueError(f"unknown rule: {value}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="emc")
    sub = parser.add_subparsers(dest="command", required=True)
    limit_cmd = sub.add_parser("limit")
    limit_cmd.add_argument("rule")
    limit_cmd.add_argument("frequency", type=float)
    check_cmd = sub.add_parser("check")
    check_cmd.add_argument("scan")
    check_cmd.add_argument("--rule", required=True)
    check_cmd.add_argument("--plot")
    check_cmd.add_argument("--af", help="antenna-factor freq_mhz,value_db CSV")
    check_cmd.add_argument("--cable", help="cable-loss freq_mhz,value_db CSV")
    check_cmd.add_argument("--preamp", help="preamp-gain freq_mhz,value_db CSV")
    check_cmd.add_argument("--pk-screen", action="store_true", help="use PK results as QP/AV screens")
    scope_cmd = sub.add_parser("scope")
    scope_cmd.add_argument("highest", type=float)
    args = parser.parse_args(argv)
    try:
        if args.command == "scope":
            print(f"{upper_frequency_mhz(args.highest):g} MHz")
            return 0
        line = _rule(args.rule)
        if args.command == "limit":
            print(f"{limit_at(line, args.frequency):.2f} {line.unit}; {line.rule}")
            return 0
        scan = read_scan(args.scan)
        corrections = {"antenna_factor": read_correction_table(args.af) if args.af else None,
                       "cable_loss": read_correction_table(args.cable) if args.cable else None,
                       "preamp_gain": read_correction_table(args.preamp) if args.preamp else None}
        rows = margins(scan, line, pk_screen=args.pk_screen, **corrections)
        # §15.35(b) provides a companion PK line wherever the radiated limit is AV.
        if line.unit == "dBuV/m":
            rows += margins(scan, peak_from_average(line), pk_screen=args.pk_screen, **corrections)
        selected = worst(rows)
        print(text_table(selected))
        # A point counts as skipped only if no limit line checked it (each point meets two lines).
        checked = {id(row.point) for row in rows if row.result != "skipped"}
        unchecked = [row for row in rows if row.result == "skipped" and id(row.point) not in checked]
        reasons: dict[str, int] = {}
        for row in {id(r.point): r for r in unchecked}.values():
            reasons[row.reason] = reasons.get(row.reason, 0) + 1
        print(f"Points checked: {len(checked)} of {len(scan)}")
        for reason, count in sorted(reasons.items()):
            print(f"  not checked ({count}): {reason}")
        if args.plot:
            plot(scan, line, rows, args.plot)
        return 1 if any(row.result == "fail" for row in rows) else 0
    except ValueError as exc:
        parser.error(str(exc))
    return 2


if __name__ == "__main__":
    sys.exit(main())
