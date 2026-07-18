"""
╔══════════════════════════════════════════════════════════════════════════════╗
║          IoT Solar Tracker — Network Monitoring Service  v2.0               ║
║          ESP32 Node Monitor via ThingSpeak API                              ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  Features:                                                                  ║
║    • Connection timeout detection  (created_at vs. current UTC)             ║
║    • Application data-gap detection (ThingSpeak entry_id sequence)          ║
║    • ThingSpeak API RTT measurement (per-request round trip in ms)          ║
║    • Data consumption tracking     (cumulative KB / MB counter)             ║
║    • Instant Gmail alerts          (SMTP with App Password + cooldown)      ║
║    • Structured logging            (file + stdout, DEBUG/INFO levels)       ║
║    • Crash-proof retry loop        (never stops on network errors)          ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

# ── Standard library ──────────────────────────────────────────────────────────
import os
import sys
import time
import logging
import smtplib
import json
import socket
from logging.handlers import RotatingFileHandler
from datetime import datetime, timezone
from dataclasses import dataclass, field
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

# ── Third-party ───────────────────────────────────────────────────────────────
import requests
from dotenv import load_dotenv

try:
    import firebase_admin
    from firebase_admin import credentials, db
except ImportError:  # Firebase reporting is optional for the monitor.
    firebase_admin = None
    credentials = None
    db = None

# ══════════════════════════════════════════════════════════════════════════════
#  STEP 1 — Load environment variables from .env file
# ══════════════════════════════════════════════════════════════════════════════
load_dotenv()


def _require_env(key: str) -> str:
    """
    Read a mandatory environment variable.
    Terminates immediately if the variable is absent,
    preventing the service from starting with incomplete configuration.
    """
    value = os.getenv(key)
    if not value:
        print(f"[FATAL] Required environment variable '{key}' is missing from .env — aborting.")
        sys.exit(1)
    return value


def _env_bool(key: str, default: bool = False) -> bool:
    """Read a boolean environment variable using common true/false values."""
    raw = os.getenv(key)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


# ══════════════════════════════════════════════════════════════════════════════
#  STEP 2 — Configure logging (rotating file + stdout)
# ══════════════════════════════════════════════════════════════════════════════
def _setup_logging() -> logging.Logger:
    """
    Creates a logger that writes simultaneously to:
      - network_monitor.log  (persistent file, append mode)
      - stdout               (live console / Docker logs)

    Format:  YYYY-MM-DD HH:MM:SS | LEVEL    | message
    """
    log_file = os.getenv("LOG_FILE", "network_monitor.log")
    logger   = logging.getLogger("iot_monitor")
    logger.setLevel(logging.DEBUG)

    # Avoid duplicate handlers when a test runner reloads the module.
    if logger.handlers:
        return logger

    fmt = logging.Formatter(
        fmt     = "%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt = "%Y-%m-%d %H:%M:%S",
    )

    # Handler 1 — persistent log file
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=int(os.getenv("LOG_MAX_BYTES", "5000000")),
        backupCount=int(os.getenv("LOG_BACKUP_COUNT", "3")),
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(fmt)

    # Handler 2 — terminal / Docker stdout
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(fmt)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    return logger


# ══════════════════════════════════════════════════════════════════════════════
#  STEP 3 — Immutable configuration dataclass
# ══════════════════════════════════════════════════════════════════════════════
@dataclass(frozen=True)
class Config:
    """
    All service parameters in one place.
    frozen=True guarantees values cannot be mutated at runtime.
    Loaded once at startup from environment variables / .env file.
    """

    # ThingSpeak
    channel_id:      str
    read_api_key:    str

    # Monitoring thresholds
    poll_interval:   int    # Seconds between each API poll
    timeout_thresh:  int    # Silence threshold before declaring disconnection (s)
    loss_threshold:  int    # Missing ThingSpeak entries that trigger an alert
    retry_delay:     int    # Seconds to wait before retrying after a local error

    # Gmail alerts are optional so monitoring still works during a demo.
    email_alerts_enabled: bool
    gmail_sender:          Optional[str]
    gmail_password:        Optional[str]
    alert_recipient:       Optional[str]

    @property
    def feed_url(self) -> str:
        """ThingSpeak REST endpoint for the latest feed entry."""
        return (
            f"https://api.thingspeak.com/channels/{self.channel_id}"
            f"/feeds/last.json"
        )

    @classmethod
    def from_env(cls) -> "Config":
        """Factory: build a Config from environment variables."""
        return cls(
            channel_id      = _require_env("THINGSPEAK_CHANNEL_ID"),
            read_api_key    = _require_env("THINGSPEAK_READ_API_KEY"),
            email_alerts_enabled = _env_bool("EMAIL_ALERTS_ENABLED", False),
            gmail_sender    = os.getenv("GMAIL_SENDER"),
            gmail_password  = os.getenv("GMAIL_APP_PASSWORD"),
            alert_recipient = os.getenv("ALERT_RECIPIENT_EMAIL"),
            poll_interval   = int(os.getenv("POLL_INTERVAL_SEC",       "16")),
            timeout_thresh  = int(os.getenv("TIMEOUT_THRESHOLD_SEC",   "35")),
            loss_threshold  = int(os.getenv(
                "ENTRY_GAP_THRESHOLD",
                os.getenv("PACKET_LOSS_THRESHOLD", "3"),
            )),
            retry_delay     = int(os.getenv("RETRY_DELAY_SEC",         "30")),
        )


# ══════════════════════════════════════════════════════════════════════════════
#  STEP 4 — Single-poll snapshot data model
# ══════════════════════════════════════════════════════════════════════════════
@dataclass
class FeedSnapshot:
    """
    Represents one ThingSpeak API response at a specific point in time.

    ThingSpeak field mapping (Solar Tracker project):
        field1 = V_PV       field2 = V_Batt     field3 = Amp
        field4 = Power_W    field5 = Ideal_W     field6 = UV_Ideal
        field7 = UV_Actual  field8 = Dust_Ratio
    """
    entry_id:       int
    created_at:     datetime
    field1:         Optional[float]   # V_PV
    field2:         Optional[float]   # V_Batt
    field3:         Optional[float]   # Amp
    field4:         Optional[float]   # Power_W
    field5:         Optional[float]   # Ideal_Power_W
    field6:         Optional[float]   # UV_Ideal
    field7:         Optional[float]   # UV_Actual
    field8:         Optional[float]   # Dust_Ratio
    latency_ms:     float
    response_bytes: int
    request_bytes:  int

    @classmethod
    def from_api_response(
        cls,
        data:           dict,
        latency_ms:     float,
        response_bytes: int,
        request_bytes:  int,
    ) -> "FeedSnapshot":
        """
        Parse a raw ThingSpeak JSON dict into a typed FeedSnapshot.
        All field conversions are safe-guarded against None / bad values.
        """

        def _f(key: str) -> Optional[float]:
            """Safe string-to-float conversion; returns None on failure."""
            raw = data.get(key)
            if raw is None:
                return None
            try:
                return float(raw)
            except (ValueError, TypeError):
                return None

        return cls(
            entry_id       = int(data["entry_id"]),
            created_at     = datetime.fromisoformat(
                data["created_at"].replace("Z", "+00:00")
            ),
            field1         = _f("field1"),
            field2         = _f("field2"),
            field3         = _f("field3"),
            field4         = _f("field4"),
            field5         = _f("field5"),
            field6         = _f("field6"),
            field7         = _f("field7"),
            field8         = _f("field8"),
            latency_ms     = latency_ms,
            response_bytes = response_bytes,
            request_bytes  = request_bytes,
        )

    @property
    def total_bytes(self) -> int:
        """Total bytes exchanged for this transaction (request + response)."""
        return self.request_bytes + self.response_bytes


# ══════════════════════════════════════════════════════════════════════════════
#  STEP 5 — Cumulative statistics tracker
# ══════════════════════════════════════════════════════════════════════════════
@dataclass
class NetworkStats:
    """
    Accumulates session-wide network metrics.
    Updated after every successful poll cycle.
    """
    total_polls:          int  = 0
    total_bytes_consumed: int  = 0
    total_disconnections: int  = 0
    total_packets_lost:   int  = 0
    duplicate_polls:      int  = 0
    last_entry_id:        int  = 0
    latency_samples:      list = field(default_factory=list)

    @property
    def total_kb(self) -> float:
        return self.total_bytes_consumed / 1_024

    @property
    def total_mb(self) -> float:
        return self.total_bytes_consumed / (1_024 * 1_024)

    @property
    def avg_latency_ms(self) -> float:
        if not self.latency_samples:
            return 0.0
        return sum(self.latency_samples) / len(self.latency_samples)

    @property
    def max_latency_ms(self) -> float:
        return max(self.latency_samples) if self.latency_samples else 0.0

    def update(self, snapshot: FeedSnapshot) -> None:
        """Incorporate a new snapshot into the running totals."""
        self.total_polls          += 1
        self.total_bytes_consumed += snapshot.total_bytes
        self.latency_samples.append(snapshot.latency_ms)
        # Cap the sample window to 500 entries to bound memory usage
        if len(self.latency_samples) > 500:
            self.latency_samples.pop(0)

    def record_gap(self, gap: int) -> None:
        """Register newly observed application-level channel entry gaps."""
        self.total_packets_lost += gap


# ══════════════════════════════════════════════════════════════════════════════
#  STEP 6 — Gmail alert service
# ══════════════════════════════════════════════════════════════════════════════
class AlertService:
    """
    Sends HTML-formatted alert emails via Gmail SMTP/TLS.

    Requires a Gmail App Password (not the account password).
    Built-in per-alert-type cooldown prevents notification flooding.
    """

    SMTP_SERVER    = "smtp.gmail.com"
    SMTP_PORT      = 587
    COOLDOWN_SEC   = 300   # Minimum seconds between alerts of the same type

    def __init__(self, config: Config, logger: logging.Logger) -> None:
        self._cfg    = config
        self._logger = logger
        self._last_alert_time: dict[str, float] = {}

    def send(self, subject: str, body: str, alert_type: str) -> bool:
        """
        Dispatch an alert email with cooldown enforcement.

        Args:
            subject:    Email subject line.
            body:       Plain-text email body (also rendered as HTML).
            alert_type: Logical key used for cooldown tracking
                        (e.g. 'disconnection', 'packet_loss').

        Returns:
            True if the email was sent successfully, False otherwise.
        """
        if not self._cfg.email_alerts_enabled:
            self._logger.debug("Email alerts disabled; '%s' not sent.", alert_type)
            return False

        if not all((
            self._cfg.gmail_sender,
            self._cfg.gmail_password,
            self._cfg.alert_recipient,
        )):
            self._logger.error(
                "EMAIL ALERT CONFIG INCOMPLETE — set GMAIL_SENDER, "
                "GMAIL_APP_PASSWORD and ALERT_RECIPIENT_EMAIL."
            )
            return False

        now       = time.time()
        last_sent = self._last_alert_time.get(alert_type, 0)

        if now - last_sent < self.COOLDOWN_SEC:
            remaining = int(self.COOLDOWN_SEC - (now - last_sent))
            self._logger.debug(
                "Alert '%s' suppressed by cooldown — %ds remaining.",
                alert_type, remaining,
            )
            return False

        try:
            msg = self._build_message(subject, body)
            with smtplib.SMTP(self.SMTP_SERVER, self.SMTP_PORT, timeout=15) as srv:
                srv.ehlo()
                srv.starttls()
                srv.login(self._cfg.gmail_sender, self._cfg.gmail_password)
                srv.sendmail(
                    self._cfg.gmail_sender,
                    self._cfg.alert_recipient,
                    msg.as_string(),
                )
            self._last_alert_time[alert_type] = now
            self._logger.info(
                "EMAIL SENT | Subject: '%s' -> %s",
                subject, self._cfg.alert_recipient,
            )
            return True

        except smtplib.SMTPAuthenticationError:
            self._logger.error(
                "SMTP AUTH FAILED — Verify GMAIL_APP_PASSWORD in .env"
            )
        except smtplib.SMTPException as exc:
            self._logger.error("SMTP ERROR: %s", exc)
        except socket.timeout:
            self._logger.error("SMTP CONNECTION TIMED OUT")
        except Exception as exc:
            self._logger.error("UNEXPECTED ALERT ERROR: %s", exc)

        return False

    def _build_message(self, subject: str, body: str) -> MIMEMultipart:
        """Construct a MIME multipart message with plain-text and HTML parts."""
        msg                      = MIMEMultipart("alternative")
        msg["Subject"]           = subject
        msg["From"]              = f"IoT Monitor <{self._cfg.gmail_sender}>"
        msg["To"]                = self._cfg.alert_recipient
        msg["X-Priority"]        = "1"
        msg["X-MSMail-Priority"] = "High"
        msg.attach(MIMEText(body,                      "plain", "utf-8"))
        msg.attach(MIMEText(self._render_html(subject, body), "html",  "utf-8"))
        return msg

    @staticmethod
    def _render_html(subject: str, body: str) -> str:
        """Render a clean, dark-themed HTML email from a plain-text body."""
        rows = "".join(
            f"<tr><td style='padding:7px 16px;border-bottom:1px solid #2d333b;'>"
            f"{line}</td></tr>"
            for line in body.splitlines()
        )
        return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"></head>
<body style="background:#0d1117;color:#e6edf3;font-family:monospace;padding:20px;">
  <div style="max-width:600px;margin:auto;border:1px solid #f85149;border-radius:8px;overflow:hidden;">
    <div style="background:#f85149;padding:16px 20px;">
      <h2 style="margin:0;color:#fff;">&#9888; {subject}</h2>
      <p style="margin:4px 0 0;color:#fff;opacity:.8;font-size:13px;">
        IoT Solar Tracker — Network Monitoring Service
      </p>
    </div>
    <table style="width:100%;border-collapse:collapse;background:#161b22;">{rows}</table>
    <div style="padding:12px 20px;background:#21262d;font-size:12px;color:#8b949e;">
      Auto-generated by IoT Network Monitor &mdash;
      {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}
    </div>
  </div>
</body>
</html>"""


