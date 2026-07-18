"""Offline pre-flight checks for the MENAWAR competition demo."""

from __future__ import annotations

import csv
import importlib.util
import os
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent

CSV_SCHEMAS = {
    "ULTIMATE_CLEAN_TRAINING_DATA.csv": [
        "Date", "Time", "Latitude", "V_PV", "V_Batt", "Amp", "Power_W",
        "Ideal_Power_W", "Temp_C", "UV_Ideal", "UV_Actual", "Dust_Ratio",
        "Label", "V_Diff", "SOC_Percentage", "Battery_Alert",
    ],
    "LOCAL_DATABASE_LOG.csv": [
        "Timestamp", "V_PV", "V_Batt", "SOC_%", "Amp", "Power_W",
        "Ideal_Power_W", "UV_Ideal", "UV_Actual", "Dust_Ratio", "Scenario",
    ],
    "HISTORICAL_REPLAY_LOG.csv": [
        "Timestamp", "V_PV", "V_Batt", "SOC_%", "Amp", "Power_W",
        "Ideal_Power_W", "UV_Ideal", "UV_Actual", "Dust_Ratio", "Scenario",
    ],
}

REQUIRED_FILES = [
    "solar_scada.py",
    "monitor.py",
    "requirements.txt",
    "logo.png",
    *CSV_SCHEMAS,
]

REQUIRED_IMPORTS = [
    "streamlit",
    "firebase_admin",
    "pandas",
    "requests",
    "numpy",
    "plotly",
    "dotenv",
]


def result(ok: bool, label: str, detail: str = "") -> None:
    icon = "PASS" if ok else "FAIL"
    suffix = f" — {detail}" if detail else ""
    print(f"[{icon}] {label}{suffix}")


def check_csv(path: Path, expected_header: list[str]) -> tuple[bool, str]:
    try:
        with path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.reader(handle)
            header = next(reader)
            if header != expected_header:
                return False, f"header has {len(header)} columns; expected {len(expected_header)}"

            row_count = 0
            for row_number, row in enumerate(reader, start=2):
                row_count += 1
                if len(row) != len(expected_header):
                    return False, f"row {row_number} has {len(row)} columns"
        return True, f"{row_count} data rows"
    except (OSError, csv.Error, StopIteration) as exc:
        return False, str(exc)


def main() -> int:
    failures = 0
    print("MENAWAR Competition Pre-flight\n")

    for name in REQUIRED_FILES:
        exists = (ROOT / name).is_file()
        result(exists, f"File: {name}")
        failures += int(not exists)

    print("\nCSV integrity")
    for name, schema in CSV_SCHEMAS.items():
        path = ROOT / name
        if not path.is_file():
            continue
        ok, detail = check_csv(path, schema)
        result(ok, name, detail)
        failures += int(not ok)

    print("\nPython packages")
    for module in REQUIRED_IMPORTS:
        available = importlib.util.find_spec(module) is not None
        result(available, module, "install requirements.txt" if not available else "")
        failures += int(not available)

    print("\nConfiguration (warnings do not fail offline demo)")
    print(
        "[INFO] ThingSpeak write: "
        + ("configured" if os.getenv("THINGSPEAK_WRITE_API_KEY") else "not configured")
    )
    firebase_path = ROOT / os.getenv("FIREBASE_CREDENTIALS", "firebase_key.json")
    print(
        "[INFO] Firebase credential: "
        + ("available" if firebase_path.is_file() else "not available — local CSV mode")
    )

    leaked_key_pattern = re.compile(
        r"WRITE_API_KEY\s*=\s*['\"][A-Za-z0-9_-]{12,}['\"]"
    )
    leaked = []
    for source_name in ("solar_scada.py", "monitor.py"):
        text = (ROOT / source_name).read_text(encoding="utf-8")
        if leaked_key_pattern.search(text):
            leaked.append(source_name)
    no_leak = not leaked
    result(no_leak, "No hard-coded ThingSpeak write key", ", ".join(leaked))
    failures += int(not no_leak)

    print()
    if failures:
        print(f"PRE-FLIGHT FAILED: {failures} blocking issue(s).")
        return 1
    print("PRE-FLIGHT PASSED: project structure is competition-ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
