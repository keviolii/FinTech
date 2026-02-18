"""
Neuro-Finance Guardian
AI-powered dashboard protecting vulnerable users from financial exploitation.
Hackathon MVP - Single File Application
"""

import streamlit as st
import pandas as pd
import random
import datetime
import time

# ---------------------------------------------------------------------------
# Synthetic Data Generator
# ---------------------------------------------------------------------------

NORMAL_MERCHANTS = [
    ("Walmart Grocery", "Groceries", (15.00, 120.00)),
    ("Kroger", "Groceries", (20.00, 95.00)),
    ("City Electric Co.", "Utilities", (80.00, 160.00)),
    ("Water & Sewer Dept.", "Utilities", (30.00, 70.00)),
    ("Walgreens Pharmacy", "Healthcare", (10.00, 85.00)),
    ("CVS Pharmacy", "Healthcare", (8.00, 60.00)),
    ("Shell Gas Station", "Transportation", (25.00, 55.00)),
    ("Netflix", "Entertainment", (15.99, 15.99)),
    ("Medicare Supplement", "Insurance", (150.00, 150.00)),
    ("Bob's Diner", "Dining", (8.00, 22.00)),
    ("Public Library Cafe", "Dining", (4.00, 12.00)),
    ("AT&T Wireless", "Utilities", (65.00, 65.00)),
]

SUSPICIOUS_TEMPLATES = [
    {
        "merchant": "Lucky Star Casino",
        "category": "Gambling",
        "amount": 2500.00,
        "reason": "Large cash withdrawal at a gambling establishment. This is a first-time transaction at this merchant and the amount is 20x the account holder's typical discretionary spend. Pattern consistent with coercion or impaired judgment.",
        "risk": "HIGH",
        "keywords": ["Casino", "Gambling"],
    },
    {
        "merchant": "Windows Technical Support Service",
        "category": "Wire Transfer",
        "amount": 4999.00,
        "reason": "Transfer to an entity matching known tech-support scam patterns. The keyword 'Technical Support Service' is a strong fraud indicator. Amount is just below the $5,000 federal reporting threshold — a classic evasion tactic.",
        "risk": "CRITICAL",
        "keywords": ["Technical Support", "Wire Transfer"],
    },
    {
        "merchant": "Bob's Diner",
        "category": "Dining",
        "amount": 18.50,
        "reason": "Duplicate charge detected — identical merchant and near-identical amount appeared 2 hours ago. While low-value, repeated duplicate charges can indicate merchant fraud or card skimming.",
        "risk": "MEDIUM",
        "keywords": ["Duplicate", "Double charge"],
    },
    {
        "merchant": "Gift Cards Unlimited",
        "category": "Retail",
        "amount": 3000.00,
        "reason": "Bulk gift card purchase of $3,000. Gift cards are the #1 payment method demanded by scammers because they are untraceable. This purchase has no precedent in the account holder's history.",
        "risk": "HIGH",
        "keywords": ["Gift Card", "Bulk purchase"],
    },
    {
        "merchant": "International Wire - Unknown Beneficiary",
        "category": "Wire Transfer",
        "amount": 7500.00,
        "reason": "International wire transfer to an unrecognized beneficiary. The account holder has never initiated an international transfer. Combined with recent browsing history flags, this matches a romance-scam payment pattern.",
        "risk": "CRITICAL",
        "keywords": ["International Wire", "Unknown Beneficiary"],
    },
]

TRUSTED_CIRCLE = [
    {"name": "Sarah Johnson", "relation": "Daughter", "phone": "(555) 234-5678", "email": "sarah.j@email.com", "primary": True},
    {"name": "Michael Johnson", "relation": "Son", "phone": "(555) 876-5432", "email": "michael.j@email.com", "primary": False},
    {"name": "Dr. Emily Chen", "relation": "Financial Advisor", "phone": "(555) 111-2222", "email": "echen@advisors.com", "primary": False},
]


def generate_normal_transactions(n: int = 30, days_back: int = 30) -> pd.DataFrame:
    """Generate a DataFrame of realistic normal spending for an elderly user."""
    rows = []
    now = datetime.datetime.now()
    for _ in range(n):
        merchant, category, (lo, hi) = random.choice(NORMAL_MERCHANTS)
        amount = round(random.uniform(lo, hi), 2)
        ts = now - datetime.timedelta(
            days=random.randint(0, days_back),
            hours=random.randint(8, 20),
            minutes=random.randint(0, 59),
        )
        rows.append(
            {
                "timestamp": ts,
                "merchant": merchant,
                "category": category,
                "amount": amount,
                "risk_flag": "NONE",
                "analysis": "",
            }
        )
    df = pd.DataFrame(rows)
    df.sort_values("timestamp", ascending=False, inplace=True)
    df.reset_index(drop=True, inplace=True)
    return df


