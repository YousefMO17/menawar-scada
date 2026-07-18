# MENAWAR PCAP — Sanitized Network Evidence

Source reviewed: `iot_solar_tracker.pcap`. The capture itself is deliberately excluded from the shareable competition package because it contains clear-text HTTP query data and may expose the old API key.

## Measured results

| Metric | Result |
|---|---:|
| Capture duration | 86,384.180 s (~24 h) |
| Ethernet frames | 27,000 |
| Capture bytes | 3,654,063 bytes |
| Average capture rate | 0.338 kbit/s |
| ThingSpeak update requests | 5,400 |
| HTTP responses | 5,400 |
| HTTP status | 100% `200 OK` |
| Accepted numeric response bodies | 5,400 |
| Rejected response body (`0`) | 0 |
| Mean request interval | 16.000004 s |
| Minimum / maximum interval | 15.934411 / 16.068273 s |
| Mean HTTP response time | 69.587 ms |
| Median HTTP response time | 69.409 ms |
| P95 HTTP response time | 92.987 ms |
| Maximum HTTP response time | 99.784 ms |
| TCP payload retransmissions observed | 0 |
| TCP RST observed | 0 |

The trace contains only TCP traffic between one private node (`192.168.1.105`) and the ThingSpeak endpoint, using HTTP port 80 and `GET /update` every ~16 seconds.

## Correct interpretation

- The 16-second cadence complies with the configured publishing interval in the project.
- Every captured update received `200 OK` and a non-zero numeric ThingSpeak entry ID.
- No TCP payload retransmission appears in this capture, so this evidence does not show network packet loss during the recorded period.
- The monitor's `entry_id` gaps remain an application-level observation and must not be presented as IP packet loss.
- HTTP response time in the PCAP is approximately 70 ms average; the live monitor may produce a different RTT because it measures from a different machine and time.

## Security finding

The captured device communication uses unencrypted HTTP port 80. Query parameters are visible in the trace, which can expose the ThingSpeak Write API Key and sensor values.

- The updated Python SCADA already uses `https://api.thingspeak.com/update`.
- The hardware owner should migrate the ESP32 request to HTTPS/TLS on port 443 and rotate the exposed key.
- Do not distribute the raw PCAP publicly or place it in a public GitHub repository.

## Capture limitation

The PCAP contains a highly regular five-frame pattern per update and does not include DNS, TLS, FIN, or RST teardown traffic. Present it as a filtered communication trace, not as a complete view of every packet on the network.
