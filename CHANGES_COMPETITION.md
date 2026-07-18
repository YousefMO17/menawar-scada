# Competition Patch — Change Log

## Security

- Removed the hard-coded ThingSpeak Write API Key from `solar_scada.py`.
- Added `.env.example` and secret-safe `.gitignore` rules.
- Firebase and email credentials are no longer required for offline/local operation.

## Network monitoring correctness

- Replaced fixed Firebase values (`latency_ms=120`, `packet_loss=0`) with measured values.
- Distinguished ThingSpeak API RTT, data freshness, and application-level entry gaps.
- Fixed repeated `entry_id` being falsely reported as an ESP32/device reset.
- A disconnection is now counted once per incident, with an explicit recovery event.
- Added rotating logs and optional email alerts.

## SCADA reliability

- Added local CSV schema validation and safe rotation for incompatible files.
- Corrected the supplied `LOCAL_DATABASE_LOG.csv` header from 9 to 11 columns.
- Added graceful local-only operation when ThingSpeak or Firebase is unavailable.
- Recorded actual last-success timestamps and ThingSpeak entry IDs in the UI.

## Competition interface

- Added an explicit Digital Twin / simulated-data badge.
- Added verified ThingSpeak and Firebase write status instead of “key configured”.
- Collapsed the raw terminal by default so operational KPIs remain clearer.
- Added a standalone offline pre-flight checker.

## Deliberately unchanged

- AI model, Flutter application, ESP32 firmware and TalkBack execution logic.
- Existing simulation physics and visual identity.
- Field 5 behavior pending confirmation with the AI/data owner.
