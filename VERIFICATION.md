# Verification Record

Verified on 2026-07-18 using Python 3.12 and Streamlit 1.59.2.

## Passed

- Python syntax compilation for `solar_scada.py`, `monitor.py`, `preflight_check.py`, and tests.
- Five automated tests:
  - duplicate ThingSpeak entry handling;
  - application entry-gap counting;
  - one-event disconnection tracking and recovery;
  - measured Firebase network payload;
  - Streamlit dashboard render without cloud credentials.
- Offline pre-flight check.
- CSV integrity:
  - training data: 3,903 data rows × 16 columns;
  - local log: 5,335 data rows × 11 columns;
  - historical replay: 10,081 data rows × 11 columns.
- Secret scan: no supplied/known API keys or credential files in the deliverable.

## Deliberately not executed

- No real ThingSpeak write was made because the regenerated key must remain on the user's machine.
- No real Firebase write was made because the service-account file was intentionally not supplied.
- No Gmail alert was sent because email alerts default to disabled.

Run `python preflight_check.py` after configuring the local `.env`, then perform one controlled write to each cloud service on the competition laptop.
