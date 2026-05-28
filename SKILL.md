---
name: analog-simulation-metrics
description: Use when doing analog IC design iterations with Spectre, Virtuoso ADE/OCEAN, ngspice, or saved waveform/log data and the goal is to reduce token usage by extracting only meaningful spec metrics such as gain, bandwidth, phase margin, power, operating point margins, settling, noise, offset, or pass/fail summaries instead of reading large logs or waveform dumps.
metadata:
  short-description: Token-efficient analog simulation metric extraction
---

# Analog Simulation Metrics

Use this skill whenever an analog design task involves repeated simulation and spec checking. The default workflow is **metric-first**: run or inspect simulations with small scripts, emit compact JSON/CSV summaries, and only read large logs, netlists, or waveforms when a metric fails or looks suspicious.

## Core Workflow

1. Identify the circuit class and specs: e.g. op amp, comparator, LDO, reference, filter, ADC block.
2. Map each spec to a small set of scalar metrics.
3. Prefer scripts that compute those metrics from ADE/OCEAN, Spectre PSF, Spectre logs, or exported CSV.
4. Return compact results: metric name, value, unit, limit, pass/fail, and one-line diagnosis.
5. If a metric is invalid, inspect only the nearest useful source: a warning line, crossing frequency, operating point row, or one plotted waveform.

Avoid pasting full simulator logs into the conversation. Use `grep`, `Select-String`, OCEAN expressions, Python parsers, or simulator measurements to extract specific points.

## Metric Patterns

For op amps:
- DC gain: low-frequency differential gain in dB.
- GBW/UGF: frequency where loop or forward gain crosses 0 dB.
- PM/GM: use STB/loop gain, not open-loop phase shortcuts; for fully differential loops prefer `cmdmprobe` or `diffstbprobe`.
- Power: `VDD * -I(VDD)` or summed rail powers.
- Output common mode: average of `vop` and `vom`.
- Swing/settling: threshold crossing, final-value error, and settling time.

For comparators:
- Offset: input crossing from Monte Carlo or swept differential input.
- Regeneration time: time from clock edge to output threshold.
- Kickback: peak disturbance at input nodes.
- Metastability: unresolved probability or time-to-decision distribution.

For LDOs/references:
- DC output, line/load regulation, dropout, quiescent current.
- Loop PM from STB at the proper injection point.
- PSRR/noise from AC or noise analyses.
- Transient undershoot/overshoot and settling time.

For ADC/front-end blocks:
- ENOB/SNDR/SFDR from sampled transient data.
- DNL/INL from code-density or ramp data.
- Aperture/settling/kickback from local waveform metrics.

## Script First

Use `scripts/metric_sampler.py` as a starting point for local log/CSV/JSON extraction. Extend or copy it into the project when the simulator/database format is project-specific.

Typical uses:

```powershell
python C:\Users\ADMIN\.codex\skills\analog-simulation-metrics\scripts\metric_sampler.py spectre-log path\to\spectre.out
python C:\Users\ADMIN\.codex\skills\analog-simulation-metrics\scripts\metric_sampler.py ac-csv path\to\ac.csv --freq freq --mag gain_db --phase phase_deg
```

For Virtuoso/ADE work, prefer a small Python bridge or OCEAN script that evaluates named calculator expressions and prints JSON. Good expression names are stable and spec-oriented, such as `dc_gain_db`, `ugf_hz`, `phase_margin_deg`, `power_w`, `vout_cm_v`, `settling_time_s`.

## Output Contract

Report results in this compact shape:

```json
{
  "analysis": "stb",
  "status": "fail",
  "metrics": {
    "phase_margin_deg": null,
    "unity_gain_frequency_hz": null
  },
  "diagnosis": "Spectre reported positive-feedback instability at 26.3027 MHz where |loopGain| > 1."
}
```

If a simulator says a metric is undefined, do not invent a numeric value. Preserve the simulator diagnosis and explain what design action follows.

## Token Discipline

- Read summaries before raw data.
- Read warning lines before full logs.
- Export crossing points before full waveforms.
- Save detailed waveform inspection for unexpected or contradictory results.
- When iterating, keep a small history table of changed design variables and resulting metrics.
