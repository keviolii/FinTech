"""FastAPI application — REST API for Neuro-Finance Guardian.

Run:
    uvicorn backend.main:app --reload --port 8000
"""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.generator import generate_transactions
from backend.auth import AuthService
from backend.models import (
    Alert,
    AnalyzeResponse,
    AttackScenario,
    AuthResponse,
    DashboardSummary,
    LoginRequest,
    RegisterRequest,
    RiskLevel,
    SMSNotification,
    Transaction,
    TransactionCategory,
    TransactionCreate,
    UserProfile,
)
from backend.services import AppState

# ---------------------------------------------------------------------------
# Application state (singleton)
# ---------------------------------------------------------------------------

state = AppState()
auth = AuthService()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Seed the in-memory store on startup."""
    seed = generate_transactions(n=30, days_back=30, seed=42)
    state.reset(seed_transactions=seed)
    yield


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Neuro-Finance Guardian API",
    version="0.1.0",
    description="Financial exploitation detection for vulnerable adults.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "neuro-finance-guardian"}


# -- Auth ------------------------------------------------------------------

@app.post("/api/v1/auth/register", response_model=AuthResponse, status_code=201)
async def register(payload: RegisterRequest) -> AuthResponse:
    """Create a new user account with bcrypt-hashed password."""
    account = auth.register(
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
    )
    if account is None:
        raise HTTPException(status_code=409, detail="Email already registered")
    token = auth.issue_token(account)
    return AuthResponse(
        token=token,
        user_id=account.id,
        email=account.email,
        full_name=account.full_name,
        role=account.role,
    )


@app.post("/api/v1/auth/login", response_model=AuthResponse)
async def login(payload: LoginRequest) -> AuthResponse:
    """Authenticate and receive a JWT token."""
    account = auth.authenticate(payload.email, payload.password)
    if account is None:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = auth.issue_token(account)
    return AuthResponse(
        token=token,
        user_id=account.id,
        email=account.email,
        full_name=account.full_name,
        role=account.role,
    )


@app.get("/api/v1/auth/verify")
async def verify_token(token: str) -> dict:
    """Verify a JWT and return claims."""
    claims = auth.verify_token(token)
    if claims is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return claims


# -- Profile ---------------------------------------------------------------

@app.get("/api/v1/profile", response_model=UserProfile)
async def get_profile() -> UserProfile:
    """Return the monitored user's profile and Trusted Circle."""
    return state.profile


# -- Transactions -----------------------------------------------------------

@app.get("/api/v1/transactions", response_model=list[Transaction])
async def list_transactions(limit: int = 50) -> list[Transaction]:
    """Return recent transactions, newest first."""
    return state.transactions[:limit]


@app.post("/api/v1/transactions", response_model=Transaction, status_code=201)
async def create_transaction(payload: TransactionCreate) -> Transaction:
    """Submit a new transaction for analysis."""
    txn = Transaction(
        id=f"TXN-{uuid.uuid4().hex[:8].upper()}",
        timestamp=datetime.now(),
        merchant=payload.merchant,
        category=payload.category,
        amount=payload.amount,
    )
    state.ingest_transaction(txn)
    return txn


# -- Analysis ---------------------------------------------------------------

@app.post("/api/v1/analyze", response_model=AnalyzeResponse)
async def analyze_transactions() -> AnalyzeResponse:
    """Re-analyze all transactions and return flagged items."""
    alerts: list[Alert] = []
    flagged = 0
    for txn in state.transactions:
        risk, keywords, explanation = state.detector.analyze(txn, state.transactions)
        txn.risk_level = risk
        txn.flagged_keywords = keywords
        txn.analysis = explanation
        if risk != RiskLevel.NONE:
            flagged += 1
            if risk in (RiskLevel.MEDIUM, RiskLevel.HIGH, RiskLevel.CRITICAL):
                alerts.append(
                    Alert(
                        id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
                        transaction=txn,
                        risk_level=risk,
                        explanation=explanation,
                    )
                )
    return AnalyzeResponse(
        total_analyzed=len(state.transactions),
        flagged_count=flagged,
        alerts=alerts,
    )


# -- Alerts -----------------------------------------------------------------

@app.get("/api/v1/alerts", response_model=list[Alert])
async def list_alerts() -> list[Alert]:
    """Return all active alerts, newest first."""
    return state.alerts


# -- Notifications ----------------------------------------------------------

@app.get("/api/v1/notifications", response_model=list[SMSNotification])
async def list_notifications() -> list[SMSNotification]:
    """Return all SMS notifications sent."""
    return state.notifications


# -- Simulation -------------------------------------------------------------

@app.post("/api/v1/simulate/{scenario}", response_model=Alert, status_code=201)
async def simulate_attack(scenario: AttackScenario) -> Alert:
    """Inject a pre-built attack scenario and return the generated alert."""
    return state.simulate_attack(scenario)


# -- Dashboard summary ------------------------------------------------------

@app.get("/api/v1/dashboard", response_model=DashboardSummary)
async def dashboard_summary() -> DashboardSummary:
    """Aggregated view consumed by the Streamlit frontend."""
    txns = state.transactions
    flagged = [t for t in txns if t.risk_level != RiskLevel.NONE]
    total_spend = sum(t.amount for t in txns)
    avg = total_spend / len(txns) if txns else 0.0

    return DashboardSummary(
        total_transactions=len(txns),
        flagged_transactions=len(flagged),
        total_spend=round(total_spend, 2),
        average_transaction=round(avg, 2),
        alert_active=len(state.alerts) > 0,
        latest_alert=state.alerts[0] if state.alerts else None,
        recent_notifications=state.notifications[-5:],
    )


# -- Reset ------------------------------------------------------------------

@app.post("/api/v1/reset")
async def reset_state() -> dict[str, str]:
    """Wipe all alerts/notifications and re-seed with clean transactions."""
    seed = generate_transactions(n=30, days_back=30, seed=42)
    state.reset(seed_transactions=seed)
    return {"status": "reset", "transactions": str(len(seed))}
