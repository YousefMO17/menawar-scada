# MENAWAR Integration Notes

## Verified data path

```mermaid
flowchart LR
    S["ESP32 or Digital Twin"] --> T["ThingSpeak · 8 fields"]
    S --> F["Firebase sensor_readings"]
    T --> A["Streamlit AI dashboard"]
    M["Network monitor"] --> T
    M --> N["Firebase network_logs"]
```

The public AI dashboard requests a ThingSpeak Channel ID and API credentials, so the observed integration is cloud-decoupled: the SCADA/ESP32 publishes to ThingSpeak and the AI dashboard reads from it. The SCADA does not call an AI prediction endpoint directly in the supplied code.

## Firebase schema

### `sensor_readings/{push_id}`

| Key | Type | Meaning |
|---|---|---|
| `timestamp` | integer | Unix timestamp |
| `datetime` | string | Human-readable local time |
| `v_pv` | number | PV voltage |
| `v_batt` | number | Battery voltage |
| `soc_percent` | number | Battery SOC |
| `amp` | number | PV current |
| `power_w` | number | PV power |
| `uv_actual` | number | Actual UV index |
| `dust_ratio` | number | Dust ratio % |
| `scenario` | string | Simulated operating condition |

### `network_logs/{push_id}`

| Key | Type | Meaning |
|---|---|---|
| `timestamp` | integer | Publish time |
| `status` | string | Stable or Disconnected |
| `api_rtt_ms` | number | Latest ThingSpeak API RTT |
| `avg_api_rtt_ms` | number | Session-average API RTT |
| `data_age_sec` | number | Age of latest channel reading |
| `missing_entries` | integer | Application entry gaps observed |
| `duplicate_polls` | integer | Polls with no newer entry |
| `disconnections` | integer | Distinct stale-data incidents |
| `bytes_consumed` | integer | Estimated HTTP bytes in session |
| `last_entry_id` | integer | Latest ThingSpeak sequence ID |
| `metric_scope` | string | Measurement-scope clarification |

The legacy keys `latency_ms` and `packet_loss` are also written temporarily for compatibility. They now carry measured values; `packet_loss` should be described verbally as application-level missing entries.

## Items owned by other team members

- **AI:** Mapping the eight ThingSpeak fields into the model's fourteen features and eight output classes.
- **Hardware:** HTTPS migration, sensor calibration, update cadence, and TalkBack command polling/acknowledgment.
- **Flutter:** Firebase/ThingSpeak reads and any remote control surface.

## Open checks before a full production release

1. Rotate every key visible in screenshots, source history, or the HTTP PCAP.
2. Confirm the exact `field5` definition with the AI owner; real-time and historical modes currently use different ideal-power interpretations.
3. Confirm Firebase Realtime Database Rules are not public (`.read`/`.write: true`). The supplied screenshot shows data, not the Rules tab.
4. Confirm the hardware uses HTTPS/TLS and implements TalkBack acknowledgment or an explicit command status.
5. Avoid entering Write/TalkBack keys into a public dashboard unless it has proper authentication and server-side secret handling.
