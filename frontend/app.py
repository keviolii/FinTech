"""Streamlit dashboard — consumes the Neuro-Finance Guardian REST API.

Three-screen flow:
    1. Landing page (product intro)
    2. Login / Register
    3. Dashboard (the existing monitoring UI)

Run:
    streamlit run frontend/app.py
"""

from __future__ import annotations

import time

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

API_BASE = "http://localhost:8000"
API = {
    "dashboard": f"{API_BASE}/api/v1/dashboard",
    "transactions": f"{API_BASE}/api/v1/transactions",
    "alerts": f"{API_BASE}/api/v1/alerts",
    "notifications": f"{API_BASE}/api/v1/notifications",
    "profile": f"{API_BASE}/api/v1/profile",
    "simulate": f"{API_BASE}/api/v1/simulate",
    "reset": f"{API_BASE}/api/v1/reset",
    "health": f"{API_BASE}/health",
    "register": f"{API_BASE}/api/v1/auth/register",
    "login": f"{API_BASE}/api/v1/auth/login",
    "verify": f"{API_BASE}/api/v1/auth/verify",
}

SCENARIO_LABELS: dict[str, str] = {
    "coerced_transfer": "Coerced Transfer (Tech-Support Scam)",
    "casino_withdrawal": "Casino Withdrawal",
    "gift_card_scam": "Gift Card Scam",
    "romance_scam": "Romance Scam (Int'l Wire)",
    "duplicate_charge": "Duplicate Charge",
}

SCENARIO_STORIES: dict[str, str] = {
    "coerced_transfer": (
        "Margaret receives a pop-up claiming her computer is infected. "
        "A caller posing as 'Windows Support' pressures her into wiring $4,999 "
        "to 'fix' the issue \u2014 just under the federal reporting threshold."
    ),
    "casino_withdrawal": (
        "A new 'friend' from the senior center drives Margaret to a casino "
        "and encourages her to withdraw $2,500 \u2014 20x her normal discretionary spend."
    ),
    "gift_card_scam": (
        "Margaret is told she's won a prize but must pay 'taxes' via gift cards. "
        "She purchases $3,000 in cards at a retailer she's never visited."
    ),
    "romance_scam": (
        "After weeks of online messaging, a person Margaret has never met in person "
        "convinces her to wire $7,500 internationally to cover a 'medical emergency'."
    ),
    "duplicate_charge": (
        "A skimming device at a local diner copies Margaret's card. "
        "A duplicate charge appears within hours of the original."
    ),
}

RISK_COLORS = {
    "CRITICAL": "#FF1744",
    "HIGH": "#FF9100",
    "MEDIUM": "#FFD600",
    "LOW": "#69F0AE",
    "NONE": "#B0BEC5",
}

# ---------------------------------------------------------------------------
# API helpers
# ---------------------------------------------------------------------------

def api_get(url: str, stop_on_fail: bool = True) -> dict | list | None:
    try:
        resp = requests.get(url, timeout=5)
        resp.raise_for_status()
        return resp.json()
    except requests.ConnectionError:
        if stop_on_fail:
            st.error("Cannot reach the API. Is the backend running on port 8000?")
            st.stop()
        return None
    except requests.HTTPError:
        return None


def api_post(url: str, json_body: dict | None = None) -> dict | None:
    try:
        resp = requests.post(url, json=json_body, timeout=5)
        resp.raise_for_status()
        return resp.json()
    except requests.ConnectionError:
        st.error("Cannot reach the API. Is the backend running on port 8000?")
        st.stop()
    except requests.HTTPError as exc:
        try:
            detail = exc.response.json().get("detail", str(exc))
        except Exception:
            detail = str(exc)
        return {"error": detail}


# ---------------------------------------------------------------------------
# Global CSS — dark fintech theme
# ---------------------------------------------------------------------------

GLOBAL_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap');

