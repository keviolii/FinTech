# Neuro-Finance Guardian

AI-powered financial exploitation detection for vulnerable adults.

## Architecture

```
fintech/
├── backend/
│   ├── main.py          # FastAPI application & REST endpoints
│   ├── models.py         # Pydantic schemas for validation
│   ├── services.py       # AnomalyDetector + GuardianNotifier
│   └── generator.py      # Synthetic banking data generator
├── frontend/
│   └── app.py            # Streamlit dashboard (consumes API)
├── data/                  # Generated datasets (gitignored)
├── requirements.txt
└── README.md
```

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Generate seed data
python -m backend.generator

# Start the API (terminal 1)
uvicorn backend.main:app --reload --port 8000

# Start the dashboard (terminal 2)
streamlit run frontend/app.py
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| GET | `/api/v1/profile` | Get monitored user profile |
| GET | `/api/v1/transactions` | List all transactions |
| POST | `/api/v1/transactions` | Submit a transaction for analysis |
| POST | `/api/v1/analyze` | Batch-analyze transactions |
| GET | `/api/v1/alerts` | Get active alerts |
| POST | `/api/v1/simulate/{scenario}` | Inject an attack scenario |
| POST | `/api/v1/reset` | Reset to clean state |

## Attack Scenarios

- `coerced_transfer` — Wire transfer to fake tech support
- `casino_withdrawal` — Large gambling cash-out
- `gift_card_scam` — Bulk gift card purchase
- `romance_scam` — International wire to unknown beneficiary
- `duplicate_charge` — Repeated small merchant charge

## Tech Stack

- **Backend:** FastAPI + Pydantic v2
- **Frontend:** Streamlit
- **Detection:** Statistical Z-score outlier detection + keyword risk engine
- **Data:** Pandas + synthetic generation
