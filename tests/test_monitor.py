from __future__ import annotations

import logging
import unittest
from datetime import datetime, timedelta, timezone

from monitor import AlertService, Config, FeedSnapshot, MonitorEngine, ThingSpeakClient


class DummyClient:
    def close(self):
        pass


class DummyAlerter:
    def __init__(self):
        self.calls = []

    def send(self, subject, body, alert_type):
        self.calls.append((subject, body, alert_type))
        return True


class DummyFirebaseRef:
    def __init__(self):
        self.payloads = []

    def push(self, payload):
        self.payloads.append(payload)


def snapshot(entry_id: int, age_seconds: float = 0, latency_ms: float = 42.5):
    return FeedSnapshot(
        entry_id=entry_id,
        created_at=datetime.now(timezone.utc) - timedelta(seconds=age_seconds),
        field1=13.0,
        field2=12.5,
        field3=0.7,
        field4=9.1,
        field5=20.0,
        field6=8.0,
        field7=7.8,
        field8=4.0,
        latency_ms=latency_ms,
        response_bytes=600,
        request_bytes=300,
    )


class MonitorEngineTests(unittest.TestCase):
    def setUp(self):
        self.config = Config(
            channel_id="123",
            read_api_key="read-key",
            poll_interval=16,
            timeout_thresh=35,
            loss_threshold=3,
            retry_delay=1,
            email_alerts_enabled=False,
            gmail_sender=None,
            gmail_password=None,
            alert_recipient=None,
        )
        self.logger = logging.getLogger(f"monitor-test-{id(self)}")
        self.logger.addHandler(logging.NullHandler())
        self.alerter = DummyAlerter()
        self.firebase = DummyFirebaseRef()
        self.engine = MonitorEngine(
            self.config,
            self.logger,
            DummyClient(),
            self.alerter,
            firebase_ref=self.firebase,
        )

    def test_same_entry_is_duplicate_not_reset_or_loss(self):
        self.engine._check_entry_sequence(snapshot(100))
        self.engine._check_entry_sequence(snapshot(100))
        self.assertEqual(self.engine._stats.duplicate_polls, 1)
        self.assertEqual(self.engine._stats.total_packets_lost, 0)
        self.assertEqual(self.engine._stats.last_entry_id, 100)

    def test_entry_gap_counts_missing_entries(self):
        self.engine._check_entry_sequence(snapshot(100))
        self.engine._check_entry_sequence(snapshot(104))
        self.assertEqual(self.engine._stats.total_packets_lost, 3)
        self.assertEqual(len(self.alerter.calls), 1)
        self.assertEqual(self.alerter.calls[0][2], "entry_gap")

    def test_disconnection_counted_once_then_recovers(self):
        self.engine._check_disconnection(snapshot(100, age_seconds=100))
        self.engine._check_disconnection(snapshot(100, age_seconds=120))
        self.assertEqual(self.engine._stats.total_disconnections, 1)
        self.assertTrue(self.engine._disconnected)

        self.engine._check_disconnection(snapshot(101, age_seconds=1))
        self.assertFalse(self.engine._disconnected)

    def test_firebase_payload_uses_measured_values(self):
        snap = snapshot(200, age_seconds=2, latency_ms=77.25)
        self.engine._stats.update(snap)
        self.engine._publish_network_metrics(snap)

        payload = self.firebase.payloads[-1]
        self.assertEqual(payload["latency_ms"], 77.25)
        self.assertEqual(payload["api_rtt_ms"], 77.25)
        self.assertEqual(payload["last_entry_id"], 200)
        self.assertIn("data_age_sec", payload)
        self.assertNotEqual(payload["latency_ms"], 120)


if __name__ == "__main__":
    unittest.main()
