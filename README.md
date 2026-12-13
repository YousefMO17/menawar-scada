# MENAWAR · SCADA Dashboard & Network Monitor ☀️📡

Data-collection dashboard and network-health monitor for **MENAWAR**, an AI-powered dual-axis solar tracker built as a team project. This repository holds the Python side: a Streamlit SCADA panel, a ThingSpeak/Firebase telemetry pipeline and a standalone monitor that detects outages and data gaps from the ESP32 node.

> **Scope:** the AI model, Flutter app and ESP32 firmware are owned by other team members and live elsewhere. The dashboard can run on a clearly labelled **Digital Twin** (simulated data) when the hardware is offline.

## Architecture

```mermaid
flowchart LR
    S["ESP32 node<br/>or Digital Twin"] -->|8 fields · HTTP today, HTTPS planned| T["ThingSpeak channel"]
    S --> F["Firebase<br/>sensor_readings"]
    T --> A["AI dashboard<br/>(team, separate repo)"]
    T --> D["Streamlit SCADA<br/>solar_scada.py"]
    M["Network monitor<br/>monitor.py"] -->|poll every ~16 s| T
    M --> N["Firebase<br/>network_logs"]
    M -.->|optional| E["Gmail alert"]
```

## What it does

- **SCADA dashboard** (`solar_scada.py`): live PV voltage, current, power, battery state of charge, UV and dust ratio, with local CSV logging and schema validation.
- **Network monitor** (`monitor.py`): measures ThingSpeak API round-trip time, data freshness and entry-ID gaps; counts each outage once with an explicit recovery event; rotating logs; optional email alerts with cooldown.
- **Pre-flight check** (`preflight_check.py`): offline check of dependencies, CSV schemas and configuration before a demo.

## Security work

| Finding | Action |
|:--|:--|
| Write API key was hard-coded in source | Moved to `.env` (see `.env.example`); `.gitignore` blocks `.env`, key files and Firebase credentials |
| 24-hour PCAP showed the device using clear-text HTTP on port 80, exposing the key in query strings | Python side uses HTTPS; firmware migration to TLS and key rotation recommended ([PCAP_EVIDENCE.md](PCAP_EVIDENCE.md)) |
| Firebase rules not yet verified | Listed as an open check: rules must not allow public read/write |

## Quick start

```bash
git clone https://github.com/YousefMO17/menawar-scada.git
cd menawar-scada
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # fill in your own keys locally; never commit .env
python preflight_check.py   # offline sanity check
streamlit run solar_scada.py
python monitor.py           # in a second terminal
```

Without cloud keys the dashboard runs in local-only mode.

## Tests

```bash
python -m unittest discover tests
```

Covers duplicate-entry handling, entry-gap counting, single-event outage tracking with recovery, the Firebase network payload, and a dashboard render without credentials. See [VERIFICATION.md](VERIFICATION.md) for the last verified run.

## Measured results (from the PCAP review)

- 5,400 updates over ~24 h, all `200 OK`
- Mean HTTP response time ≈ 70 ms (P95 ≈ 93 ms)
- No TCP retransmissions in the captured window

## Repository layout

```
solar_scada.py        Streamlit SCADA dashboard
monitor.py            Network health monitor
preflight_check.py    Offline pre-demo checks
tests/                pytest suite
*.csv                 Training data, local log and replay data
INTEGRATION_NOTES.md  Data path and Firebase schema
PCAP_EVIDENCE.md      Sanitized network evidence
```

## Team

Built as part of the MENAWAR team project at MTI University.
