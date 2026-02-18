"""Core detection and notification services.

Classes:
    AnomalyDetector  — statistical + keyword-based transaction scoring.
    GuardianNotifier — builds and "sends" SMS/email alerts to the Trusted Circle.
"""

from __future__ import annotations

import uuid
from datetime import datetime

import numpy as np

from backend.models import (
    Alert,
    AttackScenario,
    RiskLevel,
    SMSNotification,
    Transaction,
    TransactionCategory,
    TrustedContact,
    UserProfile,
)


# ---------------------------------------------------------------------------
# Keyword risk taxonomy
# ---------------------------------------------------------------------------

_HIGH_RISK_KEYWORDS: dict[str, float] = {
    "casino": 0.9,
    "gambling": 0.9,
    "slot": 0.8,
    "lottery": 0.7,
    "technical support": 0.95,
    "tech support": 0.95,
    "gift card": 0.85,
    "wire transfer": 0.7,
    "international wire": 0.9,
    "unknown beneficiary": 0.95,
    "support service": 0.9,
    "sweepstakes": 0.85,
    "prize": 0.75,
    "inheritance": 0.8,
    "romance": 0.7,
}

_SUSPICIOUS_CATEGORIES: set[TransactionCategory] = {
    TransactionCategory.GAMBLING,
    TransactionCategory.WIRE_TRANSFER,
}

# ---------------------------------------------------------------------------
# Attack-scenario templates
# ---------------------------------------------------------------------------

ATTACK_TEMPLATES: dict[AttackScenario, dict] = {
    AttackScenario.COERCED_TRANSFER: {
        "merchant": "Windows Technical Support Service",
        "category": TransactionCategory.WIRE_TRANSFER,
        "amount": 4999.00,
        "keywords": ["Technical Support", "Wire Transfer"],
        "explanation": (
            "Transfer to an entity matching known tech-support scam patterns. "
            "The keyword 'Technical Support Service' is a strong fraud indicator. "
            "Amount of $4,999 sits just below the $5,000 federal reporting "
            "threshold — a classic evasion tactic used by scammers to avoid "
            "triggering automatic bank reviews."
        ),
    },
    AttackScenario.CASINO_WITHDRAWAL: {
        "merchant": "Lucky Star Casino",
        "category": TransactionCategory.GAMBLING,
        "amount": 2500.00,
        "keywords": ["Casino", "Gambling"],
        "explanation": (
            "Large cash withdrawal at a gambling establishment. This is a "
            "first-time transaction at this merchant and the amount is 20x "
            "the account holder's typical discretionary spend. Pattern is "
            "consistent with coercion or impaired judgment."
        ),
    },
    AttackScenario.GIFT_CARD_SCAM: {
        "merchant": "Gift Cards Unlimited",
        "category": TransactionCategory.RETAIL,
        "amount": 3000.00,
        "keywords": ["Gift Card", "Bulk purchase"],
        "explanation": (
            "Bulk gift card purchase of $3,000. Gift cards are the #1 payment "
            "method demanded by scammers because they are untraceable. This "
            "purchase has no precedent in the account holder's history and "
            "exceeds normal retail spending by 15x."
        ),
    },
    AttackScenario.ROMANCE_SCAM: {
        "merchant": "International Wire — Unknown Beneficiary",
        "category": TransactionCategory.WIRE_TRANSFER,
        "amount": 7500.00,
        "keywords": ["International Wire", "Unknown Beneficiary"],
        "explanation": (
            "International wire transfer to an unrecognized beneficiary. The "
            "account holder has never initiated an international transfer. "
            "Combined with recent communication pattern flags, this matches "
            "a romance-scam payment pattern with high confidence."
        ),
    },
    AttackScenario.DUPLICATE_CHARGE: {
        "merchant": "Bob's Diner",
        "category": TransactionCategory.DINING,
        "amount": 18.50,
        "keywords": ["Duplicate", "Double charge"],
        "explanation": (
            "Duplicate charge detected — identical merchant and near-identical "
            "amount appeared within the last 2 hours. While low-value, repeated "
            "duplicate charges can indicate merchant fraud or card skimming."
        ),
    },
}