# ══════════════════════════════════════════════════════════════════════════════
#  STEP 7 — ThingSpeak HTTP client with latency measurement
# ══════════════════════════════════════════════════════════════════════════════
class ThingSpeakClient:
    """
    Fetches the latest feed entry from ThingSpeak and measures network metrics.

    Measurements per request:
      - latency_ms     : HTTP request round-trip time to the ThingSpeak API
      - response_bytes : HTTP response body + serialised headers size
      - request_bytes  : estimated HTTP request size (URL + headers)
    """

    _HEADERS = {
        "User-Agent": "IoT-Monitor/2.0 (Solar-Tracker B.Sc. Project)",
        "Accept":     "application/json",
        "Connection": "close",
    }

    def __init__(self, config: Config, logger: logging.Logger) -> None:
        self._cfg     = config
        self._logger  = logger
        self._session = requests.Session()
        self._session.headers.update(self._HEADERS)

    def fetch_last(self) -> Optional[FeedSnapshot]:
        """
        Poll ThingSpeak for the most recent feed entry.

        Returns:
            FeedSnapshot on success, None on any network / parse failure.
        """
        url = self._cfg.feed_url

        approx_req_bytes = len(f"GET {url} HTTP/1.1\r\n") + sum(
            len(k) + len(v) + 4 for k, v in self._HEADERS.items()
        )

        try:
            t0        = time.perf_counter()
            response  = self._session.get(
                url,
                params={"api_key": self._cfg.read_api_key},
                timeout=10,
            )
            latency_s = time.perf_counter() - t0

            latency_ms     = latency_s * 1_000
            response_bytes = len(response.content) + len(str(response.headers))

            if response.status_code != 200:
                self._logger.warning(
                    "ThingSpeak returned HTTP %d", response.status_code
                )
                return None

            data     = response.json()
            snapshot = FeedSnapshot.from_api_response(
                data           = data,
                latency_ms     = latency_ms,
                response_bytes = response_bytes,
                request_bytes  = approx_req_bytes,
            )
            return snapshot

        except requests.exceptions.ConnectionError:
            self._logger.error(
                "NO INTERNET CONNECTION — will retry in %ds.", self._cfg.retry_delay
            )
        except requests.exceptions.Timeout:
            self._logger.error(
                "REQUEST TIMED OUT (10s threshold) — network may be congested."
            )
        except requests.exceptions.RequestException as exc:
            self._logger.error("HTTP REQUEST FAILED: %s", exc)
        except (json.JSONDecodeError, KeyError, ValueError) as exc:
            self._logger.error("FAILED TO PARSE ThingSpeak JSON RESPONSE: %s", exc)

        return None

    def close(self) -> None:
        """Close the underlying HTTP session cleanly."""
        self._session.close()


