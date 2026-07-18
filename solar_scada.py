"""
╔══════════════════════════════════════════════════════════════════════════════╗
║  MENAWAR — Data Collection & SCADA Control Panel v5.0                       ║
║  AI-Powered Dual-Axis Solar Tracker | Streamlit + Background Threading       ║
╚══════════════════════════════════════════════════════════════════════════════╝
Run with:  streamlit run solar_scada.py
"""

import streamlit as st

st.set_page_config(
    page_title="MENAWAR — Data Collection & SCADA",
    page_icon="☀️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Standard imports ──────────────────────────────────────────────────────────
import firebase_admin
from firebase_admin import credentials, db
import pandas as pd
import requests
import time
import random
import numpy as np
import csv
import os
import threading
import plotly.graph_objects as go
import html as _html
from datetime import datetime, timedelta, timezone
from collections import deque
from dotenv import load_dotenv

load_dotenv()

# ═══════════════════════════════════════════════════════════════════════════════
#  🎨  MENAWAR BRAND CSS  (ported exactly from app.py → inject_css)
# ═══════════════════════════════════════════════════════════════════════════════
def inject_css() -> None:
    st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&family=Space+Grotesk:wght@400;500;600;700&display=swap');

/* ══ FORCE LIGHT THEME — ALL CONTEXTS ══ */
:root,html,body,
[data-theme="light"],[data-theme="dark"],
.stApp,[data-testid="stAppViewContainer"],
[data-testid="stMain"],.main{
  background:#f4f7f2 !important;
  color:#1a2e12       !important;
  font-family:'Plus Jakarta Sans',sans-serif !important;
}

/* ── SIDEBAR ── */
[data-testid="stSidebar"]{
  background:#ffffff !important;
  border-right:1.5px solid rgba(58,125,30,.14) !important;
  box-shadow:2px 0 16px rgba(45,90,22,.07) !important;
}
[data-testid="stSidebar"] *{color:#1a2e12 !important;}
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3{
  color:#2d6a2d !important;
  font-family:'Space Grotesk',sans-serif !important;
  font-size:.7rem !important;
  letter-spacing:1.5px;
  text-transform:uppercase;
}

/* ── METRICS ── */
[data-testid="stMetric"]{
  background:#ffffff !important;
  border:1px solid rgba(58,125,30,.14) !important;
  border-radius:14px !important;
  padding:16px 18px !important;
  box-shadow:0 1px 4px rgba(45,90,22,.08),0 4px 16px rgba(45,90,22,.05) !important;
  transition:transform .2s,box-shadow .2s;
  position:relative;
}
[data-testid="stMetric"]:hover{
  transform:translateY(-2px);
  box-shadow:0 4px 14px rgba(45,90,22,.12),0 8px 32px rgba(45,90,22,.07) !important;
}
[data-testid="stMetric"]::before{
  content:'';position:absolute;top:0;left:0;right:0;height:3px;
  background:linear-gradient(90deg,#3a7d1e,#d4a030);
  border-radius:14px 14px 0 0;
}
[data-testid="stMetricLabel"]>div{
  color:#4a6741 !important;
  font-size:.65rem !important;
  font-weight:600 !important;
  letter-spacing:1px;
  text-transform:uppercase;
}
[data-testid="stMetricValue"]{
  color:#2d6a2d !important;
  font-family:'Space Grotesk',sans-serif !important;
  font-size:1.45rem !important;
  font-weight:700 !important;
}
[data-testid="stMetricDelta"]{font-size:.7rem !important;color:#4a6741 !important;}

/* ── TABS ── */
[data-testid="stTabs"] [role="tab"]{
  font-family:'Space Grotesk',sans-serif !important;
  font-size:.68rem !important;
  letter-spacing:1px;text-transform:uppercase;
  color:#4a6741 !important;
  padding:10px 18px !important;
  background:transparent !important;
}
[data-testid="stTabs"] [role="tab"][aria-selected="true"]{
  color:#3a7d1e !important;
  border-bottom:2px solid #3a7d1e !important;
  font-weight:700 !important;
}
[data-testid="stTabsContent"]{background:transparent !important;}

/* ── BUTTONS ── */
.stButton button{
  background:#ffffff !important;
  border:1.5px solid rgba(58,125,30,.35) !important;
  color:#3a7d1e !important;
  font-family:'Space Grotesk',sans-serif !important;
  font-size:.65rem !important;
  letter-spacing:1px;font-weight:600 !important;
  border-radius:10px !important;
  transition:all .2s !important;
  box-shadow:0 1px 4px rgba(45,90,22,.08) !important;
}
.stButton button:hover{
  background:rgba(58,125,30,.07) !important;
  border-color:#3a7d1e !important;
  color:#2d5a16 !important;
  transform:translateY(-1px) !important;
}
.stButton button[kind="primary"]{
  background:linear-gradient(135deg,#2d6a2d,#3a7d1e) !important;
  color:#ffffff !important;border:none !important;
  box-shadow:0 0 8px 2px rgba(58,125,30,.35) !important;
}
.stButton button[kind="primary"]:hover{opacity:.92 !important;color:#ffffff !important;}

/* ── CARDS ── */
.mn-card{
  background:#ffffff;
  border:1px solid rgba(58,125,30,.14);
  border-radius:16px;
  padding:20px 24px;
  position:relative;overflow:hidden;
  box-shadow:0 1px 4px rgba(45,90,22,.08),0 4px 16px rgba(45,90,22,.05);
  transition:transform .2s,box-shadow .2s;
  margin-bottom:10px;
  color:#1a2e12;
}
.mn-card:hover{
  transform:translateY(-2px);
  box-shadow:0 4px 14px rgba(45,90,22,.12),0 8px 32px rgba(45,90,22,.07);
}
.mn-card::before{
  content:'';
  position:absolute;top:0;left:0;right:0;height:3px;
  background:linear-gradient(90deg,#3a7d1e,#d4a030,#5aad2e);
  border-radius:16px 16px 0 0;
}

/* ── CONNECTION STATUS CARDS ── */
.conn-success-card{
  background:rgba(45,138,62,.07);
  border:1.5px solid rgba(45,138,62,.30);
  border-radius:12px;padding:12px 16px;
  display:flex;align-items:center;gap:10px;margin:8px 0;
}
.conn-error-card{
  background:rgba(220,38,38,.06);
  border:1.5px solid rgba(220,38,38,.28);
  border-radius:12px;padding:12px 16px;margin:8px 0;
}

/* ── SECTION HEADERS ── */
.mn-section{
  display:flex;align-items:center;gap:10px;
  margin:20px 0 16px 0;padding-bottom:10px;
  border-bottom:1.5px solid rgba(58,125,30,.14);
}
.mn-section-title{
  font-family:'Space Grotesk',sans-serif;
  font-weight:700;font-size:.78rem;
  color:#2d6a2d;letter-spacing:2px;text-transform:uppercase;
}

/* ── TERMINAL CARD ── */
.mn-terminal{
  background:#0d1117 !important;
  border:1px solid #21262d;
  border-radius:16px;
  padding:16px 18px;
  position:relative;overflow:hidden;
  box-shadow:0 4px 20px rgba(0,0,0,.30);
  margin-bottom:10px;
}
.mn-terminal::before{
  content:'';
  position:absolute;top:0;left:0;right:0;height:3px;
  background:linear-gradient(90deg,#39ff14,#00d4aa,#39ff14);
  border-radius:16px 16px 0 0;
  animation:termGlow 3s ease-in-out infinite;
}
.mn-terminal pre{
  color:#b3ffb3 !important;
  font-family:'Consolas','Cascadia Code','Fira Mono','SF Mono','Monaco',monospace;
  font-size:13px;
  max-height:480px;
  overflow-y:auto;
  overflow-x:auto;
  margin:0;
  white-space:pre;
  line-height:1.65;
  letter-spacing:0.02em;
}
.mn-terminal-label{
  font-size:.58rem;color:#b3ffb3;
  letter-spacing:1.5px;text-transform:uppercase;
  margin-bottom:8px;font-weight:700;opacity:.85;
}

/* ── HEADER GRADIENT DIVIDER ── */
.mn-divider{
  height:2.5px;
  background:linear-gradient(90deg,transparent,#3a7d1e,#d4a030,#5aad2e,transparent);
  border-radius:2px;margin-bottom:18px;
}

/* ── LIST ROWS ── */
.hr-row{
  display:flex;align-items:center;gap:10px;
  padding:10px 14px;border-radius:10px;margin-bottom:4px;
  background:#f8faf6;border:1px solid rgba(58,125,30,.12);
  transition:background .15s,box-shadow .15s;color:#1a2e12;
}
.hr-row:hover{background:rgba(58,125,30,.05);box-shadow:0 1px 4px rgba(45,90,22,.08);}

/* ── INPUTS ── */
[data-testid="stTextInput"] input{
  background:#f8faf6 !important;
  border:1.5px solid rgba(58,125,30,.18) !important;
  color:#1a2e12 !important;border-radius:8px !important;font-size:.8rem !important;
}
[data-testid="stTextInput"] input:focus{
  border-color:#3a7d1e !important;
  box-shadow:0 0 0 3px rgba(58,125,30,.12) !important;
}
[data-testid="stTextInput"] label{color:#4a6741 !important;}

/* ── SCROLLBAR ── */
::-webkit-scrollbar{width:5px;}
::-webkit-scrollbar-track{background:#eaf0e6;}
::-webkit-scrollbar-thumb{background:rgba(58,125,30,.35);border-radius:3px;}
::-webkit-scrollbar-thumb:hover{background:#3a7d1e;}

/* ── ANIMATIONS ── */
@keyframes termGlow{0%,100%{opacity:.7;}50%{opacity:1;}}
@keyframes mnGlow{
  0%  {filter:drop-shadow(0 0 4px rgba(58,125,30,.35)) drop-shadow(0 0 2px rgba(212,160,48,.3));}
  50% {filter:drop-shadow(0 0 14px rgba(58,125,30,.75)) drop-shadow(0 0 8px rgba(212,160,48,.65));}
  100%{filter:drop-shadow(0 0 4px rgba(58,125,30,.35)) drop-shadow(0 0 2px rgba(212,160,48,.3));}
}
@keyframes pulse{0%,100%{opacity:1;}50%{opacity:.4;}}
@keyframes slideIn{from{opacity:0;transform:translateY(8px);}to{opacity:1;transform:translateY(0);}}

.mn-logo-anim{animation:mnGlow 3s ease-in-out infinite;}
.online-dot{
  display:inline-block;width:8px;height:8px;
  background:#2d8a3e;border-radius:50%;
  animation:pulse 2s infinite;box-shadow:0 0 6px #2d8a3e;
}
.panel-content{animation:slideIn .22s ease-out;}

/* ── ALERTS ── */
[data-testid="stAlert"]{border-radius:12px !important;background:#f8faf6 !important;}

/* ── RADIO / TOGGLES ── */
[data-testid="stRadio"] label{font-size:.8rem !important;color:#1a2e12 !important;}
[data-testid="stToggle"] label{font-size:.8rem !important;color:#1a2e12 !important;}

/* ── PLOTLY ── */
.stPlotlyChart{background:transparent !important;}
.js-plotly-plot .plotly .bg{fill:transparent !important;}

/* ── MAIN BLOCK CONTAINER ── */
.main .block-container{padding-top:.75rem !important;}

/* ── GLOBAL TEXT ── */
p,span,div,label,h1,h2,h3,h4,h5,h6,li{color:#1a2e12;}
code{background:rgba(58,125,30,.08);color:#3a7d1e;}

/* ── SELECTBOX ── */
[data-baseweb="select"] *{color:#1a2e12 !important;background:#ffffff !important;}

/* ── NAV BUTTON LABEL FIX ── */
.stButton button p{margin:0 !important;}

/* ── DOWNLOAD BUTTON ── */
[data-testid="stDownloadButton"] button{
  background:linear-gradient(135deg,#2d6a2d,#3a7d1e) !important;
  color:#ffffff !important;border:none !important;
  font-family:'Space Grotesk',sans-serif !important;
  font-size:.65rem !important;letter-spacing:1px;font-weight:600 !important;
  border-radius:10px !important;
}
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
#  PLOTLY LIGHT THEME  (matches app.py exactly)
# ─────────────────────────────────────────────────────────────────────────────
PLOT_BG     = "rgba(0,0,0,0)"
PAPER_BG    = "rgba(0,0,0,0)"
GRID_COLOR  = "rgba(58,125,30,0.09)"
FONT_COLOR  = "#2d5a1a"
FONT_FAMILY = "Plus Jakarta Sans"


def light_layout(**kwargs) -> dict:
    base = dict(
        plot_bgcolor=PLOT_BG,
        paper_bgcolor=PAPER_BG,
        font=dict(family=FONT_FAMILY, color=FONT_COLOR, size=10),
        xaxis=dict(
            gridcolor=GRID_COLOR, linecolor=GRID_COLOR,
            tickfont=dict(color=FONT_COLOR), title_font=dict(color=FONT_COLOR),
        ),
        yaxis=dict(
            gridcolor=GRID_COLOR, linecolor=GRID_COLOR,
            tickfont=dict(color=FONT_COLOR), title_font=dict(color=FONT_COLOR),
        ),
        legend=dict(
            bgcolor="rgba(255,255,255,0.85)", bordercolor=GRID_COLOR,
            borderwidth=1, font=dict(color=FONT_COLOR, size=9),
        ),
        margin=dict(l=12, r=12, t=44, b=28),
    )
    base.update(kwargs)
    return base


# ═══════════════════════════════════════════════════════════════════════════════
#  ⚙️  CONFIG
# ═══════════════════════════════════════════════════════════════════════════════
WRITE_API_KEY         = os.getenv('THINGSPEAK_WRITE_API_KEY', '').strip()
THINGSPEAK_CHANNEL_ID = os.getenv('THINGSPEAK_CHANNEL_ID', '3274646').strip()
CSV_FILE              = 'ULTIMATE_CLEAN_TRAINING_DATA.csv'
LOCAL_DB_FILE         = 'LOCAL_DATABASE_LOG.csv'       # real-time simulation only
HISTORICAL_DB_FILE    = 'HISTORICAL_REPLAY_LOG.csv'    # historical replay only
THINGSPEAK_URL        = 'https://api.thingspeak.com/update'
THINGSPEAK_BULK_URL   = (
    f'https://api.thingspeak.com/channels/{THINGSPEAK_CHANNEL_ID}/bulk_update.json'
)


def _env_bool(key: str, default: bool = False) -> bool:
    raw = os.getenv(key)
    if raw is None:
        return default
    return raw.strip().lower() in {'1', 'true', 'yes', 'on'}

IDEAL_POWER      = 20.0   # W — STC rating used for battery-charging normalisation only
PANEL_PEAK_POWER = 10.5   # W — real-world field peak (hardware CSV: 14.3 V × 0.75 A ≈ 10.7 W)
CONSTANT_LOAD_W  = 3.0
API_DELAY_SEC    = 16
TIME_WARP_DELAY  = 0.5

BATT_V_MIN         = 10.50
BATT_V_START       = 12.08   # 30 % SOC on Ultracell UL 9-12 curve — production morning start
BATT_V_NIGHT_FLOOR = 12.08   # battery protection cutoff — discharge stops at 30 % SOC
BATT_V_FULL        = 14.00
BATT_CAPACITY_AH   = 9.0     # Ultracell UL 9-12 nominal capacity
CHARGE_RATE_MAX    = 0.015   # normal day → full ~1 pm; fault-heavy → full ~3-4 pm

SUNRISE_H        = 5.5    # Cairo June actual sunrise ~05:05 — use 05:30 for low-angle safety
SUNSET_H         = 19.5   # Cairo June actual sunset  ~19:25
PEAK_PV_POWER    = 10.5
SCENARIO_CADENCE = 15

# Cairo rooftop location (for Open-Meteo weather API)
CAIRO_LAT        = 30.06
CAIRO_LON        = 31.24
# Crystalline silicon temperature coefficient: -0.40 %/°C above 25 °C STC
PANEL_TEMP_COEFF = 0.004
PANEL_TEMP_STC   = 25.0

# Scenario probability weights — reflects a well-maintained hardware system:
# mostly clear-sky NORMAL operation; faults are rare, not an everyday event.
SCENARIO_NAMES   = ['NORMAL', 'SHADOW', 'SOILING', 'SHORT_CIRCUIT', 'DISCONNECT']
SCENARIO_WEIGHTS = [0.90,     0.05,     0.03,      0.01,            0.01]

# ── Auto-cleaning system thresholds ───────────────────────────────────────────
CLEANING_DUST_THRESHOLD = 60.0   # % — sprayer activates when accumulated dust ≥ this
CLEANING_DUST_POST      =  5.0   # % — residual dust after cleaning completes
CLEANING_DUR_MIN        =    2   # readings — shortest cleaning cycle
CLEANING_DUR_MAX        =    4   # readings — longest cleaning cycle
DUST_ACCUM_NORMAL       =  0.15  # %/reading — baseline Cairo background deposition
DUST_ACCUM_SOILING      =  1.50  # %/reading — Khamsin-event fast deposition
DUST_ACCUM_WIND_COEFF   =  0.05  # % per (m/s above 3 m/s) per reading

HEADERS = [
    'Timestamp', 'V_PV', 'V_Batt', 'SOC_%', 'Amp',
    'Power_W', 'Ideal_Power_W', 'UV_Ideal', 'UV_Actual',
    'Dust_Ratio', 'Scenario',
]

SCENARIO_ICONS = {
    'NIGHT_MODE':    '🌙',
    'NORMAL':        '☀️',
    'SHADOW':        '☁️',
    'SOILING':       '🌫️',
    'SHORT_CIRCUIT': '⚡',
    'DISCONNECT':    '🔌',
    'CLEANING':      '🧹',
}

# Matches app.py fault_color palette exactly
SCENARIO_COLORS = {
    'NIGHT_MODE':    '#5b6a3e',
    'NORMAL':        '#2d8a3e',
    'SHADOW':        '#d4a030',
    'SOILING':       '#c47a1e',
    'SHORT_CIRCUIT': '#991b1b',
    'DISCONNECT':    '#dc2626',
    'CLEANING':      '#0891b2',
}

FAULT_RANGES = {
    'NORMAL':        'V: 12.0–14.0 V  ·  A: 0.6–1.0 A',
    'SHADOW':        'V: 9.0–11.5 V  ·  A: 0.1–0.3 A  ·  UV ≤ 20 % of ideal',
    'SOILING':       'V: 10.0–12.0 V  ·  A: 0.2–0.4 A  ·  Dust 75–95 %  ·  UV = UV_ideal',
    'SHORT_CIRCUIT': 'V: 0.0–1.0 V  ·  A: 1.2–1.5 A spike',
    'DISCONNECT':    'V: 0.0 V  ·  A: 0.0 A',
}


# ═══════════════════════════════════════════════════════════════════════════════
#  🔥  FIREBASE — one-time init per process
# ═══════════════════════════════════════════════════════════════════════════════
@st.cache_resource
def init_firebase():
    if not _env_bool('FIREBASE_ENABLED', True):
        return False, 'Disabled — local logging remains active'

    credential_path = os.getenv('FIREBASE_CREDENTIALS', 'firebase_key.json')
    database_url = os.getenv(
        'FIREBASE_DATABASE_URL',
        'https://menawar-db-default-rtdb.firebaseio.com/',
    )

    if not os.path.isfile(credential_path):
        return False, 'Credential file missing — local logging remains active'

    try:
        if not firebase_admin._apps:
            cred = credentials.Certificate(credential_path)
            firebase_admin.initialize_app(cred, {'databaseURL': database_url})
        return True, "Connected"
    except Exception as exc:
        return False, str(exc)


# ═══════════════════════════════════════════════════════════════════════════════
#  ☀️  SOLAR PHYSICS
# ═══════════════════════════════════════════════════════════════════════════════
def get_solar_state(hour_float: float):
    if hour_float < SUNRISE_H or hour_float >= SUNSET_H:
        return 0.0, 0.0, 0.0
    day_len         = SUNSET_H - SUNRISE_H
    t_norm          = (hour_float - SUNRISE_H) / day_len
    sine_val        = max(0.0, np.sin(np.pi * t_norm))
    uv_ideal        = round(sine_val * 10.0, 2)
    time_multiplier = round(sine_val, 4)
    pv_power_base   = round(PEAK_PV_POWER * sine_val, 3)
    return uv_ideal, time_multiplier, pv_power_base


def update_battery(v_batt: float, power_w: float, is_day: bool,
                   dt_sec: float = API_DELAY_SEC) -> float:
    """
    dt_sec: actual elapsed seconds since the last call.
    Real-time loop passes nothing (defaults to API_DELAY_SEC = 16 s).
    Historical replay passes interval_min * 60 so the drain/charge accumulates
    correctly across wide time steps instead of rounding away to zero.
    """
    net = power_w - CONSTANT_LOAD_W
    if net > 0:
        headroom = max(0.0, BATT_V_FULL - v_batt)
        taper    = headroom / (BATT_V_FULL - BATT_V_MIN)
        taper    = max(0.12, min(1.0, taper))
        # Scale by actual interval vs the nominal 16-s API tick
        increase = CHARGE_RATE_MAX * (net / IDEAL_POWER) * taper * (dt_sec / API_DELAY_SEC)
        v_batt  += increase
    elif not is_day:
        # Load-proportional drain: I = P/V → equivalent voltage-drop over dt_sec.
        # Floor: BATT_V_NIGHT_FLOOR (30 % SOC) — battery protection cutoff.
        drain   = (CONSTANT_LOAD_W / max(v_batt, BATT_V_MIN)) \
                  * (dt_sec / 3600.0) \
                  / BATT_CAPACITY_AH \
                  * (BATT_V_FULL - BATT_V_MIN)
        v_batt  = max(BATT_V_NIGHT_FLOOR, v_batt - drain)
    return max(BATT_V_MIN, min(BATT_V_FULL, v_batt))


# Piecewise OCV→SOC calibration: Ultracell UL 9-12 (12V/9Ah AGM) datasheet
# + measured anchor: 11.48 V → 9.5 % (user hardware calibration)
_SOC_V_PTS   = np.array([10.50, 11.00, 11.48, 12.00, 12.50, 13.00, 13.50, 14.00])
_SOC_PCT_PTS = np.array([ 0.0,   2.5,   9.5,  26.0,  50.0,  72.0,  90.0, 100.0])


def soc_pct(v: float) -> float:
    return round(float(np.clip(np.interp(v, _SOC_V_PTS, _SOC_PCT_PTS), 0.0, 100.0)), 1)


def calculate_realistic_start_battery(now_hf: float) -> float:
    """
    Simulate battery voltage from SUNRISE_H (06:00) at 30 % SOC (BATT_V_START)
    to now_hf using the AUTO-weighted average scenario power so that:
      · Few faults day  → reaches full ~13:00
      · Fault-heavy day → reaches full ~16:00
      · Night (past SUNSET_H) → discharges down to BATT_V_NIGHT_FLOOR (30 % floor)
    This ensures the displayed SOC always reflects real clock time,
    not the moment the script was launched.
    """
    # Weighted-average peak power per AUTO scenario mix:
    # NORMAL 65%: ~13V×0.80A=10.4W  SHADOW 15%: ~10.3V×0.20A=2.05W
    # SOILING10%: ~11V×0.30A=3.30W  SHORT   5%: ~0.5V×1.35A=0.68W
    # DISCO   5%: 0W
    _W_PEAK = (0.65 * 10.4 + 0.15 * 2.05 + 0.10 * 3.30 +
               0.05 * 0.68 + 0.05 * 0.0)   # ≈ 7.43 W at solar peak

    v_sim      = BATT_V_START                             # 12.08 V = 30 % SOC at 06:00
    cur_hf     = SUNRISE_H
    end_hf     = now_hf if now_hf >= SUNRISE_H else now_hf + 24.0
    n_ticks    = int((end_hf - cur_hf) * 3600 / API_DELAY_SEC)

    for _ in range(n_ticks):
        _, tm, _ = get_solar_state(cur_hf % 24.0)
        is_day   = tm > 0.0
        power_w  = _W_PEAK * tm if is_day else 0.0
        v_sim    = update_battery(v_sim, power_w, is_day)
        cur_hf  += API_DELAY_SEC / 3600.0

    return v_sim


# ═══════════════════════════════════════════════════════════════════════════════
#  💾  LOCAL DATABASE
# ═══════════════════════════════════════════════════════════════════════════════
def init_local_db():
    """Create the local CSV and safely rotate files with an incompatible schema."""
    if os.path.exists(LOCAL_DB_FILE):
        try:
            with open(LOCAL_DB_FILE, 'r', newline='', encoding='utf-8-sig') as f:
                current_header = next(csv.reader(f), [])
        except (OSError, csv.Error):
            current_header = []

        if current_header != HEADERS:
            stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup = f"{LOCAL_DB_FILE}.schema_backup_{stamp}"
            os.replace(LOCAL_DB_FILE, backup)
            with open(LOCAL_DB_FILE, 'w', newline='', encoding='utf-8') as f:
                csv.writer(f).writerow(HEADERS)
            return backup
        return None

    with open(LOCAL_DB_FILE, 'w', newline='', encoding='utf-8') as f:
        csv.writer(f).writerow(HEADERS)
    return None


def log_local(row: list):
    if len(row) != len(HEADERS):
        raise ValueError(
            f'Local CSV schema mismatch: expected {len(HEADERS)} values, got {len(row)}'
        )
    with open(LOCAL_DB_FILE, 'a', newline='', encoding='utf-8') as f:
        csv.writer(f).writerow(row)


# ═══════════════════════════════════════════════════════════════════════════════
#  📡  THINGSPEAK
# ═══════════════════════════════════════════════════════════════════════════════
def push_thingspeak(session, v_pv, v_batt, amp, power_w,
                    uv_ideal, uv_actual, dust):
    if not WRITE_API_KEY:
        return False, None, 'THINGSPEAK_WRITE_API_KEY is not configured'

    try:
        r = session.get(THINGSPEAK_URL, params={
            'api_key': WRITE_API_KEY,
            'field1': v_pv,       'field2': v_batt,
            'field3': amp,        'field4': power_w,
            'field5': IDEAL_POWER,
            'field6': uv_ideal,   'field7': uv_actual,
            'field8': dust,
        }, timeout=10)
        entry_id = r.text.strip()
        ok = r.status_code == 200 and entry_id not in ('0', '')
        if ok:
            return True, entry_id, None
        return False, None, f'HTTP {r.status_code}: {entry_id[:80]}'
    except requests.RequestException as exc:
        return False, None, str(exc)


# ═══════════════════════════════════════════════════════════════════════════════
#  🧵  BACKGROUND SIMULATION THREAD
# ═══════════════════════════════════════════════════════════════════════════════
def _tlog(state: dict, msg: str):
    """Append one line to the shared terminal buffer (thread-safe via GIL)."""
    state['terminal'].append(msg)


# ═══════════════════════════════════════════════════════════════════════════════
#  📅  HISTORICAL REPLAY THREAD
# ═══════════════════════════════════════════════════════════════════════════════
def fetch_cairo_weather(start_dt: datetime, end_dt: datetime) -> dict:
    """
    Fetch hourly historical weather for Cairo from Open-Meteo archive API (free, no key).
    Returns dict keyed by 'YYYY-MM-DD HH:00' → {temperature, cloud_cover, wind_speed}.
    Returns empty dict on any error; callers use hardcoded Cairo June averages as fallback.
    """
    try:
        r = requests.get(
            'https://archive-api.open-meteo.com/v1/archive',
            params={
                'latitude':   CAIRO_LAT,
                'longitude':  CAIRO_LON,
                'start_date': start_dt.strftime('%Y-%m-%d'),
                'end_date':   end_dt.strftime('%Y-%m-%d'),
                'hourly':     'temperature_2m,cloud_cover,wind_speed_10m',
                'timezone':   'Africa/Cairo',
            },
            timeout=20,
        )
        if r.status_code != 200:
            return {}
        hourly = r.json().get('hourly', {})
        times  = hourly.get('time', [])
        temps  = hourly.get('temperature_2m', [])
        clouds = hourly.get('cloud_cover', [])
        winds  = hourly.get('wind_speed_10m', [])
        result = {}
        for i, t in enumerate(times):
            key = t.replace('T', ' ')   # 'YYYY-MM-DDTHH:00' → 'YYYY-MM-DD HH:00'
            result[key] = {
                'temperature': float(temps[i]  if i < len(temps)  else 36.0),
                'cloud_cover': float(clouds[i] if i < len(clouds) else 12.0),
                'wind_speed':  float(winds[i]  if i < len(winds)  else 3.5),
            }
        return result
    except Exception:
        return {}


def _replay_physics(scenario: str, uv_ideal: float, is_day: bool,
                    time_mult: float = 1.0, weather: dict | None = None,
                    persistent_dust: float = 0.0):
    """
    Physics model for the MENAWAR dual-axis solar tracker on a Cairo rooftop.

    Three realism layers:
      1. Tracker advantage  — air-mass model gives a flatter daily curve (more
                              power at dawn/dusk vs a fixed south-facing panel).
      2. Temperature derate — crystalline Si loses ~0.4 %/°C above 25 °C STC;
                              Cairo summer peaks at 38-42 °C → 5-7 % efficiency loss.
      3. CSV calibration    — V_PV / Amp ranges match the real ULTIMATE_CLEAN_TRAINING_DATA
                              readings from the physical hardware (Normal mean V_PV 14.3 V,
                              Amp mean 0.51 A; Soiling dust 38-98 %; etc.).
    """
    if not is_day:
        return round(random.uniform(0.0, 0.3), 2), 0.0, 0.0, round(random.uniform(4.0, 6.0), 2), 0.0

    wx    = weather or {}
    temp  = wx.get('temperature',  36.0)   # °C  — Cairo June default
    cloud = wx.get('cloud_cover',  12.0)   # %
    wind  = wx.get('wind_speed',    3.5)   # m/s

    # ── Dual-axis tracker: air-mass corrected irradiance ──────────────────────
    # Fixed panel: P ∝ sin(elevation) = time_mult  → near-zero at dawn/dusk
    # Tracker:     P ∝ transmittance(AM)           → sustained through the day
    # Simplified Bird-Hulstrom: T = 0.7^(AM^0.678); AM = 1/sin(elevation)
    _tm = max(0.02, time_mult)
    air_mass      = 1.0 / _tm
    transmittance = 0.7 ** (air_mass ** 0.678)
    tracker_mult  = transmittance / 0.7    # normalised: noon (AM≈1) → 1.0

    # ── Temperature derating: -PANEL_TEMP_COEFF per °C above STC ─────────────
    temp_derate = max(0.0, (temp - PANEL_TEMP_STC) * PANEL_TEMP_COEFF)
    # V_oc also drops at high temp (~-0.25 %/°C for crystalline Si)
    v_oc_factor = 1.0 - max(0.0, (temp - PANEL_TEMP_STC) * 0.0025)

    eff = tracker_mult * (1.0 - temp_derate)   # combined efficiency factor

    # ── Dust-related baseline penalty (applies across all daytime scenarios) ──
    # Even during NORMAL operation, accumulated surface dust reduces current.
    # Coefficient 0.30 means 60 % dust → 18 % power loss; capped at 20 %.
    # This makes efficiency slowly decline as dust builds, then snap back after
    # cleaning — matching the real tracker + cleaning system behaviour.
    _base_dust_pen = min(0.20, (persistent_dust / 100.0) * 0.30)

    # ── Scenario physics (ranges calibrated to CSV hardware readings) ─────────
    if scenario == 'NORMAL':
        # CSV Normal: V_PV 10.94–17.04 V (mean 14.30), Amp 0.51 A mean across all scenarios.
        # NORMAL-only amp is higher (~0.65 A mean); raise lower bound to 0.52 so clean-state
        # efficiency reaches 80–85 % and degrades gracefully to ~70 % at 60 % dust.
        v_pv = round(random.uniform(13.0, 16.0) * v_oc_factor, 2)
        amp  = round(random.uniform(0.52, 0.78) * eff * (1.0 - _base_dust_pen), 3)
        dust = persistent_dust
        uv_a = max(0.0, round(uv_ideal - random.uniform(0.0, 0.3), 2)) if uv_ideal > 0.5 else 0.0

    elif scenario == 'SHADOW':
        # CSV Shading: V_PV 12.17–15.19 V (mean 12.54), Amp 0–0.73 A (mean 0.19)
        # Shadow reduces both V (partial shading breaks bypass diodes) and I
        v_pv = round(random.uniform(10.5, 14.0), 2)
        amp  = round(random.uniform(0.05, 0.22) * eff * (1.0 - _base_dust_pen), 3)
        dust = persistent_dust
        uv_a = round(random.uniform(0.0, max(0.10, uv_ideal * 0.20)), 2)

    elif scenario == 'SOILING':
        # CSV Soiling: V_PV 13.22–16.08 V (mean 14.41), Amp 0.19–0.65 A (mean 0.40)
        # Dust mainly reduces current; voltage stays relatively high.
        # Use the PERSISTENT accumulated dust level for the penalty — this keeps
        # the power loss consistent with the actual dust build-up history.
        dust         = persistent_dust                 # caller tracks accumulation
        dust_penalty = min(0.40, (dust / 100.0) * 0.50)  # up to 40 % loss at full soiling
        v_pv = round(random.uniform(13.0, 15.5) * v_oc_factor, 2)
        amp  = round(random.uniform(0.42, 0.75) * eff * (1.0 - dust_penalty), 3)
        uv_a = uv_ideal                                # UV sensor unaffected by panel dust

    elif scenario == 'SHORT_CIRCUIT':
        # Hardware fault: near-zero voltage, elevated current spike
        v_pv = round(random.uniform(0.0,  1.5), 2)
        amp  = round(random.uniform(1.2,  1.5), 3)    # fault current, weather-independent
        dust = round(random.uniform(1.0,  5.0), 2)
        uv_a = uv_ideal

    elif scenario == 'CLEANING':
        # Panel taken offline while water sprayer runs over the surface.
        v_pv = round(random.uniform(0.0, 0.3), 2)  # residual leakage only
        amp  = 0.0
        dust = persistent_dust                       # caller supplies actual level
        uv_a = uv_ideal                              # UV sensor unaffected

    else:  # DISCONNECT
        v_pv = 0.0; amp = 0.0
        dust = persistent_dust
        uv_a = uv_ideal

    power_w = round(min(v_pv * amp, IDEAL_POWER), 2)
    return v_pv, amp, power_w, dust, uv_a


def historical_replay_loop(state: dict, start_dt: datetime, end_dt: datetime, interval_min: int):
    """
    Replays historical readings from start_dt → end_dt.

    Rules:
      · CLEARS HISTORICAL_REPLAY_LOG.csv at the start of every run (fresh, no mixing)
      · Timestamps are strictly monotonic (start_dt + n*interval, never backward)
      · Battery tracks progressively using update_battery() — NOT random
      · Firebase pushed with historical unix timestamp
      · ThingSpeak sent via BULK API (created_at backdated) — no rate limit issue
    """
    http_session = requests.Session()
    total        = max(1, int((end_dt - start_dt).total_seconds() / 60 / interval_min) + 1)
    sent         = 0
    ts_bulk      = []

    # ETA estimate: ~0.15 s per Firebase push + ~10 s for TS bulk at end
    _eta_fb  = round(total * 0.15)
    _eta_sec = _eta_fb + 12
    _eta_str = (f"{_eta_sec // 60} min {_eta_sec % 60} s"
                if _eta_sec >= 60 else f"{_eta_sec} s")

    _tlog(state, f"╔══ 📅 HISTORICAL REPLAY ══════════════════════════════════════╗")
    _tlog(state, f"║  {start_dt.strftime('%Y-%m-%d %H:%M')} → {end_dt.strftime('%Y-%m-%d %H:%M')} "
                 f"| Δ{interval_min} min | {total} packets")
    _tlog(state, f"║  ⏱  Estimated time: {_eta_str}")
    _tlog(state, f"║  📂  DB: {HISTORICAL_DB_FILE}  (overwriting — fresh run)")
    _tlog(state, f"╚══════════════════════════════════════════════════════════════╝")

    # ── Clear historical DB before every run (no mixed timestamps) ────────────
    with open(HISTORICAL_DB_FILE, 'w', newline='', encoding='utf-8') as _f:
        csv.writer(_f).writerow(HEADERS)

    # ── Fetch Cairo historical weather for the replay date range ──────────────
    _WX_FALLBACK = {'temperature': 36.0, 'cloud_cover': 12.0, 'wind_speed': 3.5}
    _tlog(state, "  🌡  Fetching Cairo historical weather (Open-Meteo) …")
    _cairo_wx = fetch_cairo_weather(start_dt, end_dt)
    if _cairo_wx:
        _n_wx = len(_cairo_wx)
        # sample one record to show in terminal
        _sample = next(iter(_cairo_wx.values()))
        _tlog(state,
              f"  ✅ Weather: {_n_wx} hourly records — "
              f"sample: {_sample['temperature']:.0f}°C  "
              f"☁{_sample['cloud_cover']:.0f}%  💨{_sample['wind_speed']:.1f} m/s")
    else:
        _tlog(state,
              "  ⚠️  Weather API unavailable — "
              "using Cairo June averages: 36°C · 12% cloud · 3.5 m/s wind")

    # ── Initial battery state: simulate from midnight or production start ──────
    hf_start = start_dt.hour + start_dt.minute / 60.0
    v_batt_h = calculate_realistic_start_battery(hf_start)
    _tlog(state, f"  🔋 Battery at {start_dt.strftime('%H:%M')}: "
                 f"{v_batt_h:.3f}V ({soc_pct(v_batt_h):.1f}% SOC) — computed from 06:00 base")

    # ── Scenario persistence state ─────────────────────────────────────────────
    # Scenarios persist for a realistic duration (matching how real faults last)
    # instead of being re-drawn on every reading.  Duration targets (minutes):
    #   NORMAL 30–90  ·  SHADOW 10–30  ·  SOILING 40–120
    #   SHORT_CIRCUIT 5–15  ·  DISCONNECT 5–10
    _SCENARIO_DUR_MINS = {
        'NORMAL':        (30, 90),
        'SHADOW':        (10, 30),
        'SOILING':       (40, 120),
        'SHORT_CIRCUIT': (5,  15),
        'DISCONNECT':    (5,  10),
    }
    _rpl_scenario   = 'NORMAL'
    _rpl_ticks_left = 0   # readings remaining in the current scenario block

    # ── Daily cycle tracking ───────────────────────────────────────────────────
    # _prev_is_day: detect night→day (dawn) and day→night (sunset) crossings.
    # _dawn_reset_date: ensures the dawn-reset fires exactly once per calendar day.
    _prev_is_day     = None
    _dawn_reset_date = None

    # ── Cleaning system state ──────────────────────────────────────────────────
    # Dust accumulates per reading (NORMAL slow, SOILING fast, wind adds extra).
    # When it crosses CLEANING_DUST_THRESHOLD the sprayer fires; dust drops to
    # CLEANING_DUST_POST over CLEANING_DUR_MIN–MAX readings.
    _dust_level      = 10.0   # % — Cairo baseline at replay start
    _cleaning_ticks  = 0      # >0 means cleaning cycle is in progress
    _cleaning_total  = 0      # total readings for this cleaning cycle
    _dust_at_trigger = 0.0    # dust % when sprayer was activated (for terminal log)

    current_dt = start_dt   # strictly forward only

    while current_dt <= end_dt and state.get('replay_running', False):
        hf              = current_dt.hour + current_dt.minute / 60.0
        uv_ideal, tm, _ = get_solar_state(hf)
        is_day          = tm > 0.0

        # ── Detect day↔night transitions ──────────────────────────────────────
        if _prev_is_day is None:
            _prev_is_day  = is_day      # first reading: no transition
            _night_to_day = False
            _day_to_night = False
        else:
            _night_to_day = is_day     and not _prev_is_day
            _day_to_night = not is_day and     _prev_is_day

        # ── Dawn reset: each production day starts at 30% SOC ─────────────────
        # Simulates: the load drains the battery overnight from 100% toward
        # the 30% floor; at first light the production day begins from there.
        # Physics charges 30% → 100% during the day (typically by ~noon).
        if _night_to_day and _dawn_reset_date != current_dt.date():
            _dawn_reset_date = current_dt.date()
            v_batt_h = BATT_V_START         # 12.08 V = 30% SOC
            _tlog(state,
                  f"  🌅 {current_dt.strftime('%Y-%m-%d %H:%M')} | "
                  f"Dawn — battery → 30% SOC ({BATT_V_START} V) | production starts")

        # ── Per-reading weather lookup (nearest-hour bucket) ─────────────────
        _wx_key = current_dt.strftime('%Y-%m-%d %H:00')
        _wx     = _cairo_wx.get(_wx_key, _WX_FALLBACK)
        _cloud  = _wx.get('cloud_cover', 12.0)
        _wind   = _wx.get('wind_speed',   3.5)

        # ── Weather-adjusted scenario weights ─────────────────────────────────
        # Clouds → more shadow;  high wind → more soiling;  hardware faults steady
        _shad_bump  = (_cloud / 100.0) * 0.25           # up to +25% shadow at 100% overcast
        _soil_bump  = min(0.06, (_wind / 15.0) * 0.10)  # up to +6% soiling in strong wind
        _extra      = _shad_bump + _soil_bump
        _wx_weights = [
            max(0.50, SCENARIO_WEIGHTS[0] - _extra),    # NORMAL  (floor 50%)
            SCENARIO_WEIGHTS[1] + _shad_bump,           # SHADOW
            SCENARIO_WEIGHTS[2] + _soil_bump,           # SOILING
            SCENARIO_WEIGHTS[3],                        # SHORT_CIRCUIT
            SCENARIO_WEIGHTS[4],                        # DISCONNECT
        ]

        if not is_day:
            scenario        = 'NIGHT_MODE'
            _rpl_ticks_left = 0   # reset so next dawn draws a fresh scenario block
        else:
            if _rpl_ticks_left <= 0:
                _rpl_scenario = random.choices(SCENARIO_NAMES, weights=_wx_weights)[0]
                lo, hi = _SCENARIO_DUR_MINS[_rpl_scenario]
                _rpl_ticks_left = max(1, round(random.randint(lo, hi) / interval_min))
            scenario         = _rpl_scenario
            _rpl_ticks_left -= 1

        # ── Persistent dust accumulation ───────────────────────────────────────
        # Dust builds on the panel surface each daytime reading.
        # SOILING (Khamsin event) is 10× faster than the baseline NORMAL rate.
        # Wind above 3 m/s adds additional deposition.
        if is_day and _cleaning_ticks <= 0:
            _wind_now   = _wx.get('wind_speed', 3.5)
            _wind_extra = max(0.0, _wind_now - 3.0) * DUST_ACCUM_WIND_COEFF
            if scenario == 'SOILING':
                _dust_level = min(99.0, _dust_level + DUST_ACCUM_SOILING + _wind_extra)
            elif scenario in ('NORMAL', 'SHADOW'):
                _dust_level = min(99.0, _dust_level + DUST_ACCUM_NORMAL  + _wind_extra)
            # SHORT_CIRCUIT / DISCONNECT: no dust change (panel detached or shorted)

        # ── Cleaning trigger ───────────────────────────────────────────────────
        # When accumulated dust crosses CLEANING_DUST_THRESHOLD, the water-sprayer
        # cleaning system activates automatically.
        if is_day and _cleaning_ticks <= 0 and _dust_level >= CLEANING_DUST_THRESHOLD:
            _cleaning_total  = random.randint(CLEANING_DUR_MIN, CLEANING_DUR_MAX)
            _cleaning_ticks  = _cleaning_total
            _dust_at_trigger = _dust_level
            _tlog(state,
                  f"  🧹 {current_dt.strftime('%Y-%m-%d %H:%M')} | "
                  f"CLEANING ACTIVATED — dust {_dust_level:.1f}% ≥ {CLEANING_DUST_THRESHOLD:.0f}% "
                  f"| sprayer cycle: {_cleaning_total} readings "
                  f"({_cleaning_total * interval_min} min)")

        # ── Cleaning override: panel offline during active cleaning cycle ──────
        if _cleaning_ticks > 0:
            scenario = 'CLEANING'
            # Dust drops linearly from trigger level to post-clean residual
            _dust_drop  = (_dust_at_trigger - CLEANING_DUST_POST) / _cleaning_total
            _dust_level = max(CLEANING_DUST_POST, _dust_level - _dust_drop)
            _cleaning_ticks -= 1
            if _cleaning_ticks == 0:
                _dust_level = CLEANING_DUST_POST
                _tlog(state,
                      f"  ✅ {current_dt.strftime('%Y-%m-%d %H:%M')} | "
                      f"CLEANING COMPLETE — panel back online "
                      f"| dust {_dust_at_trigger:.1f}% → {CLEANING_DUST_POST:.0f}%")

        v_pv, amp, power_w, dust, uv_actual = _replay_physics(
            scenario, uv_ideal, is_day, tm, _wx, persistent_dust=_dust_level
        )

        # ── Dust override: sensor always reads the real accumulated level ──────
        dust = round(_dust_level, 2)

        # ── Battery tracks progressively ───────────────────────────────────────
        # Pass the actual reading interval (not the 16-s real-time tick) so that
        # drain/charge accumulate correctly over wide historical time steps.
        _dt_sec  = interval_min * 60.0
        v_batt_h = round(update_battery(v_batt_h, power_w, is_day, dt_sec=_dt_sec), 3)

        # ── Sunset clamp: guarantee 100% SOC when night mode begins ───────────
        # The panel + dual-axis tracker is sized to fully charge the 9 Ah battery
        # every production day. Force this invariant at the day→night crossing so
        # every night starts discharging from 14.00 V (100% SOC).
        if _day_to_night:
            v_batt_h = BATT_V_FULL          # 14.00 V = 100% SOC
            _tlog(state,
                  f"  🌇 {current_dt.strftime('%Y-%m-%d %H:%M')} | "
                  f"Sunset — battery → 100% SOC ({BATT_V_FULL} V) | night discharge starts")

        soc      = soc_pct(v_batt_h)
        ts       = current_dt.strftime('%Y-%m-%d %H:%M:%S')

        # Ideal power = what the tracker produces under PERFECT conditions at this
        # solar angle (clean panel, nominal temp).  Using the same air-mass model as
        # _replay_physics so tracker_mult cancels in the ratio → efficiency measures
        # ONLY losses from dust, shadow, and faults (not unavoidable atmospheric losses).
        # Target: NORMAL ≈ 75-80 %, heavy soiling ≈ 55-65 %, post-cleaning ≈ 80 %.
        if is_day and tm > 0.01:
            _tm_s     = max(0.02, tm)
            _am_i     = 1.0 / _tm_s
            _tx_i     = 0.7 ** (_am_i ** 0.678)
            _trkr_i   = _tx_i / 0.7                                      # same normalisation as _replay_physics
            _temp_i   = _wx.get('temperature', 36.0)
            _tdrt_i   = max(0.0, (_temp_i - PANEL_TEMP_STC) * PANEL_TEMP_COEFF)
            _ideal_pw = round(PANEL_PEAK_POWER * _trkr_i * (1.0 - _tdrt_i), 2)
        else:
            _ideal_pw = 0.0

        # ── Write to HISTORICAL DB ─────────────────────────────────────────────
        with open(HISTORICAL_DB_FILE, 'a', newline='', encoding='utf-8') as _f:
            csv.writer(_f).writerow([
                ts, v_pv, v_batt_h, soc, amp, power_w,
                _ideal_pw, uv_ideal, uv_actual, dust, scenario,
            ])

        # ── Firebase with historical timestamp ─────────────────────────────────
        fb_ok = False
        if state.get('firebase_available', False):
            try:
                db.reference('sensor_readings').push({
                    'timestamp':   int(current_dt.timestamp()),
                    'datetime':    ts,
                    'v_pv':        v_pv,    'v_batt':      v_batt_h,
                    'soc_percent': soc,     'amp':          amp,
                    'power_w':     power_w, 'uv_actual':    uv_actual,
                    'dust_ratio':  dust,    'scenario':     scenario,
                })
                fb_ok = True
            except Exception as exc:
                _tlog(state, f"  ❌ Firebase: {exc}")

        # ── Collect for ThingSpeak bulk ────────────────────────────────────────
        # Convert local datetime → real UTC so ThingSpeak stores at the
        # correct historical time (Egypt = UTC+2/+3; without this midnight
        # local appears as 9-10pm UTC on the PREVIOUS day in ThingSpeak).
        _utc_dt = datetime.fromtimestamp(current_dt.timestamp(), tz=timezone.utc)
        ts_bulk.append({
            'created_at': _utc_dt.strftime('%Y-%m-%dT%H:%M:%SZ'),
            'field1': str(v_pv),       'field2': str(v_batt_h),
            'field3': str(amp),        'field4': str(power_w),
            'field5': str(_ideal_pw),  # time-varying: 0 at night, 20 W at noon
            'field6': str(uv_ideal),   'field7': str(uv_actual),
            'field8': str(dust),
        })

        sent += 1
        icon    = SCENARIO_ICONS.get(scenario, '❓')
        fb_icon = '✅' if fb_ok else '❌'
        _wx_str = (f"🌡{_wx.get('temperature',36):.0f}°C "
                   f"☁{_wx.get('cloud_cover',12):.0f}% "
                   f"💨{_wx.get('wind_speed',3.5):.1f}m/s")
        _tlog(state,
              f"  [{sent:>4}/{total}] {ts} | {icon} {scenario:<13} | "
              f"PV:{v_pv:5.2f}V {amp:.3f}A {power_w:5.2f}W | "
              f"🔋{v_batt_h:.3f}V {soc:.1f}% | {_wx_str} | FB:{fb_icon}")

        _prev_is_day = is_day                            # track for next iteration
        current_dt  += timedelta(minutes=interval_min)  # strictly forward
        time.sleep(0.08)

    # ── ThingSpeak BULK UPDATE with backdated UTC created_at ──────────────────
    # Chunk size 900 (safe margin under the 960-entry hard limit).
    # Free-tier rate limit: wait 15 s between bulk requests.
    # Each failed chunk gets one automatic retry after an extra 20 s pause.
    ts_ok = 0; ts_fail = 0
    CHUNK   = 900
    TS_WAIT = 15   # seconds between consecutive bulk requests (free tier)
    if ts_bulk and state.get('replay_running', False) and WRITE_API_KEY:
        n_chunks = (len(ts_bulk) + CHUNK - 1) // CHUNK
        _tlog(state,
              f"  📡 ThingSpeak bulk: {len(ts_bulk)} entries → "
              f"{n_chunks} chunk(s) of ≤{CHUNK}  (timestamps in UTC)")
        for chunk_idx, i in enumerate(range(0, len(ts_bulk), CHUNK)):
            chunk = ts_bulk[i : i + CHUNK]
            chunk_label = f"chunk {chunk_idx+1}/{n_chunks} ({len(chunk)} entries)"
            accepted = False
            for attempt in range(2):          # try → fail → wait → retry once
                try:
                    r = http_session.post(
                        THINGSPEAK_BULK_URL,
                        json={'write_api_key': WRITE_API_KEY, 'updates': chunk},
                        timeout=90,
                    )
                    if r.status_code == 202:
                        ts_ok += len(chunk)
                        _tlog(state, f"  ✅ TS {chunk_label} accepted")
                        accepted = True
                        break
                    else:
                        _tlog(state,
                              f"  {'⚠️ retry' if attempt==0 else '❌'} TS {chunk_label}: "
                              f"HTTP {r.status_code} → {r.text[:100]}")
                except Exception as exc:
                    _tlog(state,
                          f"  {'⚠️ retry' if attempt==0 else '❌'} TS {chunk_label}: {exc}")
                if attempt == 0:
                    _tlog(state, f"  ⏳ Waiting 20 s before retry …")
                    time.sleep(20)
            if not accepted:
                ts_fail += len(chunk)
            # Rate-limit gap between consecutive chunks (skip after last)
            if i + CHUNK < len(ts_bulk):
                _tlog(state, f"  ⏳ Rate-limit pause {TS_WAIT} s before next chunk …")
                time.sleep(TS_WAIT)

    if state.get('replay_running', False) and not WRITE_API_KEY:
        _tlog(
            state,
            "  ⚠️ ThingSpeak replay skipped: THINGSPEAK_WRITE_API_KEY is not configured.",
        )

    if state.get('replay_running', False):
        _tlog(state,
              f"  ✅ REPLAY COMPLETE — {sent}/{total} rows saved | "
              f"TS: {ts_ok} ok / {ts_fail} fail")
    else:
        _tlog(state, f"  🛑 REPLAY STOPPED at {sent}/{total}. Partial data saved.")
    state['replay_running'] = False


def simulation_loop(state: dict):
    """
    Runs entirely in a daemon thread.
    `state` is the plain dict stored in st.session_state['shared'].
    The UI reads it on every 1-second auto-rerun.
    """
    now      = datetime.now()
    hf_boot  = now.hour + now.minute / 60.0 + now.second / 3600.0

    _tlog(state, "⏳ Estimating battery state from production start (06:00) ...")
    v_batt   = calculate_realistic_start_battery(hf_boot)
    soc_init = soc_pct(v_batt)

    _tlog(state, "╔═══════════════════════════════════════════════════════════╗")
    _tlog(state, "║  🌍 MENAWAR SCADA v5.0 — Data Collection Terminal         ║")
    _tlog(state, f"║  Boot: {now.strftime('%H:%M')} │ SOC: {soc_init:.1f}% ({round(v_batt,3)}V)  ║")
    _tlog(state, "╚═══════════════════════════════════════════════════════════╝")

    _schema_backup = init_local_db()
    if _schema_backup:
        _tlog(
            state,
            f"⚠️ Old local CSV schema archived as {_schema_backup}; "
            "a clean 11-column log was started.",
        )

    try:
        csv_data = pd.read_csv(CSV_FILE).to_dict('records')
        _tlog(state, f"✅ Loaded {len(csv_data)} records from training CSV.")
    except Exception as exc:
        _tlog(state, f"⚠️  CSV not found ({exc}) — running with synthetic rows.")
        csv_data = [{}] * 500   # physics don't use CSV values; this just drives the loop

    http_session     = requests.Session()
    tick_counter     = 0
    current_scenario = 'NORMAL'

    while state.get('running', False):
        try:
            for _row in csv_data:
                if not state.get('running', False):
                    break

                now     = datetime.now()
                hf      = now.hour + now.minute / 60.0 + now.second / 3600.0
                uv_ideal, tm, _ = get_solar_state(hf)
                is_day   = tm > 0.0
                offline  = state.get('network_offline', False)
                override = state.get('override_scenario')

                # ── Night mode ─────────────────────────────────────────────
                if not is_day:
                    scenario  = 'NIGHT_MODE'
                    v_pv      = round(random.uniform(0.0, 0.3), 2)
                    amp       = 0.0
                    power_w   = 0.0
                    uv_actual = 0.0
                    dust      = round(random.uniform(4.0, 6.0), 2)
                    v_batt    = update_battery(v_batt, 0.0, False)

                else:
                    # ── Scenario selection ─────────────────────────────────
                    if override:
                        scenario         = override
                        tick_counter     = 0
                        current_scenario = override
                    else:
                        tick_counter += 1
                        if tick_counter >= SCENARIO_CADENCE:
                            current_scenario = random.choices(
                                SCENARIO_NAMES,
                                weights=SCENARIO_WEIGHTS,
                            )[0]
                            tick_counter = 0
                        scenario = current_scenario

                    # ══════════════════════════════════════════════════════
                    #  FAULT PHYSICS — strictly non-overlapping ML ranges
                    #  Each class occupies a unique region in feature space
                    #  so the Random Forest classifier can distinguish them.
                    # ══════════════════════════════════════════════════════

                    if scenario == 'NORMAL':
                        # V: 12.0–14.0 V  |  A: 0.6–1.0 A
                        v_pv      = round(random.uniform(12.0, 14.0), 2)
                        amp       = round(random.uniform(0.6, 1.0), 3)
                        power_w   = round(min(v_pv * amp, IDEAL_POWER), 2)
                        dust      = round(random.uniform(2.0, 4.5), 2)
                        # UV_actual ≈ UV_ideal with slight natural variation
                        uv_actual = round(
                            uv_ideal - random.uniform(0.0, 0.5), 2
                        ) if uv_ideal > 0.5 else 0.0
                        uv_actual = max(0.0, uv_actual)

                    elif scenario == 'SHADOW':
                        # V: 9.0–11.5 V  |  A: 0.1–0.3 A
                        # UV_actual collapses to ≤ 20 % of UV_ideal
                        v_pv      = round(random.uniform(9.0, 11.5), 2)
                        amp       = round(random.uniform(0.1, 0.3), 3)
                        power_w   = round(min(v_pv * amp, IDEAL_POWER), 2)
                        uv_actual = round(
                            random.uniform(0.05, max(0.10, uv_ideal * 0.20)), 2
                        )
                        dust      = round(random.uniform(2.0, 4.5), 2)

                    elif scenario == 'SOILING':
                        # V: 10.0–12.0 V  |  A: 0.2–0.4 A  |  Dust: 75–95 %
                        # UV_actual == UV_ideal exactly
                        # (dust covers panel surface, not the external UV sensor)
                        v_pv      = round(random.uniform(10.0, 12.0), 2)
                        amp       = round(random.uniform(0.2, 0.4), 3)
                        power_w   = round(min(v_pv * amp, IDEAL_POWER), 2)
                        dust      = round(random.uniform(75.0, 95.0), 2)
                        uv_actual = uv_ideal          # ← zero UV deviation

                    elif scenario == 'SHORT_CIRCUIT':
                        # V: 0.0–1.0 V (strict collapse)  |  A: 1.2–1.5 A spike
                        v_pv      = round(random.uniform(0.0, 1.0), 2)
                        amp       = round(random.uniform(1.2, 1.5), 3)
                        power_w   = round(v_pv * amp, 2)
                        dust      = round(random.uniform(2.0, 5.0), 2)
                        uv_actual = uv_ideal

                    else:  # DISCONNECT
                        # V: 0.0 V  |  A: 0.0 A
                        v_pv      = 0.0
                        amp       = 0.0
                        power_w   = 0.0
                        dust      = round(random.uniform(2.0, 5.0), 2)
                        uv_actual = uv_ideal

                    v_batt = update_battery(v_batt, power_w, is_day)

                soc = soc_pct(v_batt)
                ts  = now.strftime('%Y-%m-%d %H:%M:%S')

                log_local([ts, v_pv, round(v_batt, 3), soc, amp, power_w,
                           IDEAL_POWER, uv_ideal, uv_actual, dust, scenario])

                # ── Network push (skipped when offline) ───────────────────
                ts_ok = fb_ok = False
                ts_entry_id = None
                ts_error = fb_error = None
                if not offline:
                    ts_ok, ts_entry_id, ts_error = push_thingspeak(
                        http_session, v_pv, v_batt, amp,
                        power_w, uv_ideal, uv_actual, dust,
                    )
                    if state.get('firebase_available', False):
                        try:
                            db.reference('sensor_readings').push({
                                'timestamp':   int(time.time()),
                                'datetime':    ts,
                                'v_pv':        v_pv,
                                'v_batt':      round(v_batt, 3),
                                'soc_percent': soc,
                                'amp':         amp,
                                'power_w':     power_w,
                                'uv_actual':   uv_actual,
                                'dust_ratio':  dust,
                                'scenario':    scenario,
                            })
                            fb_ok = True
                        except Exception as exc:
                            fb_error = str(exc)
                            _tlog(state, f"❌ Firebase error: {exc}")
                    else:
                        fb_error = 'Firebase unavailable; local CSV remains active'

                # ── Build terminal line ────────────────────────────────────
                net      = round(power_w - CONSTANT_LOAD_W, 2)
                arrow    = '↑' if net > 0 else '↓'
                filled   = int(soc / 5)
                batt_bar = '▓' * filled + '░' * (20 - filled)
                ts_icon  = '✅' if ts_ok else ('🚫' if offline else '❌')
                fb_icon  = '✅' if fb_ok else ('🚫' if offline else '❌')
                icon     = SCENARIO_ICONS.get(scenario, '❓')

                line = (
                    f"{icon} [{scenario:<13}] {ts} | "
                    f"PV:{v_pv:5.2f}V {amp:.3f}A {power_w:5.2f}W net:{net:+.2f}W{arrow} | "
                    f"🔋{v_batt:.3f}V {soc:5.1f}%[{batt_bar}] | "
                    f"UV:{uv_ideal:.2f}→{uv_actual:.2f} Dust:{dust:.1f}% "
                    f"TS:{ts_icon} FB:{fb_icon}"
                )
                _tlog(state, line)

                # ── Shared metrics for the UI ──────────────────────────────
                previous_metrics = state.get('metrics', {})
                state['metrics'] = {
                    'scenario':  scenario,
                    'power_w':   power_w,
                    'soc':       soc,
                    'v_batt':    round(v_batt, 3),
                    'v_pv':      v_pv,
                    'amp':       amp,
                    'uv_ideal':  uv_ideal,
                    'uv_actual': uv_actual,
                    'dust':      dust,
                    'ts':        ts,
                    'network':   'OFFLINE 🚫' if offline else 'ONLINE 📶',
                    'thingspeak_ok': None if offline else ts_ok,
                    'firebase_ok':  None if offline else fb_ok,
                    'ts_entry_id':  ts_entry_id,
                    'ts_error':     ts_error,
                    'fb_error':     fb_error,
                    'last_ts_success': (
                        ts if ts_ok else previous_metrics.get('last_ts_success', '—')
                    ),
                    'last_fb_success': (
                        ts if fb_ok else previous_metrics.get('last_fb_success', '—')
                    ),
                }
                state['chart_data'].append({
                    'Power_W': power_w,
                    'V_Batt':  round(v_batt, 3),
                })

                # ── Interruptible sleep (responds to STOP within 0.25 s) ──
                elapsed = 0.0
                while elapsed < API_DELAY_SEC and state.get('running', False):
                    time.sleep(0.25)
                    elapsed += 0.25

            if state.get('running', False):
                _tlog(state, "\n🔄 End of records — looping back to start ...\n")

        except Exception as exc:
            _tlog(state, f"❌ Loop Error: {exc} — recovering ...")
            time.sleep(2)

    _tlog(state, "🛑 [SHUTDOWN] Simulation stopped. All data saved to CSV.")


# ═══════════════════════════════════════════════════════════════════════════════
#  🎨  STREAMLIT UI
# ═══════════════════════════════════════════════════════════════════════════════

inject_css()

# ── Session-state bootstrap ───────────────────────────────────────────────────
if 'fb_dl_csv'        not in st.session_state: st.session_state['fb_dl_csv']        = None
if 'fb_dl_count'      not in st.session_state: st.session_state['fb_dl_count']      = None
if 'fb_dl_name'       not in st.session_state: st.session_state['fb_dl_name']       = None
if '_dl_last_source'  not in st.session_state: st.session_state['_dl_last_source']  = None

if 'shared' not in st.session_state:
    st.session_state.shared = {
        'running':           False,
        'override_scenario': None,
        'network_offline':   False,
        'firebase_available': False,
        'replay_running':    False,
        'terminal':          deque(maxlen=200),
        'chart_data':        deque(maxlen=50),
        'metrics': {
            'scenario':  '—',  'power_w':   0.0,  'soc':      0.0,
            'v_batt':    0.0,  'v_pv':      0.0,  'amp':      0.0,
            'uv_ideal':  0.0,  'uv_actual': 0.0,  'dust':     0.0,
            'ts':        '—',  'network':   'OFFLINE 🚫',
            'thingspeak_ok': None, 'firebase_ok': None,
            'ts_entry_id': None, 'ts_error': None, 'fb_error': None,
            'last_ts_success': '—', 'last_fb_success': '—',
        },
    }

if 'sim_thread' not in st.session_state:
    st.session_state.sim_thread = None

shared     = st.session_state.shared
firebase_ok, firebase_msg = init_firebase()
shared['firebase_available'] = firebase_ok

# ═══════════════════════════════════════════════════════════════════════════════
#  SIDEBAR
# ═══════════════════════════════════════════════════════════════════════════════
with st.sidebar:

    # ── Logo ──────────────────────────────────────────────────────────────────
    _logo_found = False
    for _lp in ("logo.jpeg", "logo.jpg", "logo.png", "logo.PNG", "logo.JPG"):
        if os.path.exists(_lp):
            st.image(_lp, width='stretch')
            _logo_found = True
            break

    if not _logo_found:
        st.markdown("""
<div style='text-align:center;padding:16px 12px;
            background:linear-gradient(135deg,rgba(58,125,30,.08),rgba(212,160,48,.05));
            border:2px solid rgba(58,125,30,.28);border-radius:16px;margin-bottom:4px;'>
  <div style='font-size:2rem;margin-bottom:4px;'>☀️</div>
  <div style='font-family:"Space Grotesk",sans-serif;font-weight:800;font-size:1.1rem;
              color:#2d6a2d;letter-spacing:3px;'>MENAWAR</div>
  <div style='font-size:.56rem;color:#8aaa7a;letter-spacing:2px;text-transform:uppercase;
              margin-top:3px;'>Data Collection &amp; SCADA</div>
</div>""", unsafe_allow_html=True)

    st.markdown("""
<div style='text-align:center;padding:6px 0 14px 0;
            border-bottom:1.5px solid rgba(58,125,30,.14);margin-bottom:16px;'>
  <div style='font-family:"Space Grotesk",sans-serif;font-weight:800;font-size:1.15rem;
              color:#2d6a2d;letter-spacing:4px;'>MENAWAR</div>
  <div style='font-size:.56rem;color:#8aaa7a;letter-spacing:2px;text-transform:uppercase;
              margin-top:3px;'>Data Collection &amp; SCADA</div>
</div>""", unsafe_allow_html=True)

    # ── Simulation power ──────────────────────────────────────────────────────
    st.markdown("## ⚡ SIMULATION POWER")
    _c1, _c2 = st.columns(2)
    with _c1:
        _start = st.button(
            "▶ START", width='stretch',
            disabled=shared['running'], type='primary',
            help="Start the SCADA simulation. Battery SOC is estimated from 06:00 based on current clock time.",
        )
    with _c2:
        _stop = st.button(
            "⏹ STOP", width='stretch',
            disabled=not shared['running'],
            help="Stop the simulation loop. All readings already saved to the local CSV.",
        )

    if _start and not shared['running']:
        shared['running'] = True
        _t = threading.Thread(target=simulation_loop, args=(shared,), daemon=True)
        st.session_state.sim_thread = _t
        _t.start()
        st.rerun()

    if _stop:
        shared['running'] = False
        st.toast("🛑 Simulation stopped — data saved to CSV")
        st.rerun()

    if shared['running']:
        st.markdown("""
<div class='conn-success-card'>
  <span class='online-dot'></span>
  <span style='font-size:.78rem;color:#2d8a3e;font-weight:600;'>Simulation Active</span>
</div>""", unsafe_allow_html=True)
    else:
        st.markdown("""
<div class='conn-error-card'>
  <span style='font-size:.78rem;color:#dc2626;font-weight:600;'>● Simulation Stopped</span>
</div>""", unsafe_allow_html=True)

    st.markdown("---")

    # ── Historical Replay ─────────────────────────────────────────────────────
    st.markdown("## 📅 HISTORICAL REPLAY")

    _rep_date_from = st.date_input(
        "From date", value=datetime(2026, 6, 10).date(), key="rep_date_from",
    )
    _rep_time_from = st.time_input(
        "From time", value=datetime(2026, 6, 10, 0, 0).time(),
        step=60, key="rep_time_from",
    )
    _rep_date_to = st.date_input(
        "To date", value=datetime(2026, 6, 10).date(), key="rep_date_to",
    )
    _rep_time_to = st.time_input(
        "To time", value=datetime(2026, 6, 10, 3, 0).time(),
        step=60, key="rep_time_to",
    )
    _rep_interval = st.slider(
        "Interval between readings (min)", 1, 60, 5, key="rep_interval",
    )

    _rep_start = datetime.combine(_rep_date_from, _rep_time_from)
    _rep_end   = datetime.combine(_rep_date_to,   _rep_time_to)
    _rep_valid = _rep_end > _rep_start
    _rep_n     = (
        max(0, int((_rep_end - _rep_start).total_seconds() / 60 / _rep_interval) + 1)
        if _rep_valid else 0
    )

    st.markdown(
        f"<div style='font-size:.72rem;color:#4a6741;margin:4px 0 8px 0;'>"
        f"{'📦 ' + str(_rep_n) + ' packets to send' if _rep_valid else '⚠️ End must be after start'}"
        f"</div>",
        unsafe_allow_html=True,
    )

    if not shared.get('replay_running', False):
        if st.button(
            "📤 SEND HISTORICAL PACKETS",
            width='stretch',
            disabled=(not _rep_valid or _rep_n == 0),
            help="Simulate and upload readings to Firebase & ThingSpeak with backdated UTC timestamps. Large datasets are sent in 900-entry chunks with 15 s pauses.",
        ):
            shared['replay_running'] = True
            _rt = threading.Thread(
                target=historical_replay_loop,
                args=(shared, _rep_start, _rep_end, _rep_interval),
                daemon=True,
            )
            _rt.start()
            st.rerun()
    else:
        st.warning("⏳ Replay in progress …")
        if st.button("⏹ STOP REPLAY", width='stretch',
                     help="Stop the historical replay. Partial data already saved to CSV."):
            shared['replay_running'] = False
            st.toast("⏹ Replay stopped — partial data saved to CSV")
            st.rerun()

    st.markdown("---")

    # ── Network Outage Simulator ──────────────────────────────────────────────
    st.markdown("## 📡 NETWORK OUTAGE SIM")
    _offline = st.toggle(
        "Drop Wi-Fi 🚫",
        value=shared['network_offline'],
        help="Pause ThingSpeak & Firebase — local CSV continues uninterrupted.",
    )
    shared['network_offline'] = _offline
    if _offline:
        st.warning("APIs PAUSED — CSV still running")
    else:
        st.success("Network path enabled — service cards confirm actual writes")

    st.markdown("---")

    # ── Data Export ───────────────────────────────────────────────────────────
    st.markdown("## 💾 DATA EXPORT")

    # Quick full-file download buttons
    for _dbf, _label, _tag in [
        (LOCAL_DB_FILE,      "⬇ Real-Time Log (full)",    "realtime"),
        (HISTORICAL_DB_FILE, "⬇ Historical Replay (full)", "hist"),
    ]:
        if os.path.exists(_dbf):
            with open(_dbf, encoding='utf-8') as _count_file:
                _rcount = sum(1 for _ in _count_file) - 1
            _dc1, _dc2 = st.columns([4, 1])
            with _dc1:
                with open(_dbf, 'rb') as _f:
                    _dl_full_clicked = st.download_button(
                        label=f"{_label}  ({max(0,_rcount)} rows)",
                        data=_f, file_name=_dbf, mime='text/csv',
                        width='stretch', key=f"dl_full_{_tag}",
                        help=f"Download the complete {_dbf} file ({max(0,_rcount)} rows) as CSV.",
                    )
                if _dl_full_clicked:
                    st.toast(f"📁 {_label} downloaded ({max(0,_rcount)} rows)")
            with _dc2:
                if st.button(
                    "🗑", key=f"clr_{_tag}", width='stretch',
                    help=f"Clear all readings from {_dbf} — keeps the header row so the file is ready for new data.",
                ):
                    with open(_dbf, 'w', newline='', encoding='utf-8') as _clr_f:
                        csv.writer(_clr_f).writerow(HEADERS)
                    st.toast(f"🗑 {_dbf} cleared — all rows deleted")
                    st.rerun()
        else:
            st.markdown(
                f"<div style='font-size:.68rem;color:#8aaa7a;margin-bottom:4px;'>"
                f"📂 {_dbf} — not yet created</div>",
                unsafe_allow_html=True,
            )

    st.markdown("---")

    # ── Filtered Download by date/time range ──────────────────────────────────
    st.markdown("## 📂 FILTER & DOWNLOAD")

    # Source selector — clears stale result when switched
    _dl_source = st.radio(
        "Source database",
        options=["🕐 Real-Time Log", "📅 Historical Replay"],
        horizontal=True,
        key="dl_source",
    )
    _active_db = LOCAL_DB_FILE if "Real-Time" in _dl_source else HISTORICAL_DB_FILE

    # Detect source switch and clear cached result
    if st.session_state.get('_dl_last_source') != _dl_source:
        st.session_state['_dl_last_source'] = _dl_source
        st.session_state['fb_dl_csv']        = None
        st.session_state['fb_dl_count']      = None
        st.session_state['fb_dl_name']       = None

    # Show row count and date range available in the selected DB
    if os.path.exists(_active_db):
        try:
            _df_info  = pd.read_csv(_active_db, parse_dates=['Timestamp'])
            _db_rows  = len(_df_info)
            _db_min   = _df_info['Timestamp'].min()
            _db_max   = _df_info['Timestamp'].max()
            st.markdown(
                f"<div style='font-size:.68rem;color:#3a7d1e;margin:4px 0;'>"
                f"📊 {_db_rows} rows  ·  "
                f"{_db_min.strftime('%Y-%m-%d %H:%M') if pd.notna(_db_min) else '—'} → "
                f"{_db_max.strftime('%Y-%m-%d %H:%M') if pd.notna(_db_max) else '—'}"
                f"</div>",
                unsafe_allow_html=True,
            )
            # Default date = date of the data in the DB
            _default_date = _db_min.date() if pd.notna(_db_min) else datetime.today().date()
            _default_from = _db_min.time() if pd.notna(_db_min) else datetime(2026,1,1,0,0).time()
            _default_to   = _db_max.time() if pd.notna(_db_max) else datetime(2026,1,1,23,59).time()
        except Exception:
            _db_rows = 0
            _default_date = datetime.today().date()
            _default_from = datetime(2026,1,1,0,0).time()
            _default_to   = datetime(2026,1,1,23,59).time()
    else:
        _db_rows = 0
        _default_date = datetime.today().date()
        _default_from = datetime(2026,1,1,0,0).time()
        _default_to   = datetime(2026,1,1,23,59).time()
        st.markdown(
            f"<div style='font-size:.72rem;color:#8aaa7a;'>{_active_db} not found.</div>",
            unsafe_allow_html=True,
        )

    _dl_date = st.date_input("Date", value=_default_date, key="dl_date")
    _dl_col1, _dl_col2 = st.columns(2)
    with _dl_col1:
        _dl_time_from = st.time_input("From", value=_default_from, step=60, key="dl_time_from")
    with _dl_col2:
        _dl_time_to   = st.time_input("To",   value=_default_to,   step=60, key="dl_time_to")

    _dl_start = datetime.combine(_dl_date, _dl_time_from)
    _dl_end   = datetime.combine(_dl_date, _dl_time_to)
    _dl_valid = _dl_end > _dl_start and _db_rows > 0

    if st.button("🔍 FILTER & EXPORT", width='stretch', disabled=not _dl_valid,
                 key="btn_filter_export",
                 help="Filter the selected database by date and time range, then download the result as CSV."):
        # Always reset before new query
        st.session_state['fb_dl_csv']   = None
        st.session_state['fb_dl_count'] = None
        try:
            _df_src  = pd.read_csv(_active_db, parse_dates=['Timestamp'])
            _mask    = (
                (_df_src['Timestamp'] >= _dl_start) &
                (_df_src['Timestamp'] <= _dl_end)
            )
            _df_filt = _df_src[_mask].sort_values('Timestamp')  # ensure order
            if not _df_filt.empty:
                _prefix  = 'realtime' if 'Real-Time' in _dl_source else 'historical'
                st.session_state['fb_dl_csv']   = _df_filt.to_csv(index=False)
                st.session_state['fb_dl_count'] = len(_df_filt)
                st.session_state['fb_dl_name']  = (
                    f"{_prefix}_{_dl_date}_{_dl_time_from.strftime('%H%M')}"
                    f"-{_dl_time_to.strftime('%H%M')}.csv"
                )
                st.toast(f"✅ {len(_df_filt)} rows ready for download")
            else:
                st.session_state['fb_dl_count'] = 0
        except Exception as _exc:
            st.error(f"Read error: {_exc}")

    # Result display
    if st.session_state.get('fb_dl_csv'):
        st.success(f"✅ {st.session_state['fb_dl_count']} rows matched")
        st.download_button(
            label=f"⬇ Download ({st.session_state['fb_dl_count']} rows)",
            data=st.session_state['fb_dl_csv'],
            file_name=st.session_state.get('fb_dl_name', 'export.csv'),
            mime='text/csv',
            width='stretch',
            key="dl_filtered",
        )
    elif st.session_state.get('fb_dl_count') == 0:
        st.warning(
            f"⚠️ No rows found between {_dl_start.strftime('%Y-%m-%d %H:%M')} "
            f"and {_dl_end.strftime('%Y-%m-%d %H:%M')}."
        )

    st.markdown("---")

    # ── Status footer ─────────────────────────────────────────────────────────
    _side_m = shared.get('metrics', {})
    if shared.get('network_offline', False):
        _ts_label = '⏸ Paused by outage simulator'
        _fb_label = '⏸ Paused by outage simulator'
    else:
        _ts_state = _side_m.get('thingspeak_ok')
        if _ts_state is True:
            _ts_label = f"✅ Last write OK · entry {_side_m.get('ts_entry_id', '—')}"
        elif _ts_state is False:
            _ts_label = '❌ Last write failed'
        else:
            _ts_label = '⚪ Ready, not tested' if WRITE_API_KEY else '⚠️ Not configured'

        _fb_state = _side_m.get('firebase_ok')
        if _fb_state is True:
            _fb_label = '✅ Last write OK'
        elif _fb_state is False:
            _fb_label = '❌ Last write failed'
        else:
            _fb_label = '⚪ Ready, not tested' if firebase_ok else f'⚠️ {firebase_msg[:42]}'

    st.markdown(
        f"<div style='font-size:.68rem;color:#4a6741;line-height:2;'>"
        f"<b>Firebase:</b> {_fb_label}<br>"
        f"<b>ThingSpeak:</b> {_ts_label}</div>"
        f"<div style='font-size:.60rem;color:#8aaa7a;margin-top:8px;'>"
        f"© 2026 — Menawar PV Intelligence</div>",
        unsafe_allow_html=True,
    )


# ═══════════════════════════════════════════════════════════════════════════════
#  MAIN PANEL
# ═══════════════════════════════════════════════════════════════════════════════

# ── MENAWAR Header ────────────────────────────────────────────────────────────
st.markdown("""
<div class='panel-content'>
  <div style='font-size:.58rem;color:#3a7d1e;letter-spacing:3px;text-transform:uppercase;
              margin-bottom:4px;font-weight:600;'>Solar Tracking &amp; IoT System</div>
  <div style='font-family:"Space Grotesk",sans-serif;font-weight:800;font-size:2rem;
              color:#2d6a2d;letter-spacing:4px;'>MENAWAR</div>
  <div style='font-family:"Space Grotesk",sans-serif;font-size:.82rem;font-weight:700;
              color:#3a7d1e;letter-spacing:2px;text-transform:uppercase;margin-top:2px;'>
    Data Collection &amp; SCADA</div>
  <div style='font-size:.65rem;color:#8aaa7a;letter-spacing:1.5px;margin-top:4px;'>
    AI-Powered Dual-Axis Solar Tracker &middot;
    Digital Twin &amp; Data Collection Engine</div>
  <div style='display:inline-block;margin-top:10px;padding:5px 10px;border-radius:999px;
              background:rgba(212,160,48,.12);border:1px solid rgba(212,160,48,.35);
              color:#8b6415;font-size:.58rem;font-weight:800;letter-spacing:1.4px;'>
    DIGITAL TWIN · SIMULATED SENSOR DATA</div>
</div>
""", unsafe_allow_html=True)
st.markdown("<div class='mn-divider'></div>", unsafe_allow_html=True)

m = shared['metrics']

# ── Verified status row ───────────────────────────────────────────────────────
_bc, _tsc, _fbc, _tc = st.columns([1, 1, 1, 2])
with _bc:
    if shared['running']:
        st.success("● SIMULATOR RUNNING")
    else:
        st.error("● SIMULATOR STOPPED")

with _tsc:
    if shared.get('network_offline', False):
        st.warning("⏸ THINGSPEAK PAUSED")
    elif m.get('thingspeak_ok') is True:
        st.success("● THINGSPEAK OK")
    elif m.get('thingspeak_ok') is False:
        st.error("● THINGSPEAK FAILED")
    else:
        if WRITE_API_KEY:
            st.info("○ THINGSPEAK NOT TESTED")
        else:
            st.warning("○ THINGSPEAK NOT CONFIGURED")

with _fbc:
    if shared.get('network_offline', False):
        st.warning("⏸ FIREBASE PAUSED")
    elif m.get('firebase_ok') is True:
        st.success("● FIREBASE OK")
    elif m.get('firebase_ok') is False:
        st.error("● FIREBASE FAILED")
    else:
        if firebase_ok:
            st.info("○ FIREBASE NOT TESTED")
        else:
            st.warning("○ FIREBASE LOCAL MODE")

with _tc:
    st.markdown(
        f"<div style='font-size:.68rem;color:#4a6741;padding-top:4px;line-height:1.8;'>"
        f"Last local tick: <code>{m.get('ts','—')}</code><br>"
        f"Last TS success: <code>{m.get('last_ts_success','—')}</code><br>"
        f"Last FB success: <code>{m.get('last_fb_success','—')}</code></div>",
        unsafe_allow_html=True,
    )

st.markdown("<div class='mn-divider'></div>", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
#  🖥  LIVE SYSTEM TERMINAL  (collapsed in competition view)
# ═══════════════════════════════════════════════════════════════════════════════
with st.expander("🖥 Live System Terminal — Last 200 Lines", expanded=False):
    _term_hdr_col, _term_clr_col = st.columns([5, 1])
    with _term_hdr_col:
        st.caption(
            "Open this panel when the judges ask to see raw simulator, "
            "ThingSpeak and Firebase events."
        )
    with _term_clr_col:
        if st.button("🗑 CLEAR", width='stretch', help="Clear terminal output"):
            shared['terminal'].clear()
            st.rerun()

    _term_ph = st.empty()
    _lines   = list(shared['terminal'])

    _raw = (
        '\n'.join(_lines) if _lines else
        "╔════════════════════════════════════════════════════╗\n"
        "║  MENAWAR SCADA v5.0 — Terminal Ready               ║\n"
        "║                                                    ║\n"
        "║  >>> Press  ▶ START  in the sidebar to begin.     ║\n"
        "╚════════════════════════════════════════════════════╝"
    )

    _term_ph.markdown(
        f"<div class='mn-terminal'>"
        f"<div class='mn-terminal-label'>● System Terminal — MENAWAR SCADA v5.0</div>"
        f"<pre style='color:#b3ffb3 !important'>{_html.escape(_raw)}</pre>"
        f"</div>",
        unsafe_allow_html=True,
    )

st.markdown("<div class='mn-divider'></div>", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
#  🔧  FAULT INJECTION — MANUAL OVERRIDE
# ═══════════════════════════════════════════════════════════════════════════════
st.markdown("""
<div class='mn-section'>
  <span style='font-size:1rem'>🔧</span>
  <span class='mn-section-title'>Fault Injection — Manual Override</span>
</div>
""", unsafe_allow_html=True)

_fault_list    = ['NORMAL', 'SHADOW', 'SOILING', 'SHORT_CIRCUIT', 'DISCONNECT']
_fault_display = {
    'NORMAL':        '☀️ NORMAL',
    'SHADOW':        '☁️ SHADOW',
    'SOILING':       '🌫️ SOILING',
    'SHORT_CIRCUIT': '⚡ SHORT CIRCUIT',
    'DISCONNECT':    '🔌 DISCONNECT',
}

_btn_cols = st.columns(len(_fault_list) + 1)
with _btn_cols[0]:
    if st.button(
        "🔄 AUTO\n(Random)", width='stretch',
        help="Release override — weighted random selection resumes",
    ):
        shared['override_scenario'] = None
        st.rerun()

for _i, _fault in enumerate(_fault_list):
    with _btn_cols[_i + 1]:
        _active = shared.get('override_scenario') == _fault
        if st.button(
            _fault_display[_fault],
            width='stretch',
            type='primary' if _active else 'secondary',
            key=f"fault_{_fault}",
            help=FAULT_RANGES.get(_fault, ''),
        ):
            shared['override_scenario'] = _fault
            st.rerun()

_ov = shared.get('override_scenario')
if _ov:
    _ovc = SCENARIO_COLORS.get(_ov, '#3a7d1e')
    st.markdown(
        f"""<div style='background:{_ovc}10;border:1.5px solid {_ovc}40;
  border-radius:12px;padding:10px 16px;margin-top:4px;
  display:flex;align-items:center;gap:12px;'>
  <span style='font-size:1.2rem;'>{SCENARIO_ICONS.get(_ov,'❓')}</span>
  <div>
    <span style='font-family:"Space Grotesk",sans-serif;font-weight:700;
        color:{_ovc};font-size:.8rem;'>Override Active — {_ov}</span>
    <span style='font-size:.68rem;color:#4a6741;margin-left:10px;'>
      {FAULT_RANGES.get(_ov,'')}</span>
  </div>
</div>""",
        unsafe_allow_html=True,
    )
else:
    st.markdown(
        "<div style='background:rgba(58,125,30,.05);border:1px solid rgba(58,125,30,.14);"
        "border-radius:12px;padding:10px 16px;font-size:.78rem;color:#4a6741;margin-top:4px;'>"
        "🎲 <b>Auto Mode</b> — Scenarios rotate randomly every 15 ticks "
        "(90 % Normal · 5 % Shadow · 3 % Soiling · 1 % Short Circuit · 1 % Disconnect)"
        "</div>",
        unsafe_allow_html=True,
    )

st.markdown("<div class='mn-divider'></div>", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
#  📊  LIVE KPI METRICS — ROW 1
# ═══════════════════════════════════════════════════════════════════════════════
st.markdown("""
<div class='mn-section'>
  <span style='font-size:1rem'>📊</span>
  <span class='mn-section-title'>Live System Metrics</span>
</div>
""", unsafe_allow_html=True)

_r1 = st.columns(5)
_r1[0].metric("🎭 Scenario",      m['scenario'],
              help="Current operating scenario: NORMAL, SHADOW, SOILING, SHORT_CIRCUIT, DISCONNECT, or NIGHT_MODE.")
_r1[1].metric(
    "⚡ PV Power",  f"{m['power_w']:.2f} W",
    delta=f"{m['power_w'] - CONSTANT_LOAD_W:+.2f} W net",
    help=f"Solar panel output power. Delta = net power after subtracting the {CONSTANT_LOAD_W} W constant load.",
)
_r1[2].metric("🔋 Battery SOC",   f"{m['soc']:.1f} %",
              help="State of Charge — Ultracell UL 9-12 piecewise calibration. "
                   "11.48 V = 9.5 % · 12.08 V = 30 % · 12.50 V = 50 % · 14.00 V = 100 %. "
                   "Night discharge floor: 30 % (battery protection cutoff).")
_r1[3].metric("🔌 Battery V",     f"{m['v_batt']:.3f} V",
              help="Open-circuit battery voltage. Charges during production hours (06:00–19:30); discharges under load at night with a 30 % SOC floor.")
_r1[4].metric("📡 Network",       m.get('network', '—'),
              help="ONLINE means the cloud path is enabled; the service status cards confirm actual writes. OFFLINE pauses APIs while local CSV continues.")

_r2 = st.columns(5)
_r2[0].metric("☀️ PV Voltage",   f"{m['v_pv']:.2f} V",
              help="Simulated PV panel terminal voltage (scenario-dependent).")
_r2[1].metric("⚡ PV Current",   f"{m['amp']:.3f} A",
              help="Simulated PV output current (scenario-dependent).")
_r2[2].metric("🌡 UV Ideal",     f"{m['uv_ideal']:.2f}",
              help="Ideal UV index calculated from the solar elevation angle (sine curve, 0 at sunrise/sunset, peak at solar noon).")
_r2[3].metric(
    "📡 UV Actual",  f"{m['uv_actual']:.2f}",
    delta=f"{m['uv_actual'] - m['uv_ideal']:+.2f} dev",
    help="Measured UV index after scenario effects. Negative deviation indicates shading or soiling. SHADOW forces UV ≤ 20 % of ideal.",
)
_r2[4].metric("🌫 Dust / Soiling", f"{m['dust']:.1f} %",
              help="Dust coverage ratio. SOILING scenario pushes this to 75–95 %; other scenarios keep it near 0 %.")

st.markdown("<div class='mn-divider'></div>", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
#  📈  LIVE PLOTLY CHART  (dual y-axis: Power W + Battery V)
# ═══════════════════════════════════════════════════════════════════════════════
st.markdown("""
<div class='mn-section'>
  <span style='font-size:1rem'>📈</span>
  <span class='mn-section-title'>Real-Time Power &amp; Battery Voltage — Last 50 Ticks</span>
</div>
""", unsafe_allow_html=True)

_chart_ph = st.empty()

if shared['chart_data']:
    _cdf   = pd.DataFrame(list(shared['chart_data']))
    _xtick = list(range(len(_cdf)))

    _fig = go.Figure()
    _fig.add_trace(go.Scatter(
        x=_xtick, y=_cdf['Power_W'],
        mode='lines', name='Power (W)',
        line=dict(color='#3a7d1e', width=2.5),
        fill='tozeroy', fillcolor='rgba(58,125,30,0.07)',
        hovertemplate='Tick %{x}<br>Power: %{y:.2f} W<extra></extra>',
    ))
    _fig.add_trace(go.Scatter(
        x=_xtick, y=_cdf['V_Batt'],
        mode='lines', name='V_Batt (V)',
        line=dict(color='#d4a030', width=1.8, dash='dot'),
        yaxis='y2',
        hovertemplate='Tick %{x}<br>V_Batt: %{y:.3f} V<extra></extra>',
    ))
    _fig.add_hline(
        y=CONSTANT_LOAD_W,
        line=dict(color='#dc2626', width=1, dash='dash'),
        annotation_text=f'Load {CONSTANT_LOAD_W} W',
        annotation_font=dict(color='#dc2626', size=9),
    )
    _fig.update_layout(**light_layout(
        height=240,
        yaxis=dict(
            title='Power (W)', range=[0, 22],
            gridcolor=GRID_COLOR,
            tickfont=dict(color='#3a7d1e'),
            title_font=dict(color='#3a7d1e'),
        ),
        yaxis2=dict(
            title='Battery (V)', overlaying='y', side='right',
            range=[10.0, 15.0], gridcolor='rgba(0,0,0,0)',
            tickfont=dict(color='#d4a030'),
            title_font=dict(color='#d4a030'),
        ),
        legend=dict(
            orientation='h', y=1.08, x=0,
            bgcolor='rgba(0,0,0,0)', font=dict(size=9, color=FONT_COLOR),
        ),
        margin=dict(l=12, r=50, t=30, b=28),
        hovermode='x unified',
    ))
    _chart_ph.plotly_chart(_fig, width='stretch', key="live_chart")
else:
    _chart_ph.markdown("""
<div class='mn-card' style='text-align:center;padding:40px 20px;'>
  <div style='font-size:2rem;margin-bottom:10px;'>📡</div>
  <div style='font-family:"Space Grotesk",sans-serif;color:#4a6741;
              font-size:.85rem;font-weight:600;'>Waiting for simulation data</div>
  <div style='font-size:.75rem;color:#8aaa7a;margin-top:6px;'>
    Press ▶ START in the sidebar to begin data collection</div>
</div>""", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
#  🔄  AUTO-REFRESH  (1 s cadence while simulation is running)
# ═══════════════════════════════════════════════════════════════════════════════
if shared['running'] or shared.get('replay_running', False):
    time.sleep(1)
    st.rerun()
