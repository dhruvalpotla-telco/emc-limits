# emc-limits

FCC Part 15 emission limits as tested Python code.

Give it an emissions scan. It picks the right limit line, moves your measurement to the rule's distance, applies the right detector, adds your antenna factor and cable loss, and tells you the worst margins.

Every limit points to the paragraph of 47 CFR it comes from.

![Example scan against the Class B limit](figures/example_margin_plot.png)

*The scan is synthetic, made by `examples/make_example_scan.py`. The 100 MHz spike fails by 3.5 dB on purpose.*

## What it covers

| Rule | What the code does |
|---|---|
| 15.109(a), (b) | Radiated limits for unintentional radiators. Class B at 3 m, Class A at 10 m. |
| 15.209(a) | General radiated limits, 9 kHz and up, with the 300 m / 30 m / 3 m distances of its table. |
| 15.107(a), (b) | Conducted AC-line limits, quasi-peak and average. The 0.15–0.5 MHz Class B limit falls with the log of frequency. |
| 15.109(c), 15.209(b), 15.107 | The tighter limit at a band edge. Where two bands use different distances (15.209 at 490 kHz), they are compared at the same distance first. |
| 15.31(f) | Distance extrapolation: 20 dB/decade at and above 30 MHz, 40 dB/decade below. |
| 15.35(b) | Radiated limits: average detector above 1 GHz, and a peak limit 20 dB above every radiated average limit, also in the average-detector bands of 15.209 below 1 GHz. |
| 15.209(d) | Which detector applies at which frequency. |
| 15.33(b)(1) | Unintentional radiators: how high you must scan, from the highest frequency in the device. (Intentional radiators follow 15.33(a), which is not encoded.) |

Not covered: CISPR 32 / ICES-003 tables (they come from a paid standard), and the band-specific limits of 15.247, 15.407 and the like.

## Use it

```bash
pip install -e ".[plot,test]"

emc limit 15.109B 100          # 43.52 dBuV/m; 47 CFR 15.109(a)
emc limit 15.209 0.2           # 21.58 dBuV/m; 47 CFR 15.209(a)  (at 300 m)
emc scope 2400                 # 12000 MHz: 5th harmonic, 15.33(b)(1), unintentional radiators
emc check examples/example_scan_classB.csv --rule 15.109B --plot margins.png
```

```
freq MHz detector  level  limit margin result
-------- -------- ------ ------ ------ ------------
 100.000       QP  47.00  43.52  -3.48 FAIL
  50.000       QP  35.26  40.00   4.74 PASS
  45.000       QP  34.05  40.00   5.95 PASS
  75.000       QP  33.74  40.00   6.26 PASS
 150.000       QP  37.15  43.52   6.37 PASS
2730.000       AV  31.99  53.98  21.99 PASS
Points checked: 1195 of 1195
```

`emc check` exits with 1 if any point fails, so it can gate a script.

Rules: `15.109A`, `15.109B`, `15.209`, `15.107AQP`, `15.107AAV`, `15.107BQP`, `15.107BAV`.

### Raw receiver readings

A scan straight off the receiver is in dBµV, not dBµV/m. Give the correction tables and the tool does the sum a lab does:

field strength = reading + antenna factor + cable loss − preamp gain

```bash
emc check examples/example_scan_classB_raw_readings.csv --rule 15.109B \
    --af examples/antenna_factor_example.csv \
    --cable examples/cable_loss_example.csv \
    --preamp examples/preamp_example.csv
```

Tables are `freq_mhz,value_db` CSVs. Values are interpolated on a log-frequency axis and never extrapolated: a point outside a table is reported as not checked, with the reason. The example tables are synthetic.

### Peak readings as a screen

For the same signal, peak ≥ quasi-peak ≥ average. So a peak pre-scan that passes the QP or AV limit passes for sure.

`--pk-screen` uses peak points that way. A screen that passes is a pass. A screen that fails is marked **inconclusive: re-measure with QP/AV**, never a fail.

## Scan format

```
freq_mhz,level,detector,distance_m
100.0,47.0,QP,3
```

`detector` is `QP`, `AV` or `PK`. `distance_m` is optional; if it differs from the rule's distance, the level is moved with 15.31(f). Lines starting with `#` are ignored.

## Library

```python
from emclimits.limits import radiated_15_109, limit_at, peak_from_average
from emclimits.scan import read_scan, margins, worst

line = radiated_15_109("B")
rows = margins(read_scan("scan.csv"), line) + margins(read_scan("scan.csv"), peak_from_average(line))
for row in worst(rows):
    print(row.point.freq_mhz, row.margin_db, row.result)
```

## Checks

`make test` runs the tests. Each one names the paragraph it checks: every row of every table, both band edges, the detector bands, the distance rules, the corrections and the CLI exit codes.

`make figures` rebuilds the three figures.

![Class A vs Class B at 3 m](figures/class_a_vs_b_at_3m.png)

![Conducted limits](figures/conducted_limits.png)

## Limits of this tool

- It checks numbers against the rule text. It is not a substitute for ANSI C63.4 / C63.10 test methods, a calibrated setup or a test lab.
- The far-field conversion `EIRP (dBm) = E (dBµV/m) + 20 log10(d) − 104.77` assumes the far field.
- The rule text is from eCFR as of 1 December 2026. Rules change; check the current text before relying on a value.

MIT License.