# ══════════════════════════════════════════════════════════════════════════════
#  STEP 8 — Monitor engine (main orchestrator)
# ══════════════════════════════════════════════════════════════════════════════
class MonitorEngine:
    """
    Coordinates all components in an infinite, crash-resistant polling loop.

    Single poll cycle:
      1. Fetch latest feed entry from ThingSpeak
      2. Check connection timeout  (created_at age vs. threshold)
      3. Check application data gaps (entry_id sequence analysis)
      4. Update cumulative stats   (bandwidth, latency)
      5. Print periodic summary    (every N cycles)
      6. Dispatch email alerts     (when thresholds are exceeded)
    """

    REPORT_EVERY_N_POLLS: int = 10   # Print summary every N successful polls

    def __init__(
        self,
        config:  Config,
        logger:  logging.Logger,
        client:  ThingSpeakClient,
        alerter: AlertService,
        firebase_ref=None,
    ) -> None:
        self._cfg     = config
        self._logger  = logger
        self._client  = client
        self._alerter = alerter
        self._firebase_ref = firebase_ref
        self._stats   = NetworkStats()
        self._running = True
        self._disconnected = False

    # ── Public entry point ────────────────────────────────────────────────────
    def run(self) -> None:
        """Start the infinite monitoring loop."""
        self._logger.info("=" * 65)
        self._logger.info(
            "MONITOR START | Channel: %s | Poll interval: %ds",
            self._cfg.channel_id, self._cfg.poll_interval,
        )
        self._logger.info(
            "Thresholds    | Disconnect: >%ds silence | Entry gap: >%d/cycle",
            self._cfg.timeout_thresh, self._cfg.loss_threshold,
        )
        self._logger.info("=" * 65)

        while self._running:
            try:
                self._single_poll_cycle()
            except KeyboardInterrupt:
                self._logger.info("SHUTDOWN — Stopped by user (Ctrl+C).")
                self._running = False
                break
            except Exception as exc:
                # Last-resort safety net — the loop must never stop
                self._logger.critical(
                    "UNHANDLED EXCEPTION in main loop: %s — "
                    "resuming after %ds",
                    exc, self._cfg.retry_delay,
                )
                time.sleep(self._cfg.retry_delay)

        self._client.close()
        self._logger.info("Monitor stopped cleanly.")

    # ── Single poll cycle ──────────────────────────────────────────────────────
    def _single_poll_cycle(self) -> None:
        """Execute one complete fetch-analyse-log cycle."""
        snapshot = self._client.fetch_last()

        if snapshot is None:
            self._logger.warning(
                "Poll failed — waiting %ds before retry.", self._cfg.retry_delay
            )
            time.sleep(self._cfg.retry_delay)
            return

        self._check_disconnection(snapshot)
        self._check_entry_sequence(snapshot)
        self._stats.update(snapshot)
        self._log_reading(snapshot)

        if self._stats.total_polls % self.REPORT_EVERY_N_POLLS == 0:
            self._print_periodic_report(snapshot)

        time.sleep(self._cfg.poll_interval)

    # ── Connection timeout check ───────────────────────────────────────────────
    def _check_disconnection(self, snapshot: FeedSnapshot) -> None:
        """
        Compare the feed's created_at (UTC) against current UTC time.
        If the silence exceeds timeout_thresh seconds, fire a CRITICAL alert.
        """
        now_utc = datetime.now(timezone.utc)
        age_sec = (now_utc - snapshot.created_at).total_seconds()

        if age_sec > self._cfg.timeout_thresh:
            if self._disconnected:
                self._logger.debug(
                    "Still disconnected | Data age: %.1fs | entry_id=%d",
                    age_sec,
                    snapshot.entry_id,
                )
                return

            self._disconnected = True
            self._stats.total_disconnections += 1

            self._logger.critical(
                "DISCONNECTION DETECTED | Last data: %s UTC | "
                "Silence: %.1fs | Total events: %d",
                snapshot.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                age_sec,
                self._stats.total_disconnections,
            )

            subject = (
                f"[CRITICAL] ESP32 Connection Lost — "
                f"Channel {self._cfg.channel_id}"
            )
            body = (
                f"CRITICAL ALERT: ESP32 Node Disconnected\n"
                f"{'─' * 48}\n"
                f"Channel ID       : {self._cfg.channel_id}\n"
                f"Last data at     : {snapshot.created_at.strftime('%Y-%m-%d %H:%M:%S')} UTC\n"
                f"Current time     : {now_utc.strftime('%Y-%m-%d %H:%M:%S')} UTC\n"
                f"Silence duration : {age_sec:.1f} seconds\n"
                f"Threshold        : {self._cfg.timeout_thresh} seconds\n"
                f"Last entry ID    : {snapshot.entry_id}\n"
                f"Total incidents  : {self._stats.total_disconnections}\n"
                f"{'─' * 48}\n"
                f"ACTION REQUIRED: Check the ESP32 power supply and Wi-Fi connection."
            )
            self._alerter.send(subject, body, alert_type="disconnection")

        else:
            if self._disconnected:
                self._logger.info(
                    "CONNECTION RECOVERED | Fresh entry=%d | Data age: %.1fs",
                    snapshot.entry_id,
                    age_sec,
                )
                self._disconnected = False
            self._logger.debug(
                "Connection OK | Last data %.1fs ago | entry_id=%d | "
                "latency=%.1fms",
                age_sec, snapshot.entry_id, snapshot.latency_ms,
            )

    # ── Application sequence-gap check ─────────────────────────────────────────
    def _check_entry_sequence(self, snapshot: FeedSnapshot) -> None:
        """
        Detect ThingSpeak application-level sequence gaps.

        This is not IP packet loss. It means that one or more channel entries
        appeared between two successful monitor polls. A PCAP/retransmission
        analysis is required to claim transport/network packet loss.

        Example:
            previous entry_id = 100, current = 104
            gap = 104 - 100 - 1 = 3 missing channel entries
        """
        if self._stats.last_entry_id == 0:
            # First cycle — store as reference only
            self._stats.last_entry_id = snapshot.entry_id
            return

        delta = snapshot.entry_id - self._stats.last_entry_id

        if delta == 0:
            # Polling faster than the producer commonly returns the same entry.
            # This is a stale/duplicate poll, not a device reset.
            self._stats.duplicate_polls += 1
            self._logger.debug(
                "NO NEW CHANNEL ENTRY | entry_id=%d | Duplicate polls: %d",
                snapshot.entry_id,
                self._stats.duplicate_polls,
            )
            return

        gap = delta - 1

        if gap > 0:
            self._stats.record_gap(gap)
            self._logger.warning(
                "APPLICATION ENTRY GAP | entry_id %d -> %d | Missing: %d | "
                "Session total: %d",
                self._stats.last_entry_id, snapshot.entry_id,
                gap, self._stats.total_packets_lost,
            )

            if gap >= self._cfg.loss_threshold:
                subject = (
                    f"[WARNING] ThingSpeak Entry Gap — "
                    f"{gap} Entries Missing | Channel {self._cfg.channel_id}"
                )
                body = (
                    f"WARNING ALERT: Application-Level Data Gap Detected\n"
                    f"{'─' * 48}\n"
                    f"Channel ID          : {self._cfg.channel_id}\n"
                    f"Previous entry ID   : {self._stats.last_entry_id}\n"
                    f"Current  entry ID   : {snapshot.entry_id}\n"
                    f"Missing entries now : {gap}\n"
                    f"Alert threshold     : {self._cfg.loss_threshold}\n"
                    f"Session missing     : {self._stats.total_packets_lost}\n"
                    f"Timestamp (UTC)     : {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}\n"
                    f"{'─' * 48}\n"
                    f"SCOPE: ThingSpeak application sequence, not IP packet loss.\n"
                    f"ACTION: Check producer cadence and API rate limits, then "
                    f"inspect the PCAP for TCP retransmissions if loss is suspected."
                )
                self._alerter.send(subject, body, alert_type="entry_gap")

        elif delta < 0:
            # ThingSpeak IDs normally increase. A rollback indicates a changed
            # data source; it does not prove that the ESP32 rebooted.
            self._logger.warning(
                "CHANNEL SEQUENCE ROLLBACK | entry_id: %d -> %d | "
                "Verify channel/source configuration",
                self._stats.last_entry_id, snapshot.entry_id,
            )

        self._stats.last_entry_id = snapshot.entry_id

    # ── Per-reading debug log ─────────────────────────────────────────────────
    def _log_reading(self, snapshot: FeedSnapshot) -> None:
        """Write a single-line debug entry for every successful poll."""
        self._logger.debug(
            "READING | entry=%d | V_PV=%.2f V | V_Batt=%.3f V | "
            "Power=%.2f W | UV=%.1f | Dust=%.1f%% | "
            "latency=%.1f ms | size=%d B",
            snapshot.entry_id,
            snapshot.field1 or 0.0,
            snapshot.field2 or 0.0,
            snapshot.field4 or 0.0,
            snapshot.field6 or 0.0,
            snapshot.field8 or 0.0,
            snapshot.latency_ms,
            snapshot.total_bytes,
        )

    # ── Periodic summary ──────────────────────────────────────────────────────
    def _print_periodic_report(self, snapshot: FeedSnapshot) -> None:
        """Print a concise performance summary every REPORT_EVERY_N_POLLS cycles."""
        divider = "-" * 58
        self._logger.info(divider)
        self._logger.info("PERIODIC REPORT  |  Poll #%d", self._stats.total_polls)
        self._logger.info(
            "  Latency        avg: %.1f ms   max: %.1f ms",
            self._stats.avg_latency_ms,
            self._stats.max_latency_ms,
        )
        self._logger.info(
            "  Entry gaps     missing: %d   duplicate polls: %d   disconnections: %d",
            self._stats.total_packets_lost,
            self._stats.duplicate_polls,
            self._stats.total_disconnections,
        )
        self._logger.info(
            "  Data consumed  %.2f KB  (%.4f MB)",
            self._stats.total_kb,
            self._stats.total_mb,
        )
        self._logger.info(divider)
        self._publish_network_metrics(snapshot)

    def _publish_network_metrics(self, snapshot: FeedSnapshot) -> None:
        """Publish measured monitor values; never fabricate placeholder data."""
        if self._firebase_ref is None:
            return

        age_sec = max(
            0.0,
            (datetime.now(timezone.utc) - snapshot.created_at).total_seconds(),
        )
        try:
            self._firebase_ref.push({
                "timestamp": int(time.time()),
                "status": "Disconnected" if self._disconnected else "Stable",
                # Legacy keys retained so existing consumers do not break.
                "latency_ms": round(snapshot.latency_ms, 2),
                "packet_loss": self._stats.total_packets_lost,
                # Explicit, technically accurate metrics.
                "api_rtt_ms": round(snapshot.latency_ms, 2),
                "avg_api_rtt_ms": round(self._stats.avg_latency_ms, 2),
                "data_age_sec": round(age_sec, 2),
                "missing_entries": self._stats.total_packets_lost,
                "duplicate_polls": self._stats.duplicate_polls,
                "disconnections": self._stats.total_disconnections,
                "bytes_consumed": self._stats.total_bytes_consumed,
                "last_entry_id": snapshot.entry_id,
                "metric_scope": "ThingSpeak API / application sequence",
            })
            self._logger.info("NETWORK METRICS PUBLISHED TO FIREBASE")
        except Exception as exc:
            self._logger.error("FIREBASE METRICS PUBLISH FAILED: %s", exc)