# ---------------------------------------------------------------------------
# AnomalyDetector
# ---------------------------------------------------------------------------

class AnomalyDetector:
    """Scores transactions using Z-score outlier detection and keyword matching.

    Scoring pipeline:
        1. Compute Z-score of the transaction amount relative to the account's
           historical distribution.
        2. Scan merchant name for high-risk keywords.
        3. Check if category is inherently suspicious.
        4. Combine signals into a weighted composite score and map to RiskLevel.
    """

    # Composite score thresholds → RiskLevel
    _THRESHOLDS: list[tuple[float, RiskLevel]] = [
        (0.85, RiskLevel.CRITICAL),
        (0.65, RiskLevel.HIGH),
        (0.40, RiskLevel.MEDIUM),
        (0.20, RiskLevel.LOW),
    ]

    def __init__(self, z_weight: float = 0.4, keyword_weight: float = 0.45, category_weight: float = 0.15) -> None:
        self._z_weight = z_weight
        self._keyword_weight = keyword_weight
        self._category_weight = category_weight

    def analyze(self, transaction: Transaction, history: list[Transaction]) -> tuple[RiskLevel, list[str], str]:
        """Score a single transaction against account history.

        Returns:
            (risk_level, flagged_keywords, explanation)
        """
        z_score = self._compute_z_score(transaction.amount, history)
        keyword_score, matched = self._keyword_scan(transaction.merchant)
        category_score = 1.0 if transaction.category in _SUSPICIOUS_CATEGORIES else 0.0

        composite = (
            self._z_weight * min(z_score / 4.0, 1.0)
            + self._keyword_weight * keyword_score
            + self._category_weight * category_score
        )

        risk = RiskLevel.NONE
        for threshold, level in self._THRESHOLDS:
            if composite >= threshold:
                risk = level
                break

        explanation = self._build_explanation(
            transaction, risk, z_score, matched, composite,
        )
        return risk, matched, explanation

    # -- internals --

    @staticmethod
    def _compute_z_score(amount: float, history: list[Transaction]) -> float:
        """Standard-score of *amount* relative to historical amounts."""
        if len(history) < 2:
            return 0.0
        amounts = np.array([t.amount for t in history])
        mean = float(np.mean(amounts))
        std = float(np.std(amounts, ddof=1))
        if std == 0:
            return 0.0
        return abs(amount - mean) / std

    @staticmethod
    def _keyword_scan(merchant: str) -> tuple[float, list[str]]:
        """Return (max_score, list_of_matched_keywords) for *merchant*."""
        merchant_lower = merchant.lower()
        matched: list[str] = []
        max_score = 0.0
        for keyword, score in _HIGH_RISK_KEYWORDS.items():
            if keyword in merchant_lower:
                matched.append(keyword.title())
                max_score = max(max_score, score)
        return max_score, matched

    @staticmethod
    def _build_explanation(
        txn: Transaction,
        risk: RiskLevel,
        z_score: float,
        keywords: list[str],
        composite: float,
    ) -> str:
        if risk == RiskLevel.NONE:
            return "Transaction appears within normal parameters."

        parts = [
            f"**Neuro-Finance Guardian AI — Threat Assessment**\n",
            f"**Transaction:** {txn.merchant} — ${txn.amount:,.2f}",
            f"**Risk Level:** {risk.value}",
            f"**Composite Score:** {composite:.2f}",
            f"**Statistical Deviation (Z-score):** {z_score:.1f}",
        ]
        if keywords:
            parts.append(f"**Flagged Keywords:** {', '.join(keywords)}")
        parts.append(
            "\n**Recommendation:** Notify the Trusted Circle and consider a "
            "temporary hold on outgoing transfers above $200 until the primary "
            "guardian confirms this transaction is intentional."
        )
        return "\n".join(parts)


# ---------------------------------------------------------------------------
# GuardianNotifier
# ---------------------------------------------------------------------------

