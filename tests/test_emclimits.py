"""Vectors transcribed from the cited Part 15 paragraphs."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from emclimits.cli import main
from emclimits.corrections import CorrectionTable, corrected_level, read_correction_table
from emclimits.distance import extrapolate, normalize_line
from emclimits.limits import (conducted_15_107, detector_at, limit_at, line_distance_at,
                              peak_from_average, radiated_15_109, radiated_15_209)
from emclimits.scan import ScanPoint, margins, read_scan
from emclimits.scope import upper_frequency_mhz
from emclimits.units import (dbuv_m_to_uv_m, eirp_dbm_to_field,
                             field_to_eirp_dbm, uv_m_to_dbuv_m)


def test_15109_class_b_vectors():
    line = radiated_15_109("B")
    # 47 CFR 15.109(a), and (c) at the 88 MHz shared edge.
    assert limit_at(line, 100) == pytest.approx(43.52, abs=.01)
    assert limit_at(line, 88) == pytest.approx(40.00, abs=.01)
    assert limit_at(line, 960) == pytest.approx(46.02, abs=.01)


def test_15109_class_a_distance_normalization():
    # §15.109(b): 90 µV/m at 10 m; §15.31(f)(1) moves it to 3 m.
    line = radiated_15_109("A")
    assert limit_at(line, 50) == pytest.approx(39.08, abs=.01)
    assert limit_at(normalize_line(line, 3), 50) - limit_at(line, 50) == pytest.approx(10.46, abs=.01)


@pytest.mark.parametrize(("freq", "expected"), [(.1, 27.60), (1, 27.60), (10, 29.54)])
def test_15209_values(freq, expected):
    # 47 CFR 15.209(a): 2400/F and 24000/F, with F in kHz; then 30 µV/m.
    assert limit_at(radiated_15_209(), freq) == pytest.approx(expected, abs=.01)


def test_extrapolation_and_15209_detectors():
    # §15.31(f)(2): 40 dB/decade below 30 MHz.
    assert extrapolate(10, 10, 300, 3) == pytest.approx(90)
    # §15.209(d) detector exceptions.
    assert [detector_at(f) for f in (.05, .1, .2, 1, 500, 1500)] == ["AV", "QP", "AV", "QP", "QP", "AV"]


def test_15209_detector_band_edges():
    # §15.209(d): both endpoints of its 9–90 and 110–490 kHz AV bands are AV.
    assert [detector_at(f) for f in (.009, .09, .110, .490)] == ["AV", "AV", "AV", "AV"]


def test_15107_class_b_vectors():
    # §15.107(a), including its logarithmic interval and lower edge choice.
    qp = conducted_15_107("B", "QP")
    av = conducted_15_107("B", "AV")
    assert limit_at(qp, .15) == 66
    assert limit_at(qp, .3) == pytest.approx(60.24, abs=.01)
    assert limit_at(qp, .5) == 56
    assert limit_at(qp, 5) == 56
    assert limit_at(qp, 10) == 60
    assert limit_at(av, .3) == pytest.approx(50.24, abs=.01)


def test_15107_class_a_and_1535_peak():
    # §15.107(b) lower value at 0.5 MHz; §15.35(b) peak is +20 dB.
    assert limit_at(conducted_15_107("A", "QP"), .5) == 73
    assert limit_at(peak_from_average(radiated_15_109("B")), 1001) == pytest.approx(73.98, abs=.01)


@pytest.mark.parametrize(("highest", "expected"), [(2400, 12000), (100, 1000), (108, 1000), (200, 2000), (700, 5000), (1.0, 30), (9000, 40000)])
def test_1533_scope(highest, expected):
    assert upper_frequency_mhz(highest) == expected


def test_field_eirp_round_trip():
    assert field_to_eirp_dbm(54, 3) == pytest.approx(-41.23, abs=.01)
    assert eirp_dbm_to_field(field_to_eirp_dbm(54, 3), 3) == pytest.approx(54)
    assert dbuv_m_to_uv_m(uv_m_to_dbuv_m(150)) == pytest.approx(150)


def test_read_scan_rejects_bad_columns(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("freq_mhz,level\n100,40\n", encoding="utf-8")
    with pytest.raises(ValueError, match="requires columns"):
        read_scan(path)


def test_cli_example_fails():
    # The committed synthetic example has one intentional 100 MHz failure.
    example = __file__.replace("tests/test_emclimits.py", "examples/example_scan_classB.csv")
    assert main(["check", example, "--rule", "15.109B"]) == 1


@pytest.mark.parametrize(("freq", "detector", "valid"), [(.05, "AV", True), (.2, "AV", True), (.1, "QP", False), (2400, "AV", True)])
def test_1535_peak_applies_exactly_at_average_regions(freq, detector, valid):
    # §15.35(b), including §15.209(d)'s below-1000-MHz AV regions.
    peak = peak_from_average(radiated_15_209())
    if valid:
        assert limit_at(peak, freq) == pytest.approx(limit_at(radiated_15_209(), freq) + 20)
    else:
        with pytest.raises(ValueError, match="average detector"):
            limit_at(peak, freq)


def test_1535_peak_scan_is_checked_automatically_below_1ghz(tmp_path, capsys):
    # §15.35(b): a 200 kHz PK point uses the §15.209 AV companion peak limit.
    path = tmp_path / "scan.csv"
    path.write_text("freq_mhz,level,detector\n0.2,80,PK\n", encoding="utf-8")
    assert main(["check", str(path), "--rule", "15.209"]) == 1
    assert "FAIL" in capsys.readouterr().out


def test_pk_screen_pass_and_inconclusive_never_fail():
    # §15.35(a) permits PK as a QP alternative; PK is conservatively >= QP/AV.
    line = radiated_15_109("B")
    results = margins([ScanPoint(100, 40, "PK"), ScanPoint(100, 50, "PK")], line, pk_screen=True)
    assert [row.result for row in results] == ["screen", "inconclusive"]
    assert [row.passed for row in results] == [True, None]


def test_margins_retains_detector_mismatch_with_reason():
    # A QP §15.109 limit cannot silently consume an AV measurement.
    row = margins([ScanPoint(100, 30, "AV")], radiated_15_109("B"))[0]
    assert (row.result, row.margin_db, row.reason) == ("skipped", None, "detector AV does not match required QP")


def test_correction_tables_interpolate_and_refuse_extrapolation(tmp_path):
    # Lab transducer corrections are log-frequency linear and never extrapolated.
    table = CorrectionTable(((10, 0), (100, 20)))
    assert table.at(10 ** 1.5) == pytest.approx(10)
    with pytest.raises(ValueError, match="outside correction-table range"):
        table.at(5)
    path = tmp_path / "bad.csv"
    path.write_text("freq_mhz,value_db\n10,2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="at least two"):
        read_correction_table(path)


def test_corrected_level_and_raw_example_have_identical_margins():
    # reading + antenna factor + cable loss − preamp gain.
    root = __file__.replace("tests/test_emclimits.py", "")
    af = read_correction_table(root + "examples/antenna_factor_example.csv")
    cable = read_correction_table(root + "examples/cable_loss_example.csv")
    preamp = read_correction_table(root + "examples/preamp_example.csv")
    assert corrected_level(40, 100, af, cable, preamp) == pytest.approx(33.8)
    corrected = margins(read_scan(root + "examples/example_scan_classB.csv"), radiated_15_109("B"))
    raw = margins(read_scan(root + "examples/example_scan_classB_raw_readings.csv"), radiated_15_109("B"),
                  antenna_factor=af, cable_loss=cable, preamp_gain=preamp)
    assert [row.result for row in raw] == [row.result for row in corrected]
    assert [row.margin_db for row in raw] == pytest.approx([row.margin_db for row in corrected])


def test_cli_pk_screen_exit_code_and_skip_count(tmp_path, capsys):
    # An inconclusive screen under §15.35(a) is not a failure exit code.
    path = tmp_path / "screen.csv"
    path.write_text("freq_mhz,level,detector\n100,50,PK\n", encoding="utf-8")
    assert main(["check", str(path), "--rule", "15.109B", "--pk-screen"]) == 0
    out = capsys.readouterr().out
    assert "INCONCLUSIVE" in out and "Points checked:" in out


def test_15_209_band_edge_at_490_khz_compares_limits_at_a_common_distance():
    # §15.209(a)/(b): at 0.490 MHz, 2400/F uV/m @300 m (4.9 uV/m) vs 24000/F uV/m @30 m (49 uV/m).
    # Moved to 30 m with §15.31(f)(2) 40 dB/decade, the 300 m value is 33.8 + 40 = 53.8 dBuV/m, so the
    # 30 m segment (33.80 dBuV/m @30 m) is the tighter limit.
    line = radiated_15_209()
    assert round(limit_at(line, 0.490), 2) == 33.80
    assert line_distance_at(line, 0.490) == 30


def test_cli_counts_every_example_point_as_checked(capsys):
    # Each point meets two lines (15.109 and its 15.35(b) peak line); a point is "not checked" only if neither applies.
    path = Path(__file__).resolve().parents[1] / "examples" / "example_scan_classB.csv"
    assert main(["check", str(path), "--rule", "15.109B"]) == 1  # the planted 100 MHz failure
    out = capsys.readouterr().out
    rows = list(csv.DictReader(line for line in path.open() if not line.startswith("#")))
    assert f"Points checked: {len(rows)} of {len(rows)}" in out
