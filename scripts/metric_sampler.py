#!/usr/bin/env python3
"""Small analog simulation metric sampler.

This helper intentionally emits compact JSON so Codex can reason from scalar
metrics instead of large simulator logs or waveform dumps.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
from pathlib import Path
from typing import Any


def finite_or_none(value: float) -> float | None:
    return value if math.isfinite(value) else None


def spectre_log(path: Path) -> dict[str, Any]:
    text = path.read_text(errors="replace")
    warnings = []
    for line in text.splitlines():
        if "WARNING" in line or "ERROR" in line:
            warnings.append(line.strip())

    result: dict[str, Any] = {
        "analysis": "spectre-log",
        "status": "unknown",
        "metrics": {},
        "warnings": warnings[-20:],
    }

    unstable = re.search(
        r"magnitude of loopGain is greater than one at\s+([0-9.]+)\s*([kMGT]?Hz)",
        text,
        flags=re.IGNORECASE,
    )
    if unstable:
        scale = {"Hz": 1.0, "kHz": 1e3, "MHz": 1e6, "GHz": 1e9, "THz": 1e12}
        unit = unstable.group(2)
        freq_hz = float(unstable.group(1)) * scale.get(unit, 1.0)
        result["analysis"] = "stb"
        result["status"] = "fail"
        result["metrics"]["phase_margin_deg"] = None
        result["metrics"]["gain_margin_db"] = None
        result["metrics"]["phase_zero_crossing_hz"] = freq_hz
        result["diagnosis"] = (
            "Spectre reported positive-feedback instability: phase crosses 0 deg "
            "while |loopGain| > 1."
        )
        return result

    pm = re.search(r"phase\s*margin\s*[=:]\s*([-+0-9.eE]+)", text, re.IGNORECASE)
    gm = re.search(r"gain\s*margin\s*[=:]\s*([-+0-9.eE]+)", text, re.IGNORECASE)
    if pm:
        result["analysis"] = "stb"
        result["metrics"]["phase_margin_deg"] = finite_or_none(float(pm.group(1)))
    if gm:
        result["analysis"] = "stb"
        result["metrics"]["gain_margin_db"] = finite_or_none(float(gm.group(1)))
    if result["metrics"]:
        result["status"] = "ok"

    return result


def crossing_x(xs: list[float], ys: list[float], target: float) -> float | None:
    for i in range(1, len(xs)):
        y0 = ys[i - 1] - target
        y1 = ys[i] - target
        if y0 == 0:
            return xs[i - 1]
        if y0 * y1 <= 0 and y1 != y0:
            t = -y0 / (y1 - y0)
            return xs[i - 1] + t * (xs[i] - xs[i - 1])
    return None


def interp_y(xs: list[float], ys: list[float], x: float) -> float | None:
    for i in range(1, len(xs)):
        if xs[i - 1] <= x <= xs[i] or xs[i] <= x <= xs[i - 1]:
            if xs[i] == xs[i - 1]:
                return ys[i]
            t = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
            return ys[i - 1] + t * (ys[i] - ys[i - 1])
    return None


def ac_csv(path: Path, freq_col: str, mag_col: str, phase_col: str | None) -> dict[str, Any]:
    rows = list(csv.DictReader(path.open(newline="")))
    freq = [float(r[freq_col]) for r in rows]
    mag = [float(r[mag_col]) for r in rows]
    phase = [float(r[phase_col]) for r in rows] if phase_col else []

    dc_gain_db = mag[0] if mag else None
    ugf_hz = crossing_x(freq, mag, 0.0)
    metrics: dict[str, Any] = {
        "dc_gain_db": finite_or_none(dc_gain_db) if dc_gain_db is not None else None,
        "unity_gain_frequency_hz": finite_or_none(ugf_hz) if ugf_hz is not None else None,
    }
    if ugf_hz is not None and phase:
        ph = interp_y(freq, phase, ugf_hz)
        metrics["phase_at_ugf_deg"] = finite_or_none(ph) if ph is not None else None

    return {
        "analysis": "ac-csv",
        "status": "ok" if ugf_hz is not None else "check",
        "metrics": metrics,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_log = sub.add_parser("spectre-log")
    p_log.add_argument("path", type=Path)

    p_ac = sub.add_parser("ac-csv")
    p_ac.add_argument("path", type=Path)
    p_ac.add_argument("--freq", default="freq")
    p_ac.add_argument("--mag", default="mag_db")
    p_ac.add_argument("--phase", default=None)

    args = parser.parse_args()
    if args.cmd == "spectre-log":
        out = spectre_log(args.path)
    elif args.cmd == "ac-csv":
        out = ac_csv(args.path, args.freq, args.mag, args.phase)
    else:
        raise SystemExit(2)
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