# ══════════════════════════════════════════════════════════════════════════════
#  STEP 9 — Optional Firebase metrics sink
# ══════════════════════════════════════════════════════════════════════════════
def _init_firebase_reference(logger: logging.Logger):
    """Return the network_logs reference, or None without stopping monitoring."""
    if not _env_bool("FIREBASE_ENABLED", True):
        logger.info("Firebase metrics disabled by configuration.")
        return None

    if firebase_admin is None or credentials is None or db is None:
        logger.warning("Firebase Admin SDK unavailable; metrics stay in local logs.")
        return None

    credential_path = os.getenv("FIREBASE_CREDENTIALS", "firebase_key.json")
    database_url = os.getenv(
        "FIREBASE_DATABASE_URL",
        "https://menawar-db-default-rtdb.firebaseio.com/",
    )

    if not os.path.isfile(credential_path):
        logger.warning(
            "Firebase credential file not found; metrics stay in local logs."
        )
        return None

    try:
        if not firebase_admin._apps:
            cred = credentials.Certificate(credential_path)
            firebase_admin.initialize_app(cred, {"databaseURL": database_url})
        logger.info("Firebase metrics sink connected.")
        return db.reference("network_logs")
    except Exception as exc:
        logger.warning(
            "Firebase metrics unavailable (%s); monitoring continues locally.",
            exc,
        )
        return None


# ══════════════════════════════════════════════════════════════════════════════
#  STEP 10 — Entry point
# ══════════════════════════════════════════════════════════════════════════════
def main() -> None:
    """
    Initialise all components in dependency order, then start the engine.
    Order: logging → config → client → alerter → engine.run()
    """
    logger  = _setup_logging()
    config  = Config.from_env()

    logger.info(
        "Configuration loaded | Channel: %s | Poll: %ds | "
        "Disconnect threshold: %ds | Entry-gap threshold: %d entries",
        config.channel_id,
        config.poll_interval,
        config.timeout_thresh,
        config.loss_threshold,
    )

    client  = ThingSpeakClient(config, logger)
    alerter = AlertService(config, logger)
    firebase_ref = _init_firebase_reference(logger)
    engine  = MonitorEngine(
        config,
        logger,
        client,
        alerter,
        firebase_ref=firebase_ref,
    )

    engine.run()


if __name__ == "__main__":
    main()