def inject_suspicious(df: pd.DataFrame, template: dict | None = None) -> tuple[pd.DataFrame, dict]:
    """Inject a suspicious transaction into the DataFrame. Returns updated df and the injected record."""
    if template is None:
        template = random.choice(SUSPICIOUS_TEMPLATES)

    now = datetime.datetime.now()
    record = {
        "timestamp": now,
        "merchant": template["merchant"],
        "category": template["category"],
        "amount": template["amount"],
        "risk_flag": template["risk"],
        "analysis": template["reason"],
    }
    new_row = pd.DataFrame([record])
    df = pd.concat([new_row, df], ignore_index=True)
    return df, {**record, "keywords": template.get("keywords", [])}


# ---------------------------------------------------------------------------
# Mock LLM Analysis
# ---------------------------------------------------------------------------

def mock_llm_analysis(record: dict) -> str:
    """Simulate an LLM-generated explanation for a flagged transaction."""
    keywords = ", ".join(f"'{k}'" for k in record.get("keywords", []))
    return (
        f"**Neuro-Finance Guardian AI — Threat Assessment**\n\n"
        f"**Transaction:** {record['merchant']} — ${record['amount']:,.2f}\n\n"
        f"**Risk Level:** {record['risk_flag']}\n\n"
        f"**Flagged Keywords:** {keywords}\n\n"
        f"---\n\n"
        f"**Analysis:**\n{record['analysis']}\n\n"
        f"**Recommendation:** Immediately notify the Trusted Circle and consider a "
        f"temporary hold on outgoing transfers above $200 until the primary guardian "
        f"confirms this transaction is intentional."
    )


# ---------------------------------------------------------------------------
# Streamlit App
# ---------------------------------------------------------------------------