/* ---- Core ---- */
.stApp {
    background: linear-gradient(170deg, #0D1117 0%, #161B22 40%, #0D1117 100%);
    font-family: 'Inter', sans-serif;
}
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #161B22 0%, #0D1117 100%);
    border-right: 1px solid #21262D;
}
[data-testid="stSidebar"] * { color: #C9D1D9 !important; }
header[data-testid="stHeader"] { background: transparent; }

/* ---- Reusable keyframes ---- */
@keyframes dash-fade-in {
    from { opacity: 0; transform: translateY(18px); }
    to   { opacity: 1; transform: translateY(0); }
}
@keyframes dash-fade-in-scale {
    from { opacity: 0; transform: translateY(14px) scale(0.97); }
    to   { opacity: 1; transform: translateY(0) scale(1); }
}
@keyframes dash-slide-right {
    from { opacity: 0; transform: translateX(-20px); }
    to   { opacity: 1; transform: translateX(0); }
}
@keyframes shimmer-sweep {
    0%   { background-position: 200% 0; }
    100% { background-position: -200% 0; }
}

/* ---- Dashboard background ---- */
.dash-bg {
    position: fixed; top: 0; left: 0; width: 100%; height: 100%;
    pointer-events: none; z-index: 0; overflow: hidden;
}
.dash-bg .d-orb {
    position: absolute; border-radius: 50%; filter: blur(100px); opacity: 0.06;
    animation: d-orb-drift 25s ease-in-out infinite alternate;
}
.dash-bg .d-orb-1 { width: 500px; height: 500px; background: #4FC3F7; top: -5%; right: -5%; }
.dash-bg .d-orb-2 { width: 400px; height: 400px; background: #00E676; bottom: 10%; left: -5%; animation-delay: -8s; }
@keyframes d-orb-drift {
    0%   { transform: translate(0, 0); }
    50%  { transform: translate(30px, -20px); }
    100% { transform: translate(-20px, 15px); }
}
.dash-grid {
    position: fixed; top: 0; left: 0; width: 100%; height: 100%;
    pointer-events: none; z-index: 0;
    background-image:
        linear-gradient(rgba(79,195,247,0.02) 1px, transparent 1px),
        linear-gradient(90deg, rgba(79,195,247,0.02) 1px, transparent 1px);
    background-size: 80px 80px;
}

/* ---- Banners ---- */
.safe-banner {
    background: linear-gradient(135deg, #0D3320 0%, #1B5E20 50%, #2E7D32 100%);
    color: #A5D6A7; padding: 22px 30px; border-radius: 16px;
    text-align: center; font-size: 1.1rem; font-weight: 600;
    margin-bottom: 1.5rem; border: 1px solid #2E7D32;
    box-shadow: 0 0 40px rgba(46,125,50,0.15);
    letter-spacing: 2px; text-transform: uppercase;
    animation: dash-fade-in 0.8s ease-out;
    position: relative; overflow: hidden;
}
.safe-banner::after {
    content: ''; position: absolute; top: 0; left: 0; width: 100%; height: 100%;
    background: linear-gradient(90deg, transparent, rgba(255,255,255,0.03), transparent);
    background-size: 200% 100%;
    animation: shimmer-sweep 5s linear infinite;
}
.alert-banner {
    background: linear-gradient(135deg, #3E0000 0%, #B71C1C 50%, #D32F2F 100%);
    color: #FFCDD2; padding: 22px 30px; border-radius: 16px;
    text-align: center; font-size: 1.1rem; font-weight: 700;
    margin-bottom: 1.5rem; border: 1px solid #EF5350;
    box-shadow: 0 0 60px rgba(211,47,47,0.3);
    letter-spacing: 2px; text-transform: uppercase;
    animation: alert-entrance 0.6s ease-out, alert-glow 2s ease-in-out 0.6s infinite alternate;
    position: relative; overflow: hidden;
}
.alert-banner::before {
    content: ''; position: absolute; top: 0; left: -100%; width: 50%; height: 100%;
    background: linear-gradient(90deg, transparent, rgba(255,255,255,0.08), transparent);
    animation: alert-flash 3s ease-in-out infinite;
}
@keyframes alert-entrance {
    from { opacity: 0; transform: scale(0.95); }
    to   { opacity: 1; transform: scale(1); }
}
@keyframes alert-glow {
    from { box-shadow: 0 0 30px rgba(211,47,47,0.2); }
    to   { box-shadow: 0 0 80px rgba(211,47,47,0.5), 0 0 120px rgba(211,47,47,0.15); }
}
@keyframes alert-flash {
    0%, 100% { left: -100%; }
    50%      { left: 150%; }
}

/* ---- Metrics ---- */
[data-testid="stMetric"] {
    background: #161B22; border: 1px solid #21262D;
    border-radius: 12px; padding: 16px 20px;
    animation: dash-fade-in-scale 0.6s ease-out both;
    transition: border-color 0.3s ease, box-shadow 0.3s ease;
    position: relative; overflow: hidden;
}
[data-testid="stMetric"]:hover {
    border-color: #4FC3F7;
    box-shadow: 0 0 20px rgba(79,195,247,0.1);
}
[data-testid="stMetric"]::after {
    content: ''; position: absolute; bottom: 0; left: 0;
    width: 100%; height: 2px;
    background: linear-gradient(90deg, #4FC3F7, #00E676);
    opacity: 0; transition: opacity 0.3s ease;
}
[data-testid="stMetric"]:hover::after { opacity: 1; }
[data-testid="stMetricLabel"] { color: #8B949E !important; font-size: 0.8rem !important; }
[data-testid="stMetricValue"] { color: #ECEFF1 !important; }

/* stagger the 4 metric columns */
[data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(2) [data-testid="stMetric"] { animation-delay: 0.1s; }
[data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(3) [data-testid="stMetric"] { animation-delay: 0.2s; }
[data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(4) [data-testid="stMetric"] { animation-delay: 0.3s; }
[data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(5) [data-testid="stMetric"] { animation-delay: 0.4s; }

/* ---- Analysis card ---- */
.ai-analysis-card {
    background: linear-gradient(135deg, #0D1117 0%, #161B22 100%);
    border: 1px solid #FFD600; border-radius: 16px; padding: 28px;
    box-shadow: 0 0 30px rgba(255,214,0,0.08);
    animation: dash-fade-in-scale 0.7s ease-out 0.2s both;
    position: relative; overflow: hidden;
}
.ai-analysis-card::before {
    content: ''; position: absolute; top: 0; left: 0;
    width: 100%; height: 2px;
    background: linear-gradient(90deg, transparent, #FFD600, #FF6B6B, transparent);
    background-size: 200% 100%;
    animation: shimmer-sweep 4s linear infinite;
}
.ai-analysis-card h4 {
    color: #FFD600; margin: 0 0 6px 0; font-size: 0.8rem;
    text-transform: uppercase; letter-spacing: 3px;
}
.ai-analysis-card .risk-badge {
    display: inline-block; padding: 4px 14px; border-radius: 20px;
    font-weight: 700; font-size: 0.75rem; letter-spacing: 1px; margin-bottom: 12px;
    animation: badge-pulse 2s ease-in-out infinite;
}
@keyframes badge-pulse {
    0%, 100% { transform: scale(1); }
    50%      { transform: scale(1.05); }
}
.risk-CRITICAL { background: #B71C1C; color: #FFCDD2; box-shadow: 0 0 12px rgba(183,28,28,0.4); }
.risk-HIGH     { background: #E65100; color: #FFE0B2; box-shadow: 0 0 12px rgba(230,81,0,0.3); }
.risk-MEDIUM   { background: #F9A825; color: #1a1a1a; }
.ai-analysis-card .explanation { color: #C9D1D9; line-height: 1.7; font-size: 0.95rem; }
.ai-analysis-card .recommendation {
    margin-top: 16px; padding: 14px; background: rgba(255,214,0,0.06);
    border-left: 3px solid #FFD600; border-radius: 0 8px 8px 0;
    color: #FFF9C4; font-size: 0.88rem;
    animation: rec-slide-in 0.5s ease-out 0.8s both;
}
@keyframes rec-slide-in {
    from { opacity: 0; transform: translateX(-10px); }
    to   { opacity: 1; transform: translateX(0); }
}

/* ---- SMS box ---- */
.sms-box {
    background: #0D1117; color: #00E676; padding: 24px;
    border-radius: 16px; font-family: 'Courier New', monospace;
    border: 1px solid #00E676; font-size: 0.85rem; line-height: 1.6;
    box-shadow: 0 0 30px rgba(0,230,118,0.08);
    position: relative; overflow: hidden;
    animation: dash-fade-in-scale 0.7s ease-out 0.4s both;
}
.sms-box::before {
    content: "SMS"; position: absolute; top: 8px; right: 12px;
    font-size: 0.65rem; color: #00E676; opacity: 0.4;
    letter-spacing: 2px; font-weight: 700;
}
.sms-box::after {
    content: ''; position: absolute; top: 0; left: 0;
    width: 100%; height: 1px;
    background: linear-gradient(90deg, transparent, #00E676, transparent);
    background-size: 200% 100%;
    animation: shimmer-sweep 3s linear infinite;
}

/* ---- Story card ---- */
.story-card {
    background: linear-gradient(135deg, #1A1A2E 0%, #16213E 100%);
    border: 1px solid #0F3460; border-radius: 16px;
    padding: 24px 28px; margin-bottom: 1.5rem;
    box-shadow: 0 4px 24px rgba(0,0,0,0.3);
    animation: dash-slide-right 0.7s ease-out;
    position: relative; overflow: hidden;
}
.story-card::before {
    content: ''; position: absolute; top: 0; left: 0;
    width: 3px; height: 100%;
    background: linear-gradient(180deg, #E94560, #4FC3F7);
    border-radius: 3px 0 0 3px;
    animation: story-bar-grow 0.8s ease-out 0.3s both;
}
@keyframes story-bar-grow {
    from { height: 0; }
    to   { height: 100%; }
}
.story-card .label {
    color: #E94560; font-size: 0.7rem; font-weight: 700;
    text-transform: uppercase; letter-spacing: 3px; margin-bottom: 8px;
    padding-left: 8px;
}
.story-card .text {
    color: #A5B4C4; font-size: 0.95rem; line-height: 1.7;
    padding-left: 8px;
}

/* ---- Section headers ---- */
.section-header {
    color: #ECEFF1; font-size: 1rem; font-weight: 600;
    margin: 1.5rem 0 0.8rem 0; letter-spacing: 0.5px;
    animation: dash-fade-in 0.5s ease-out;
    position: relative; display: inline-block;
    padding-bottom: 6px;
}
.section-header::after {
    content: ''; position: absolute; bottom: 0; left: 0;
    width: 40px; height: 2px;
    background: linear-gradient(90deg, #4FC3F7, transparent);
    border-radius: 2px;
}

/* ---- Chart containers ---- */
[data-testid="stPlotlyChart"] {
    animation: dash-fade-in-scale 0.8s ease-out 0.3s both;
    border-radius: 16px;
    overflow: hidden;
}

/* ---- Sidebar animations ---- */
[data-testid="stSidebar"] [data-testid="stButton"] button {
    transition: all 0.3s ease;
}
[data-testid="stSidebar"] [data-testid="stButton"] button:hover {
    transform: translateY(-1px);
    box-shadow: 0 4px 12px rgba(0,0,0,0.3);
}

/* ---- Live status dot ---- */
.live-dot {
    display: inline-block; width: 8px; height: 8px;
    border-radius: 50%; background: #00E676;
    margin-right: 6px; vertical-align: middle;
    animation: live-blink 2s ease-in-out infinite;
}
.live-dot.alert { background: #FF1744; }
@keyframes live-blink {
    0%, 100% { opacity: 1; box-shadow: 0 0 4px currentColor; }
    50%      { opacity: 0.4; box-shadow: 0 0 8px currentColor; }
}

/* ---- Notification cards in expander ---- */
.notif-card {
    background: #161B22; padding: 10px 14px; border-radius: 8px;
    margin-bottom: 6px; font-size: 0.78rem; border: 1px solid #21262D;
    transition: border-color 0.2s ease;
    animation: dash-fade-in 0.4s ease-out both;
}
.notif-card:hover { border-color: #4FC3F7; }

/* ---- Trusted circle items ---- */
.tc-item {
    font-size: 0.82rem; color: #C9D1D9; margin-bottom: 6px;
    padding: 6px 8px; border-radius: 6px;
    transition: background 0.2s ease;
}
.tc-item:hover { background: rgba(79,195,247,0.06); }

/* ---- Footer ---- */
.dash-footer {
    text-align: center; padding: 30px 0 10px 0;
    color: #21262D; font-size: 0.75rem;
    animation: dash-fade-in 0.5s ease-out 1s both;
}
</style>
"""


# ╔═════════════════════════════════════════════════════════════════════════╗
# ║  PAGE 1 — LANDING                                                      ║
# ╚═════════════════════════════════════════════════════════════════════════╝

LANDING_CSS = """
<style>
/* ---- Animated background particles ---- */
.landing-bg {
    position: fixed; top: 0; left: 0; width: 100%; height: 100%;
    pointer-events: none; z-index: 0; overflow: hidden;
}
.landing-bg .orb {
    position: absolute; border-radius: 50%; filter: blur(80px); opacity: 0.12;
    animation: orb-float 20s ease-in-out infinite alternate;
}
.landing-bg .orb-1 {
    width: 500px; height: 500px; background: #4FC3F7;
    top: -10%; left: -5%; animation-duration: 22s;
}
.landing-bg .orb-2 {
    width: 400px; height: 400px; background: #00E676;
    bottom: -10%; right: -5%; animation-duration: 18s; animation-delay: -5s;
}
.landing-bg .orb-3 {
    width: 300px; height: 300px; background: #FFD600;
    top: 40%; left: 50%; animation-duration: 25s; animation-delay: -10s;
}
@keyframes orb-float {
    0%   { transform: translate(0, 0) scale(1); }
    33%  { transform: translate(40px, -30px) scale(1.1); }
    66%  { transform: translate(-20px, 20px) scale(0.95); }
    100% { transform: translate(30px, -10px) scale(1.05); }
}

/* ---- Grid lines overlay ---- */
.grid-overlay {
    position: fixed; top: 0; left: 0; width: 100%; height: 100%;
    pointer-events: none; z-index: 0;
    background-image:
        linear-gradient(rgba(79,195,247,0.03) 1px, transparent 1px),
        linear-gradient(90deg, rgba(79,195,247,0.03) 1px, transparent 1px);
    background-size: 60px 60px;
    animation: grid-scroll 30s linear infinite;
}
@keyframes grid-scroll {
    0%   { background-position: 0 0; }
    100% { background-position: 60px 60px; }
}

/* ---- Hero ---- */
.landing-hero {
    text-align: center;
    padding: 70px 20px 30px 20px;
    position: relative; z-index: 1;
    animation: hero-fade-in 1.2s ease-out;
}
@keyframes hero-fade-in {
    from { opacity: 0; transform: translateY(30px); }
    to   { opacity: 1; transform: translateY(0); }
}
.landing-hero .logo {
    font-size: 5rem; margin-bottom: 16px;
    animation: logo-pulse 3s ease-in-out infinite, logo-entrance 1s ease-out;
    filter: drop-shadow(0 0 40px rgba(79,195,247,0.5));
}
@keyframes logo-pulse {
    0%, 100% { filter: drop-shadow(0 0 30px rgba(79,195,247,0.4)); transform: scale(1); }
    50%      { filter: drop-shadow(0 0 60px rgba(0,230,118,0.5)); transform: scale(1.05); }
}
@keyframes logo-entrance {
    from { opacity: 0; transform: scale(0.5) rotate(-10deg); }
    to   { opacity: 1; transform: scale(1) rotate(0deg); }
}
.landing-hero h1 {
    font-size: 3.2rem; font-weight: 900;
    background: linear-gradient(135deg, #4FC3F7 0%, #00E676 40%, #FFD600 70%, #FF6B6B 100%);
    background-size: 200% 200%;
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    background-clip: text;
    animation: gradient-shift 4s ease-in-out infinite, text-slide-up 1s ease-out 0.3s both;
    margin: 0 0 6px 0; letter-spacing: -1px;
}
@keyframes gradient-shift {
    0%, 100% { background-position: 0% 50%; }
    50%      { background-position: 100% 50%; }
}
@keyframes text-slide-up {
    from { opacity: 0; transform: translateY(20px); }
    to   { opacity: 1; transform: translateY(0); }
}
.landing-hero .subtitle {
    font-size: 1rem; color: #4FC3F7; font-weight: 500;
    letter-spacing: 4px; text-transform: uppercase;
    margin-bottom: 20px;
    animation: text-slide-up 1s ease-out 0.5s both;
}
.landing-hero .tagline {
    font-size: 1.15rem; color: #8B949E;
    max-width: 620px; margin: 0 auto 20px auto; line-height: 1.7;
    animation: text-slide-up 1s ease-out 0.7s both;
}

/* ---- Typing cursor for the tagline emphasis ---- */
.typing-line {
    display: inline-block;
    font-weight: 600; color: #ECEFF1;
    border-right: 2px solid #4FC3F7;
    padding-right: 4px;
    animation: blink-cursor 0.8s step-end infinite;
}
@keyframes blink-cursor {
    50% { border-color: transparent; }
}

/* ---- Stat counters ---- */
.stat-row {
    display: flex; justify-content: center; gap: 50px;
    margin: 10px auto 50px auto; position: relative; z-index: 1;
    animation: text-slide-up 1s ease-out 0.9s both;
}
.stat-item { text-align: center; }
.stat-item .number {
    font-size: 2.5rem; font-weight: 900;
    background: linear-gradient(180deg, #4FC3F7, #00E676);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    background-clip: text;
}
.stat-item .label {
    font-size: 0.7rem; color: #586069;
    text-transform: uppercase; letter-spacing: 2px; margin-top: 4px;
}
.stat-item .bar {
    height: 3px; margin: 8px auto 0 auto; border-radius: 2px;
    background: linear-gradient(90deg, #4FC3F7, #00E676);
    animation: bar-grow 2s ease-out 1.2s both;
}
@keyframes bar-grow {
    from { width: 0; }
    to   { width: 80px; }
}

/* ---- Divider line ---- */
.glow-divider {
    width: 120px; height: 2px; margin: 0 auto 40px auto;
    background: linear-gradient(90deg, transparent, #4FC3F7, #00E676, transparent);
    border-radius: 2px;
    animation: divider-glow 3s ease-in-out infinite alternate, text-slide-up 1s ease-out 1s both;
}
@keyframes divider-glow {
    from { opacity: 0.4; width: 100px; }
    to   { opacity: 1; width: 160px; }
}

/* ---- Feature cards ---- */
.feature-grid {
    display: grid; grid-template-columns: repeat(3, 1fr);
    gap: 20px; max-width: 960px;
    margin: 0 auto 50px auto; padding: 0 20px;
    position: relative; z-index: 1;
}
.feature-card {
    background: linear-gradient(135deg, rgba(22,27,34,0.9) 0%, rgba(28,35,51,0.9) 100%);
    border: 1px solid #21262D; border-radius: 20px;
    padding: 32px 24px; text-align: center;
    transition: all 0.4s cubic-bezier(0.25, 0.46, 0.45, 0.94);
    position: relative; overflow: hidden;
    backdrop-filter: blur(10px);
}
.feature-card::before {
    content: ''; position: absolute; top: 0; left: -100%; width: 100%; height: 100%;
    background: linear-gradient(90deg, transparent, rgba(79,195,247,0.05), transparent);
    transition: left 0.6s ease;
}
.feature-card:hover::before { left: 100%; }
.feature-card:hover {
    transform: translateY(-8px);
    border-color: #4FC3F7;
    box-shadow: 0 20px 40px rgba(0,0,0,0.4), 0 0 30px rgba(79,195,247,0.1);
}
.feature-card .icon {
    font-size: 2.4rem; margin-bottom: 14px;
    display: inline-block;
}
.feature-card:nth-child(1) { animation: card-enter 0.8s ease-out 1.1s both; }
.feature-card:nth-child(2) { animation: card-enter 0.8s ease-out 1.3s both; }
.feature-card:nth-child(3) { animation: card-enter 0.8s ease-out 1.5s both; }
@keyframes card-enter {
    from { opacity: 0; transform: translateY(40px) scale(0.95); }
    to   { opacity: 1; transform: translateY(0) scale(1); }
}
.feature-card h3 {
    color: #ECEFF1; font-size: 1.05rem; font-weight: 700; margin: 0 0 10px 0;
}
.feature-card p {
    color: #8B949E; font-size: 0.82rem; line-height: 1.6; margin: 0;
}
.feature-card .tech-tag {
    display: inline-block; margin-top: 14px;
    padding: 3px 10px; border-radius: 12px;
    font-size: 0.65rem; font-weight: 600; letter-spacing: 1px;
    background: rgba(79,195,247,0.1); color: #4FC3F7;
    border: 1px solid rgba(79,195,247,0.2);
}

/* ---- How it works (horizontal pipeline) ---- */
.pipeline {
    display: flex; align-items: center; justify-content: center;
    gap: 0; max-width: 900px; margin: 0 auto 50px auto;
    padding: 0 20px; position: relative; z-index: 1;
    animation: text-slide-up 1s ease-out 1.7s both;
}
.pipeline-step {
    text-align: center; flex: 1;
    padding: 20px 16px;
}
.pipeline-step .step-num {
    width: 36px; height: 36px; border-radius: 50%;
    display: inline-flex; align-items: center; justify-content: center;
    font-size: 0.85rem; font-weight: 800; margin-bottom: 10px;
    background: linear-gradient(135deg, #4FC3F7, #00E676);
    color: #0D1117;
}
.pipeline-step .step-title {
    color: #ECEFF1; font-size: 0.85rem; font-weight: 600; margin-bottom: 4px;
}
.pipeline-step .step-desc {
    color: #586069; font-size: 0.72rem; line-height: 1.4;
}
.pipeline-arrow {
    color: #21262D; font-size: 1.4rem; flex-shrink: 0;
    animation: arrow-pulse 2s ease-in-out infinite;
}
@keyframes arrow-pulse {
    0%, 100% { opacity: 0.3; transform: translateX(0); }
    50%      { opacity: 0.8; transform: translateX(4px); }
}

/* ---- Trust banner ---- */
.trust-banner {
    text-align: center; padding: 30px 20px;
    margin: 0 auto 30px auto; max-width: 750px;
    position: relative; z-index: 1;
    animation: text-slide-up 1s ease-out 1.9s both;
}
.trust-banner p {
    color: #586069; font-size: 0.78rem; line-height: 1.6;
}
.shield-row {
    display: flex; justify-content: center; gap: 20px;
    margin-top: 16px; flex-wrap: wrap;
}
.shield-badge {
    display: inline-flex; align-items: center; gap: 6px;
    padding: 6px 14px; border-radius: 20px;
    background: rgba(79,195,247,0.06);
    border: 1px solid rgba(79,195,247,0.15);
    font-size: 0.7rem; color: #4FC3F7; letter-spacing: 0.5px;
    transition: all 0.3s ease;
}
.shield-badge:hover {
    background: rgba(79,195,247,0.12);
    border-color: rgba(79,195,247,0.3);
    transform: translateY(-2px);
}
</style>
"""


def render_landing_page() -> None:
    st.markdown(LANDING_CSS, unsafe_allow_html=True)

    # Animated background orbs + grid
    st.markdown(
        """
        <div class="landing-bg">
            <div class="orb orb-1"></div>
            <div class="orb orb-2"></div>
            <div class="orb orb-3"></div>
        </div>
        <div class="grid-overlay"></div>
        """,
        unsafe_allow_html=True,
    )

    # Hero section
    st.markdown(
        """
        <div class="landing-hero">
            <div class="logo">&#x1F9E0;</div>
            <h1>Neuro-Finance Guardian</h1>
            <div class="subtitle">Cognitive Financial Protection</div>
            <div class="tagline">
                AI-powered monitoring that detects exploitation patterns
                before they drain a lifetime of savings.<br>
                <span class="typing-line">Protecting those who can't protect themselves.</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Stats
    st.markdown(
        """
        <div class="stat-row">
            <div class="stat-item">
                <div class="number">$36.5B</div>
                <div class="label">Lost to elder fraud yearly</div>
                <div class="bar"></div>
            </div>
            <div class="stat-item">
                <div class="number">1 in 5</div>
                <div class="label">Seniors targeted annually</div>
                <div class="bar"></div>
            </div>
            <div class="stat-item">
                <div class="number">&lt;4%</div>
                <div class="label">Cases reported to authorities</div>
                <div class="bar"></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Glowing divider
    st.markdown('<div class="glow-divider"></div>', unsafe_allow_html=True)

    # Feature cards
    st.markdown(
        """
        <div class="feature-grid">
            <div class="feature-card">
                <div class="icon">&#x1F50D;</div>
                <h3>Anomaly Detection</h3>
                <p>Z-score statistical analysis combined with a keyword threat engine
                flags transactions that deviate from established behavior baselines.</p>
                <span class="tech-tag">STATISTICAL ENGINE</span>
            </div>
            <div class="feature-card">
                <div class="icon">&#x1F6E1;&#xFE0F;</div>
                <h3>Trusted Circle</h3>
                <p>Instant SMS and email alerts to family members and financial
                advisors the moment suspicious activity is detected.</p>
                <span class="tech-tag">REAL-TIME ALERTS</span>
            </div>
            <div class="feature-card">
                <div class="icon">&#x1F9E0;</div>
                <h3>Cognitive Modeling</h3>
                <p>Behavioral baselines adapt over time. The system detects when
                spending patterns suggest cognitive decline or external coercion.</p>
                <span class="tech-tag">AI-POWERED</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # How it works pipeline
    st.markdown(
        """
        <div class="pipeline">
            <div class="pipeline-step">
                <div class="step-num">1</div>
                <div class="step-title">Monitor</div>
                <div class="step-desc">Bank feed connects<br>in real time</div>
            </div>
            <div class="pipeline-arrow">&#x25B6;</div>
            <div class="pipeline-step">
                <div class="step-num">2</div>
                <div class="step-title">Analyze</div>
                <div class="step-desc">AI scores every<br>transaction</div>
            </div>
            <div class="pipeline-arrow">&#x25B6;</div>
            <div class="pipeline-step">
                <div class="step-num">3</div>
                <div class="step-title">Detect</div>
                <div class="step-desc">Anomalies flagged<br>instantly</div>
            </div>
            <div class="pipeline-arrow">&#x25B6;</div>
            <div class="pipeline-step">
                <div class="step-num">4</div>
                <div class="step-title">Protect</div>
                <div class="step-desc">Guardians alerted<br>in seconds</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Trust banner
    st.markdown(
        """
        <div class="trust-banner">
            <p>Built with enterprise-grade security from day one.
            Your family's financial data is encrypted at every layer.</p>
            <div class="shield-row">
                <span class="shield-badge">&#x1F512; Bcrypt Encryption</span>
                <span class="shield-badge">&#x1F510; JWT Authentication</span>
                <span class="shield-badge">&#x1F6E1;&#xFE0F; SOC-2 Ready</span>
                <span class="shield-badge">&#x2705; HIPAA Aligned</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _, center, _ = st.columns([1, 2, 1])
    with center:
        if st.button("Get Started", use_container_width=True, type="primary"):
            st.session_state["page"] = "auth"
            st.rerun()

        st.markdown(
            "<div style='text-align:center; margin-top:12px;'>"
            "<span style='color:#586069; font-size:0.8rem;'>Already have an account? </span>"
            "</div>",
            unsafe_allow_html=True,
        )
        if st.button("Sign In", use_container_width=True):
            st.session_state["page"] = "auth"
            st.session_state["auth_tab"] = "Sign In"
            st.rerun()


# ╔═════════════════════════════════════════════════════════════════════════╗
# ║  PAGE 2 — AUTH (Login / Register)                                       ║
# ╚═════════════════════════════════════════════════════════════════════════╝

AUTH_CSS = """
<style>
/* ---- Animated background for auth page ---- */
.auth-bg {
    position: fixed; top: 0; left: 0; width: 100%; height: 100%;
    pointer-events: none; z-index: 0; overflow: hidden;
}
.auth-bg .ring {
    position: absolute; border-radius: 50%;
    border: 1px solid rgba(79,195,247,0.08);
    animation: ring-expand 8s ease-in-out infinite;
}
.auth-bg .ring-1 {
    width: 400px; height: 400px; top: 50%; left: 50%;
    transform: translate(-50%, -50%);
    animation-duration: 8s;
}
.auth-bg .ring-2 {
    width: 600px; height: 600px; top: 50%; left: 50%;
    transform: translate(-50%, -50%);
    animation-duration: 10s; animation-delay: -2s;
}
.auth-bg .ring-3 {
    width: 800px; height: 800px; top: 50%; left: 50%;
    transform: translate(-50%, -50%);
    animation-duration: 12s; animation-delay: -4s;
}
@keyframes ring-expand {
    0%, 100% { opacity: 0.06; transform: translate(-50%, -50%) scale(1); }
    50%      { opacity: 0.15; transform: translate(-50%, -50%) scale(1.08); }
}

/* Floating particles */
.auth-bg .particle {
    position: absolute; width: 3px; height: 3px;
    border-radius: 50%; background: #4FC3F7;
    animation: particle-drift linear infinite;
}
.auth-bg .p1 { left: 15%; top: 20%; animation-duration: 12s; opacity: 0.3; }
.auth-bg .p2 { left: 80%; top: 30%; animation-duration: 15s; animation-delay: -3s; opacity: 0.2; background: #00E676; }
.auth-bg .p3 { left: 25%; top: 70%; animation-duration: 10s; animation-delay: -5s; opacity: 0.25; }
.auth-bg .p4 { left: 70%; top: 75%; animation-duration: 18s; animation-delay: -7s; opacity: 0.15; background: #FFD600; }
.auth-bg .p5 { left: 50%; top: 10%; animation-duration: 14s; animation-delay: -2s; opacity: 0.2; background: #00E676; }
.auth-bg .p6 { left: 90%; top: 50%; animation-duration: 11s; animation-delay: -6s; opacity: 0.25; }
@keyframes particle-drift {
    0%   { transform: translateY(0) translateX(0); opacity: 0; }
    10%  { opacity: 0.3; }
    90%  { opacity: 0.3; }
    100% { transform: translateY(-120px) translateX(30px); opacity: 0; }
}

/* Scanning line */
.auth-scanline {
    position: fixed; top: 0; left: 0; width: 100%; height: 2px;
    background: linear-gradient(90deg, transparent 0%, #4FC3F7 50%, transparent 100%);
    opacity: 0.15; z-index: 0; pointer-events: none;
    animation: scanline-move 4s ease-in-out infinite;
}
@keyframes scanline-move {
    0%   { top: 0%; }
    50%  { top: 100%; }
    100% { top: 0%; }
}

/* ---- Auth header ---- */
.auth-header {
    text-align: center; padding: 50px 0 20px 0;
    position: relative; z-index: 1;
    animation: auth-header-enter 0.8s ease-out;
}
@keyframes auth-header-enter {
    from { opacity: 0; transform: translateY(-20px); }
    to   { opacity: 1; transform: translateY(0); }
}
.auth-header .logo {
    font-size: 3.5rem; margin-bottom: 12px;
    animation: auth-logo-glow 3s ease-in-out infinite;
    filter: drop-shadow(0 0 30px rgba(79,195,247,0.4));
}
@keyframes auth-logo-glow {
    0%, 100% { filter: drop-shadow(0 0 20px rgba(79,195,247,0.3)); }
    50%      { filter: drop-shadow(0 0 50px rgba(0,230,118,0.4)); }
}
.auth-header h2 {
    color: #ECEFF1; font-size: 1.7rem; font-weight: 800;
    margin: 0 0 4px 0; letter-spacing: -0.5px;
}
.auth-header .auth-subtitle {
    color: #8B949E; font-size: 0.9rem; margin-bottom: 8px;
}
.auth-header .auth-divider {
    width: 60px; height: 2px; margin: 16px auto 0 auto;
    background: linear-gradient(90deg, #4FC3F7, #00E676);
    border-radius: 2px;
    animation: auth-divider-grow 1s ease-out 0.5s both;
}
@keyframes auth-divider-grow {
    from { width: 0; opacity: 0; }
    to   { width: 60px; opacity: 1; }
}

/* ---- Form container ---- */
.auth-form-wrapper {
    position: relative; z-index: 1;
    animation: auth-form-enter 0.8s ease-out 0.3s both;
}
@keyframes auth-form-enter {
    from { opacity: 0; transform: translateY(20px) scale(0.98); }
    to   { opacity: 1; transform: translateY(0) scale(1); }
}

/* ---- Demo credentials card ---- */
.demo-creds {
    background: linear-gradient(135deg, #0D1117 0%, #161B22 100%);
    border: 1px solid #21262D; border-radius: 12px;
    padding: 16px 20px; margin-top: 16px; font-size: 0.78rem;
    color: #8B949E; line-height: 1.7;
    position: relative; overflow: hidden;
    animation: demo-creds-enter 0.6s ease-out 0.8s both;
}
@keyframes demo-creds-enter {
    from { opacity: 0; transform: translateY(10px); }
    to   { opacity: 1; transform: translateY(0); }
}
.demo-creds::before {
    content: ''; position: absolute; top: 0; left: 0;
    width: 100%; height: 2px;
    background: linear-gradient(90deg, #4FC3F7, #00E676, #FFD600);
    background-size: 200% 100%;
    animation: demo-shimmer 3s linear infinite;
}
@keyframes demo-shimmer {
    0%   { background-position: 200% 0; }
    100% { background-position: -200% 0; }
}
.demo-creds strong { color: #4FC3F7; }
.demo-creds code {
    background: rgba(79,195,247,0.1); color: #69F0AE;
    padding: 1px 6px; border-radius: 4px; font-size: 0.75rem;
}

/* ---- Security footer ---- */
.security-footer {
    text-align: center; margin-top: 24px; padding: 16px;
    position: relative; z-index: 1;
    animation: auth-form-enter 0.8s ease-out 1s both;
}
.security-footer .lock-row {
    display: flex; justify-content: center; gap: 24px;
    margin-bottom: 10px;
}
.security-footer .lock-item {
    display: flex; align-items: center; gap: 6px;
    font-size: 0.7rem; color: #586069;
    transition: color 0.3s ease;
}
.security-footer .lock-item:hover { color: #4FC3F7; }
.security-footer .lock-icon {
    font-size: 0.85rem;
    animation: lock-bounce 3s ease-in-out infinite;
}
.security-footer .lock-item:nth-child(2) .lock-icon { animation-delay: -1s; }
.security-footer .lock-item:nth-child(3) .lock-icon { animation-delay: -2s; }
@keyframes lock-bounce {
    0%, 100% { transform: translateY(0); }
    50%      { transform: translateY(-3px); }
}
.security-footer .fine-print {
    font-size: 0.65rem; color: #30363D; margin-top: 8px; line-height: 1.5;
}

/* ---- Back button area ---- */
.back-btn-area {
    position: relative; z-index: 1;
    animation: auth-form-enter 0.6s ease-out 1.2s both;
}
</style>
"""


def render_auth_page() -> None:
    st.markdown(AUTH_CSS, unsafe_allow_html=True)

    # Animated background
    st.markdown(
        """
        <div class="auth-bg">
            <div class="ring ring-1"></div>
            <div class="ring ring-2"></div>
            <div class="ring ring-3"></div>
            <div class="particle p1"></div>
            <div class="particle p2"></div>
            <div class="particle p3"></div>
            <div class="particle p4"></div>
            <div class="particle p5"></div>
            <div class="particle p6"></div>
        </div>
        <div class="auth-scanline"></div>
        """,
        unsafe_allow_html=True,
    )

    # Header
    st.markdown(
        """
        <div class="auth-header">
            <div class="logo">&#x1F9E0;</div>
            <h2>Neuro-Finance Guardian</h2>
            <div class="auth-subtitle">Protect the ones who protected you</div>
            <div class="auth-divider"></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _, center, _ = st.columns([1, 1.5, 1])
    with center:
        st.markdown('<div class="auth-form-wrapper">', unsafe_allow_html=True)

        tab_signin, tab_register = st.tabs(["Sign In", "Create Account"])

        with tab_signin:
            with st.form("login_form"):
                email = st.text_input("Email", placeholder="you@example.com")
                password = st.text_input("Password", type="password", placeholder="Enter your password")
                submitted = st.form_submit_button("Sign In", use_container_width=True, type="primary")

                if submitted:
                    if not email or not password:
                        st.error("Please fill in all fields.")
                    else:
                        result = api_post(API["login"], {"email": email, "password": password})
                        if result and "error" not in result:
                            st.session_state["authenticated"] = True
                            st.session_state["token"] = result["token"]
                            st.session_state["user_name"] = result["full_name"]
                            st.session_state["user_email"] = result["email"]
                            st.session_state["user_role"] = result["role"]
                            st.session_state["page"] = "dashboard"
                            st.rerun()
                        else:
                            st.error(result.get("error", "Invalid credentials") if result else "Login failed")

            st.markdown(
                '<div class="demo-creds">'
                "<strong>Demo Accounts</strong><br>"
                "&#x1F464; Guardian: <code>sarah@guardian.demo</code> / <code>demo1234</code><br>"
                "&#x1F6E1;&#xFE0F; Admin: <code>admin@guardian.demo</code> / <code>admin1234</code>"
                "</div>",
                unsafe_allow_html=True,
            )

        with tab_register:
            with st.form("register_form"):
                reg_name = st.text_input("Full Name", placeholder="Jane Doe")
                reg_email = st.text_input("Email", placeholder="you@example.com", key="reg_email")
                reg_password = st.text_input(
                    "Password", type="password", placeholder="Min. 6 characters", key="reg_pass"
                )
                reg_confirm = st.text_input(
                    "Confirm Password", type="password", placeholder="Re-enter password", key="reg_confirm"
                )
                reg_submitted = st.form_submit_button(
                    "Create Account", use_container_width=True, type="primary"
                )

                if reg_submitted:
                    if not reg_name or not reg_email or not reg_password:
                        st.error("Please fill in all fields.")
                    elif len(reg_password) < 6:
                        st.error("Password must be at least 6 characters.")
                    elif reg_password != reg_confirm:
                        st.error("Passwords do not match.")
                    else:
                        result = api_post(
                            API["register"],
                            {"email": reg_email, "password": reg_password, "full_name": reg_name},
                        )
                        if result and "error" not in result:
                            st.session_state["authenticated"] = True
                            st.session_state["token"] = result["token"]
                            st.session_state["user_name"] = result["full_name"]
                            st.session_state["user_email"] = result["email"]
                            st.session_state["user_role"] = result["role"]
                            st.session_state["page"] = "dashboard"
                            st.rerun()
                        else:
                            st.error(result.get("error", "Registration failed") if result else "Registration failed")

        st.markdown('</div>', unsafe_allow_html=True)

        # Security footer
        st.markdown(
            """
            <div class="security-footer">
                <div class="lock-row">
                    <div class="lock-item">
                        <span class="lock-icon">&#x1F512;</span>
                        <span>Bcrypt Encrypted</span>
                    </div>
                    <div class="lock-item">
                        <span class="lock-icon">&#x1F510;</span>
                        <span>JWT Tokens</span>
                    </div>
                    <div class="lock-item">
                        <span class="lock-icon">&#x1F6E1;&#xFE0F;</span>
                        <span>End-to-End Secure</span>
                    </div>
                </div>
                <div class="fine-print">
                    Passwords are hashed with bcrypt (cost factor 12) and never stored in plaintext.<br>
                    Sessions are secured with signed, time-limited JWT tokens.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<div class="back-btn-area">', unsafe_allow_html=True)
        if st.button("Back to Home", use_container_width=True):
            st.session_state["page"] = "landing"
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)


# ╔═════════════════════════════════════════════════════════════════════════╗
# ║  PAGE 3 — DASHBOARD                                                    ║
# ╚═════════════════════════════════════════════════════════════════════════╝

def build_risk_gauge(score: int, label: str) -> go.Figure:
    if score >= 80:
        bar_color = "#FF1744"
    elif score >= 55:
        bar_color = "#FF9100"
    elif score >= 30:
        bar_color = "#FFD600"
    else:
        bar_color = "#00E676"

    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        number={"suffix": "", "font": {"size": 48, "color": "white"}},
        title={"text": label, "font": {"size": 14, "color": "#90A4AE"}},
        gauge={
            "axis": {"range": [0, 100], "tickwidth": 0, "tickcolor": "rgba(0,0,0,0)"},
            "bar": {"color": bar_color, "thickness": 0.75},
            "bgcolor": "#263238",
            "borderwidth": 0,
            "steps": [
                {"range": [0, 25], "color": "#1B5E20"},
                {"range": [25, 50], "color": "#33691E"},
                {"range": [50, 75], "color": "#E65100"},
                {"range": [75, 100], "color": "#B71C1C"},
            ],
            "threshold": {
                "line": {"color": "white", "width": 3},
                "thickness": 0.8,
                "value": score,
            },
        },
    ))
    fig.update_layout(
        height=220,
        margin=dict(l=30, r=30, t=40, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": "white"},
    )
    return fig


def build_spending_timeline(transactions: list[dict]) -> go.Figure:
    df = pd.DataFrame(transactions)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp")

    fig = go.Figure()

    normal = df[df["risk_level"] == "NONE"]
    if not normal.empty:
        fig.add_trace(go.Scatter(
            x=normal["timestamp"], y=normal["amount"],
            mode="markers+lines", name="Normal",
            marker=dict(size=8, color="#4FC3F7", opacity=0.7),
            line=dict(color="#4FC3F7", width=1, dash="dot"),
            hovertemplate="<b>%{customdata[0]}</b><br>$%{y:,.2f}<br>%{x}<extra></extra>",
            customdata=normal[["merchant"]].values,
        ))

    flagged = df[df["risk_level"] != "NONE"]
    if not flagged.empty:
        colors = [RISK_COLORS.get(r, "#FF1744") for r in flagged["risk_level"]]
        fig.add_trace(go.Scatter(
            x=flagged["timestamp"], y=flagged["amount"],
            mode="markers", name="Flagged",
            marker=dict(size=18, color=colors, symbol="x", line=dict(width=2, color="white")),
            hovertemplate="<b>%{customdata[0]}</b><br>$%{y:,.2f}<br>Risk: %{customdata[1]}<extra></extra>",
            customdata=flagged[["merchant", "risk_level"]].values,
        ))

    fig.update_layout(
        title=dict(text="Spending Pattern Timeline", font=dict(size=16, color="#ECEFF1")),
        xaxis=dict(title="", gridcolor="#37474F", zerolinecolor="#37474F", color="#90A4AE"),
        yaxis=dict(title="Amount ($)", gridcolor="#37474F", zerolinecolor="#37474F", color="#90A4AE", tickprefix="$"),
        height=340, margin=dict(l=60, r=20, t=50, b=40),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#0D1117",
        legend=dict(font=dict(color="#ECEFF1"), bgcolor="rgba(0,0,0,0)"),
        hovermode="closest",
    )
    return fig


def build_category_breakdown(transactions: list[dict]) -> go.Figure:
    df = pd.DataFrame(transactions)
    by_cat = df.groupby("category")["amount"].sum().sort_values(ascending=False)
    colors = ["#4FC3F7", "#81C784", "#FFB74D", "#E57373", "#BA68C8",
              "#4DD0E1", "#AED581", "#FF8A65", "#F06292", "#90A4AE", "#FFF176"]

    fig = go.Figure(go.Pie(
        labels=by_cat.index, values=by_cat.values, hole=0.55,
        marker=dict(colors=colors[:len(by_cat)], line=dict(color="#0D1117", width=2)),
        textinfo="label+percent",
        textfont=dict(size=11, color="white"),
        hovertemplate="<b>%{label}</b><br>$%{value:,.2f}<br>%{percent}<extra></extra>",
    ))
    fig.update_layout(
        title=dict(text="Spending Breakdown", font=dict(size=16, color="#ECEFF1")),
        height=340, margin=dict(l=20, r=20, t=50, b=20),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(font=dict(color="#ECEFF1", size=10), bgcolor="rgba(0,0,0,0)"),
        showlegend=True,
    )
    return fig


def render_dashboard() -> None:
    user_name = st.session_state.get("user_name", "User")

    # ---- Sidebar -----------------------------------------------------------
    with st.sidebar:
        st.markdown(
            "<div style='text-align:center; padding: 10px 0 0 0;'>"
            "<span style='font-size:2.2rem;'>&#x1F9E0;</span><br>"
            "<span style='font-size:1.1rem; font-weight:700; letter-spacing:1px; color:#ECEFF1;'>"
            "NEURO-FINANCE<br>GUARDIAN</span>"
            "<p style='font-size:0.7rem; color:#586069; margin-top:4px;'>v0.1.0</p>"
            "</div>",
            unsafe_allow_html=True,
        )
        st.divider()

        # User badge
        role = st.session_state.get("user_role", "guardian")
        role_color = "#FF6B6B" if role == "admin" else "#4FC3F7"
        st.markdown(
            f"<div style='background:#21262D; padding:12px; border-radius:10px; text-align:center;'>"
            f"<div style='font-size:0.65rem; color:#586069; text-transform:uppercase; "
            f"letter-spacing:2px; margin-bottom:4px;'>Logged in as</div>"
            f"<div style='font-size:0.95rem; font-weight:600; color:#ECEFF1;'>{user_name}</div>"
            f"<span style='display:inline-block; margin-top:4px; padding:2px 10px; "
            f"border-radius:12px; font-size:0.65rem; font-weight:600; letter-spacing:1px; "
            f"background:{role_color}22; color:{role_color}; border:1px solid {role_color}44;'>"
            f"{role.upper()}</span>"
            f"</div>",
            unsafe_allow_html=True,
        )
        st.markdown("")

        profile = api_get(API["profile"])
        if profile:
            st.markdown(
                f"<div style='background:#21262D; padding:14px; border-radius:10px; text-align:center;'>"
                f"<div style='font-size:0.65rem; color:#586069; text-transform:uppercase; "
                f"letter-spacing:2px; margin-bottom:6px;'>Protected Account</div>"
                f"<div style='font-size:1rem; font-weight:600; color:#ECEFF1;'>{profile['name']}</div>"
                f"<div style='font-size:0.8rem; color:#8B949E;'>Age {profile['age']} &middot; "
                f"Acct ••{profile['account_suffix']}</div>"
                f"</div>",
                unsafe_allow_html=True,
            )
            st.markdown("")

        st.divider()
        st.markdown(
            "<div style='font-size:0.7rem; color:#E94560; font-weight:700; "
            "text-transform:uppercase; letter-spacing:3px; margin-bottom:12px;'>"
            "&#9888;&#65039; Attack Simulation</div>",
            unsafe_allow_html=True,
        )

        scenario_key = st.selectbox(
            "Choose scenario",
            options=list(SCENARIO_LABELS.keys()),
            format_func=lambda k: SCENARIO_LABELS[k],
            label_visibility="collapsed",
        )

        story = SCENARIO_STORIES.get(scenario_key, "")
        st.markdown(
            f"<div style='font-size:0.78rem; color:#8B949E; line-height:1.5; "
            f"padding:10px; background:#21262D; border-radius:8px; margin-bottom:12px;'>"
            f"&#x1F4D6; {story}</div>",
            unsafe_allow_html=True,
        )

        if st.button("LAUNCH ATTACK", use_container_width=True, type="primary"):
            result = api_post(f"{API['simulate']}/{scenario_key}")
            if result and "error" not in result:
                st.session_state["last_attack"] = result
                st.session_state["attack_scenario"] = scenario_key
                st.session_state["show_animation"] = True
                st.rerun()

        st.markdown("")
        if st.button("Reset to Safe State", use_container_width=True):
            api_post(API["reset"])
            st.session_state.pop("last_attack", None)
            st.session_state.pop("attack_scenario", None)
            st.session_state.pop("show_animation", None)
            st.rerun()

        st.divider()
        if st.button("Sign Out", use_container_width=True):
            for key in ["authenticated", "token", "user_name", "user_email", "user_role",
                        "page", "last_attack", "attack_scenario", "show_animation"]:
                st.session_state.pop(key, None)
            st.rerun()

        health = api_get(API["health"], stop_on_fail=False)
        if health:
            st.markdown(
                "<div style='text-align:center; font-size:0.7rem; color:#586069;'>"
                "&#x1F7E2; API Connected</div>",
                unsafe_allow_html=True,
            )

    # ---- Main area ---------------------------------------------------------

    # Dashboard background
    st.markdown(
        '<div class="dash-bg"><div class="d-orb d-orb-1"></div><div class="d-orb d-orb-2"></div></div>'
        '<div class="dash-grid"></div>',
        unsafe_allow_html=True,
    )

    summary = api_get(API["dashboard"])
    if not summary:
        st.warning("Could not load dashboard data.")
        return
    transactions = api_get(API["transactions"]) or []
    is_alert = summary["alert_active"]

    # -- Scanning animation --
    if st.session_state.get("show_animation") and is_alert:
        st.session_state.pop("show_animation", None)
        placeholder = st.empty()
        scan_messages = [
            ("Incoming transaction detected...", "#4FC3F7", "&#x1F4E1;"),
            ("Running statistical outlier analysis (Z-score)...", "#4FC3F7", "&#x1F4CA;"),
            ("Scanning merchant name against threat keyword database...", "#FFD600", "&#x1F50D;"),
            ("Cross-referencing spending baseline (30-day history)...", "#FFD600", "&#x1F9E0;"),
            ("ANOMALY DETECTED \u2014 Escalating to threat assessment...", "#FF1744", "&#x1F6A8;"),
        ]
        for i, (msg, color, icon) in enumerate(scan_messages):
            pct = (i + 1) * 20
            placeholder.markdown(
                f"<div style='background:#0D1117; border:1px solid {color}; border-radius:12px; "
                f"padding:18px 24px; font-family:monospace; color:{color}; font-size:0.9rem; "
                f"box-shadow: 0 0 30px {color}33; position:relative; overflow:hidden;'>"
                f"<div style='position:absolute; bottom:0; left:0; height:2px; "
                f"background:{color}; width:{pct}%; transition:width 0.5s ease;'></div>"
                f"{icon} <strong>[SCAN {i+1}/5]</strong> {msg}</div>",
                unsafe_allow_html=True,
            )
            time.sleep(0.55)
        time.sleep(0.3)
        placeholder.empty()

    # -- Status banner --
    if is_alert:
        alert = summary.get("latest_alert")
        risk = alert["risk_level"] if alert else "HIGH"
        st.markdown(
            f'<div class="alert-banner">'
            f'<span class="live-dot alert"></span>'
            f'&#x1F6A8; THREAT DETECTED &mdash; Risk Level: {risk} &#x1F6A8;'
            f'</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<div class="safe-banner">'
            '<span class="live-dot"></span>'
            '&#x2714; All Clear &mdash; No Anomalies Detected'
            '</div>',
            unsafe_allow_html=True,
        )

    # -- Gauge + metrics --
    gauge_col, m1, m2, m3, m4 = st.columns([1.8, 1, 1, 1, 1])
    flagged = summary["flagged_transactions"]
    risk_score = min(100, flagged * 30) if is_alert else max(0, flagged * 5)

    with gauge_col:
        fig = build_risk_gauge(risk_score, "COGNITIVE RISK INDEX")
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    m1.metric("Transactions", summary["total_transactions"])
    m2.metric("Flagged", flagged, delta=str(flagged) if flagged else None, delta_color="inverse")
    m3.metric("30-Day Spend", f"${summary['total_spend']:,.2f}")
    m4.metric("Avg Txn", f"${summary['average_transaction']:,.2f}")

    # -- Scenario story --
    if is_alert and st.session_state.get("attack_scenario"):
        scenario_key = st.session_state["attack_scenario"]
        story = SCENARIO_STORIES.get(scenario_key, "")
        if story:
            st.markdown(
                f'<div class="story-card">'
                f'<div class="label">&#x1F4D6; What Happened</div>'
                f'<div class="text">{story}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    # -- AI analysis + SMS --
    if is_alert and summary.get("latest_alert"):
        alert = summary["latest_alert"]
        txn = alert["transaction"]
        risk = alert["risk_level"]

        analysis_col, sms_col = st.columns([3, 2])

        with analysis_col:
            st.markdown('<div class="section-header">AI Threat Analysis</div>', unsafe_allow_html=True)

            explanation_lines = alert["explanation"].split("\n")
            explanation_html = ""
            for line in explanation_lines:
                line = line.strip()
                if not line:
                    continue
                if line.startswith("**") and ":**" in line:
                    key, _, val = line.partition(":**")
                    key = key.replace("**", "")
                    val = val.replace("**", "").strip()
                    explanation_html += (
                        f"<div style='margin-bottom:6px;'>"
                        f"<span style='color:#8B949E; font-size:0.8rem;'>{key}:</span> "
                        f"<span style='color:#ECEFF1; font-weight:500;'>{val}</span></div>"
                    )
                elif line.startswith("**Recommendation"):
                    rec_text = line.replace("**Recommendation:**", "").replace("**", "").strip()
                    explanation_html += f'<div class="recommendation">&#x26A0;&#xFE0F; {rec_text}</div>'
                else:
                    cleaned = line.replace("**", "")
                    explanation_html += f"<div class='explanation'>{cleaned}</div>"

            st.markdown(
                f'<div class="ai-analysis-card">'
                f'<h4>Neuro-Finance Guardian AI</h4>'
                f'<span class="risk-badge risk-{risk}">{risk}</span>'
                f'<div style="margin-top:12px;">'
                f'<div style="color:#ECEFF1; font-weight:600; font-size:1.05rem; margin-bottom:4px;">'
                f'{txn["merchant"]}</div>'
                f'<div style="color:#8B949E; font-size:0.85rem; margin-bottom:16px;">'
                f'${txn["amount"]:,.2f} &middot; {txn["category"]}</div>'
                f'{explanation_html}'
                f'</div></div>',
                unsafe_allow_html=True,
            )

        with sms_col:
            st.markdown('<div class="section-header">Guardian Notification</div>', unsafe_allow_html=True)
            notifs = summary.get("recent_notifications", [])
            if notifs:
                latest = notifs[-1]
                recipient = latest["recipient"]
                st.markdown(
                    f'<div class="sms-box">'
                    f'<strong style="color:#69F0AE;">TO:</strong> '
                    f'{recipient["name"]} ({recipient["phone"]})<br>'
                    f'<span style="color:#4FC3F7; font-size:0.7rem;">{recipient["relation"]}</span>'
                    f'<br><br>'
                    f'{latest["body"].replace(chr(10), "<br>")}'
                    f'</div>',
                    unsafe_allow_html=True,
                )

            st.markdown("")

            all_notifs = api_get(API["notifications"]) or []
            if len(all_notifs) > 1:
                with st.expander(f"All notifications ({len(all_notifs)})"):
                    for idx, n in enumerate(reversed(all_notifs)):
                        delay = min(idx * 0.1, 0.5)
                        st.markdown(
                            f"<div class='notif-card' style='animation-delay:{delay}s;'>"
                            f"<span style='color:#4FC3F7;'>{n['recipient']['name']}</span> "
                            f"<span style='color:#586069;'>({n['recipient']['relation']})</span>"
                            f"<br><span style='color:#8B949E; font-family:monospace; font-size:0.72rem;'>"
                            f"{n['sent_at'][:19].replace('T',' ')}</span>"
                            f"</div>",
                            unsafe_allow_html=True,
                        )

            st.markdown("")
            if profile:
                st.markdown(
                    "<div style='font-size:0.7rem; color:#586069; text-transform:uppercase; "
                    "letter-spacing:2px; margin-bottom:8px;'>Trusted Circle</div>",
                    unsafe_allow_html=True,
                )
                for g in profile.get("trusted_circle", []):
                    icon = "&#x1F534;" if g.get("is_primary") else "&#x1F535;"
                    st.markdown(
                        f"<div class='tc-item'>"
                        f"{icon} <strong>{g['name']}</strong> "
                        f"<span style='color:#586069;'>&middot; {g['relation']}</span></div>",
                        unsafe_allow_html=True,
                    )

    # -- Charts --
    st.markdown("")
    if transactions:
        chart_left, chart_right = st.columns([3, 2])
        with chart_left:
            st.plotly_chart(build_spending_timeline(transactions), use_container_width=True, config={"displayModeBar": False})
        with chart_right:
            st.plotly_chart(build_category_breakdown(transactions), use_container_width=True, config={"displayModeBar": False})

    # -- Transaction table --
    st.markdown('<div class="section-header">Transaction Log</div>', unsafe_allow_html=True)
    if transactions:
        rows = [
            {
                "Time": t["timestamp"][:16].replace("T", " "),
                "Merchant": t["merchant"],
                "Category": t["category"],
                "Amount ($)": t["amount"],
                "Risk": t["risk_level"],
            }
            for t in transactions
        ]
        df = pd.DataFrame(rows)

        def highlight_risk(row):
            risk = row["Risk"]
            if risk == "CRITICAL":
                return ["background-color: #B71C1C; color: #FFCDD2; font-weight: bold"] * len(row)
            elif risk == "HIGH":
                return ["background-color: #E65100; color: #FFE0B2; font-weight: bold"] * len(row)
            elif risk == "MEDIUM":
                return ["background-color: #F9A825; color: #1a1a1a"] * len(row)
            return ["background-color: #161B22; color: #C9D1D9"] * len(row)

        styled = df.style.apply(highlight_risk, axis=1).format({"Amount ($)": "${:,.2f}"})
        st.dataframe(styled, use_container_width=True, height=400)

    st.markdown(
        '<div class="dash-footer">'
        "Neuro-Finance Guardian &middot; Hackathon MVP &middot; All data is synthetic"
        "</div>",
        unsafe_allow_html=True,
    )


# ╔═════════════════════════════════════════════════════════════════════════╗
# ║  ROUTER                                                                ║
# ╚═════════════════════════════════════════════════════════════════════════╝

def main() -> None:
    st.set_page_config(
        page_title="Neuro-Finance Guardian",
        page_icon="\U0001f9e0",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)

    # Route to the correct page
    page = st.session_state.get("page", "landing")

    if page == "dashboard" and st.session_state.get("authenticated"):
        render_dashboard()
    elif page == "auth":
        render_auth_page()
    else:
        render_landing_page()


if __name__ == "__main__":
    main()