class GuardianNotifier:
    """Builds and records simulated notifications to the Trusted Circle."""

    def notify(self, alert: Alert, contacts: list[TrustedContact]) -> list[SMSNotification]:
        """Send an SMS notification for *alert* to all *contacts*.

        Returns the list of SMSNotification records created.
        """
        notifications: list[SMSNotification] = []
        for contact in contacts:
            body = self._format_sms(alert, contact)
            notifications.append(
                SMSNotification(recipient=contact, body=body),
            )
        return notifications

    @staticmethod
    def _format_sms(alert: Alert, contact: TrustedContact) -> str:
        txn = alert.transaction
        return (
            f"[NEURO-FINANCE GUARDIAN ALERT]\n"
            f"Hi {contact.name.split()[0]}, this is an automated alert.\n"
            f"\n"
            f"Time:  {txn.timestamp:%Y-%m-%d %H:%M}\n"
            f"Risk:  {alert.risk_level.value}\n"
            f"Txn:   {txn.merchant} — ${txn.amount:,.2f}\n"
            f"\n"
            f"Action required — log in to review."
        )


# ---------------------------------------------------------------------------
# Application state (in-memory store for the MVP)
# ---------------------------------------------------------------------------

class AppState:
    """Mutable singleton holding all runtime data for the MVP.

    In production this would be backed by a database; for the hackathon
    we keep everything in memory so a single restart gives a clean slate.
    """

    def __init__(self) -> None:
        self.profile: UserProfile = UserProfile()
        self.transactions: list[Transaction] = []
        self.alerts: list[Alert] = []
        self.notifications: list[SMSNotification] = []
        self.detector: AnomalyDetector = AnomalyDetector()
        self.notifier: GuardianNotifier = GuardianNotifier()

    def ingest_transaction(self, txn: Transaction) -> Alert | None:
        """Add a transaction, run analysis, and generate an alert if warranted."""
        risk, keywords, explanation = self.detector.analyze(txn, self.transactions)
        txn.risk_level = risk
        txn.flagged_keywords = keywords
        txn.analysis = explanation
        self.transactions.insert(0, txn)

        if risk in (RiskLevel.MEDIUM, RiskLevel.HIGH, RiskLevel.CRITICAL):
            alert = Alert(
                id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
                transaction=txn,
                risk_level=risk,
                explanation=explanation,
            )
            notifs = self.notifier.notify(alert, self.profile.trusted_circle)
            alert.notified_contacts = [n.recipient.name for n in notifs]
            self.alerts.insert(0, alert)
            self.notifications.extend(notifs)
            return alert
        return None

    def simulate_attack(self, scenario: AttackScenario) -> Alert:
        """Inject a pre-built attack scenario and return the resulting alert."""
        template = ATTACK_TEMPLATES[scenario]
        txn = Transaction(
            id=f"TXN-{uuid.uuid4().hex[:8].upper()}",
            timestamp=datetime.now(),
            merchant=template["merchant"],
            category=template["category"],
            amount=template["amount"],
            flagged_keywords=template["keywords"],
        )
        # Force-flag the transaction with the template's own explanation
        risk = RiskLevel.CRITICAL if template["amount"] > 1000 else RiskLevel.HIGH
        if scenario == AttackScenario.DUPLICATE_CHARGE:
            risk = RiskLevel.MEDIUM

        txn.risk_level = risk
        txn.analysis = template["explanation"]
        self.transactions.insert(0, txn)

        alert = Alert(
            id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
            transaction=txn,
            risk_level=risk,
            explanation=template["explanation"],
        )
        notifs = self.notifier.notify(alert, self.profile.trusted_circle)
        alert.notified_contacts = [n.recipient.name for n in notifs]
        self.alerts.insert(0, alert)
        self.notifications.extend(notifs)
        return alert

    def reset(self, seed_transactions: list[Transaction] | None = None) -> None:
        """Wipe all state and optionally re-seed with normal transactions."""
        self.transactions = seed_transactions or []
        self.alerts = []
        self.notifications = []