def main():
    st.set_page_config(page_title="Neuro-Finance Guardian", page_icon="🛡️", layout="wide")

    # -- Custom CSS --
    st.markdown(
        """
        <style>
        .safe-banner {
            background: linear-gradient(90deg, #1b7a3d, #2ecc71);
            color: white; padding: 18px; border-radius: 12px;
            text-align: center; font-size: 1.6rem; font-weight: 700;
            margin-bottom: 1rem;
        }
        .alert-banner {
            background: linear-gradient(90deg, #c0392b, #e74c3c);
            color: white; padding: 18px; border-radius: 12px;
            text-align: center; font-size: 1.6rem; font-weight: 700;
            margin-bottom: 1rem; animation: pulse 1s infinite alternate;
        }
        @keyframes pulse { from {opacity: 1;} to {opacity: 0.85;} }
        .sms-box {
            background: #1a1a2e; color: #00ff88; padding: 20px;
            border-radius: 12px; font-family: 'Courier New', monospace;
            border: 1px solid #00ff88; margin-top: 0.5rem;
        }
        .guardian-card {
            background: #f8f9fa; padding: 14px; border-radius: 10px;
            border-left: 4px solid #3498db; margin-bottom: 10px;
        }
        .guardian-card.primary {
            border-left-color: #e74c3c;
        }
        .metric-card {
            background: #f0f2f6; padding: 14px; border-radius: 10px;
            text-align: center;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    # -- Session state init --
    if "transactions" not in st.session_state:
        st.session_state.transactions = generate_normal_transactions(30)
    if "alert_active" not in st.session_state:
        st.session_state.alert_active = False
    if "last_threat" not in st.session_state:
        st.session_state.last_threat = None
    if "alert_log" not in st.session_state:
        st.session_state.alert_log = []
    if "sms_log" not in st.session_state:
        st.session_state.sms_log = []

    # ---- Sidebar ----
    with st.sidebar:
        st.image("https://img.icons8.com/fluency/96/shield.png", width=64)
        st.title("Guardian Control")
        st.divider()

        st.subheader("Simulate Attack")
        attack_type = st.selectbox(
            "Choose scenario",
            [t["merchant"] for t in SUSPICIOUS_TEMPLATES],
            format_func=lambda x: x,
        )

        if st.button("🚨 Simulate Attack", use_container_width=True, type="primary"):
            template = next(t for t in SUSPICIOUS_TEMPLATES if t["merchant"] == attack_type)
            st.session_state.transactions, threat = inject_suspicious(
                st.session_state.transactions, template
            )
            st.session_state.alert_active = True
            st.session_state.last_threat = threat

            # Build SMS
            primary = next(g for g in TRUSTED_CIRCLE if g["primary"])
            sms = (
                f"[NEURO-FINANCE GUARDIAN ALERT]\n"
                f"Time: {threat['timestamp']:%Y-%m-%d %H:%M}\n"
                f"Risk: {threat['risk_flag']}\n"
                f"Txn:  {threat['merchant']} — ${threat['amount']:,.2f}\n"
                f"Action required. Log in to review."
            )
            st.session_state.sms_log.append({"to": primary, "body": sms, "time": datetime.datetime.now()})
            st.session_state.alert_log.append(threat)
            st.rerun()

        st.divider()
        if st.button("Reset to Safe State", use_container_width=True):
            st.session_state.transactions = generate_normal_transactions(30)
            st.session_state.alert_active = False
            st.session_state.last_threat = None
            st.session_state.alert_log = []
            st.session_state.sms_log = []
            st.rerun()

        st.divider()
        st.caption("Account Holder")
        st.markdown("**Margaret Thompson**, age 78  \nAccount ending ••4821")

    # ---- Main Area ----
    st.title("🛡️ Neuro-Finance Guardian")
    st.caption("Real-time cognitive-financial protection for vulnerable adults")

    # -- Status Banner --
    if st.session_state.alert_active:
        st.markdown('<div class="alert-banner">⚠️ ALERT — Suspicious Activity Detected</div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="safe-banner">✅ ALL CLEAR — No Anomalies Detected</div>', unsafe_allow_html=True)

    # -- Top Metrics --
    df = st.session_state.transactions
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Transactions", len(df))
    flagged = len(df[df["risk_flag"] != "NONE"])
    col2.metric("Flagged", flagged, delta=f"{flagged}" if flagged else None, delta_color="inverse")
    col3.metric("30-Day Spend", f"${df['amount'].sum():,.2f}")
    col4.metric("Avg Transaction", f"${df['amount'].mean():,.2f}")

    # -- Live Analysis (only when alert) --
    if st.session_state.alert_active and st.session_state.last_threat:
        st.divider()
        analysis_col, sms_col = st.columns([3, 2])

        with analysis_col:
            st.subheader("Live AI Analysis")
            threat = st.session_state.last_threat
            with st.container(border=True):
                # Simulate streaming
                analysis_text = mock_llm_analysis(threat)
                st.markdown(analysis_text)

        with sms_col:
            st.subheader("SMS Notification Sent")
            if st.session_state.sms_log:
                latest_sms = st.session_state.sms_log[-1]
                st.markdown(
                    f'<div class="sms-box">'
                    f'<strong>TO:</strong> {latest_sms["to"]["name"]} ({latest_sms["to"]["phone"]})<br><br>'
                    f'{latest_sms["body"].replace(chr(10), "<br>")}'
                    f"</div>",
                    unsafe_allow_html=True,
                )
            st.markdown("")
            with st.expander("Full notification log"):
                for i, sms in enumerate(reversed(st.session_state.sms_log)):
                    st.text(f"--- Alert #{len(st.session_state.sms_log) - i} ---")
                    st.text(sms["body"])

    # -- Transaction Table --
    st.divider()
    tab_txns, tab_circle = st.tabs(["📊 Recent Transactions", "👥 Trusted Circle"])

    with tab_txns:
        display_df = df[["timestamp", "merchant", "category", "amount", "risk_flag"]].copy()
        display_df["timestamp"] = display_df["timestamp"].dt.strftime("%Y-%m-%d %H:%M")
        display_df.columns = ["Time", "Merchant", "Category", "Amount ($)", "Risk"]

        def highlight_risk(row):
            if row["Risk"] == "CRITICAL":
                return ["background-color: #ff4d4d; color: white; font-weight: bold"] * len(row)
            elif row["Risk"] == "HIGH":
                return ["background-color: #ff9966; font-weight: bold"] * len(row)
            elif row["Risk"] == "MEDIUM":
                return ["background-color: #ffdd57"] * len(row)
            return [""] * len(row)

        styled = display_df.style.apply(highlight_risk, axis=1).format({"Amount ($)": "${:,.2f}"})
        st.dataframe(styled, use_container_width=True, height=460)

    with tab_circle:
        st.markdown("People who will be notified when an anomaly is detected:")
        for g in TRUSTED_CIRCLE:
            primary_cls = " primary" if g["primary"] else ""
            badge = " — <strong>Primary Guardian</strong>" if g["primary"] else ""
            st.markdown(
                f'<div class="guardian-card{primary_cls}">'
                f'<strong>{g["name"]}</strong>{badge}<br>'
                f'Relation: {g["relation"]}<br>'
                f'📱 {g["phone"]} &nbsp;|&nbsp; ✉️ {g["email"]}'
                f"</div>",
                unsafe_allow_html=True,
            )

    # -- Footer --
    st.divider()
    st.caption("Neuro-Finance Guardian v0.1 — Hackathon MVP | Data is synthetic and for demonstration only.")


if __name__ == "__main__":
    main()
