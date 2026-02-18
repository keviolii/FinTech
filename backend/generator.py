"""Synthetic banking-history generator.

Produces a realistic transaction log for an elderly account holder with
stable, predictable spending habits — the ideal baseline against which
anomalous transactions stand out.

Usage:
    python -m backend.generator              # writes data/seed_transactions.json
    python -m backend.generator --rows 60    # custom row count
"""

from __future__ import annotations

import argparse
import json
import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from backend.models import Transaction, TransactionCategory

# ---------------------------------------------------------------------------
# Merchant archetypes (merchant, category, amount_low, amount_high, weight)
# ---------------------------------------------------------------------------

_MERCHANTS: list[tuple[str, TransactionCategory, float, float, float]] = [
    ("Walmart Grocery", TransactionCategory.GROCERIES, 18.00, 115.00, 0.18),
    ("Kroger", TransactionCategory.GROCERIES, 22.00, 90.00, 0.14),
    ("Aldi", TransactionCategory.GROCERIES, 15.00, 65.00, 0.08),
    ("City Electric Co.", TransactionCategory.UTILITIES, 85.00, 155.00, 0.06),
    ("Water & Sewer Dept.", TransactionCategory.UTILITIES, 32.00, 68.00, 0.05),
    ("AT&T Wireless", TransactionCategory.UTILITIES, 65.00, 65.00, 0.04),
    ("Walgreens Pharmacy", TransactionCategory.HEALTHCARE, 12.00, 82.00, 0.08),
    ("CVS Pharmacy", TransactionCategory.HEALTHCARE, 9.00, 58.00, 0.06),
    ("Shell Gas Station", TransactionCategory.TRANSPORTATION, 28.00, 52.00, 0.07),
    ("BP Gas", TransactionCategory.TRANSPORTATION, 25.00, 48.00, 0.04),
    ("Netflix", TransactionCategory.ENTERTAINMENT, 15.99, 15.99, 0.03),
    ("Medicare Supplement", TransactionCategory.INSURANCE, 148.00, 148.00, 0.04),
    ("Bob's Diner", TransactionCategory.DINING, 8.50, 22.00, 0.06),
    ("Public Library Cafe", TransactionCategory.DINING, 4.00, 11.00, 0.04),
    ("Cracker Barrel", TransactionCategory.DINING, 12.00, 28.00, 0.03),
]


def generate_transactions(
    n: int = 30,
    days_back: int = 30,
    seed: int | None = None,
) -> list[Transaction]:
    """Return *n* normal transactions spread over the last *days_back* days."""
    rng = random.Random(seed)
    merchants, categories, lows, highs, weights = zip(*_MERCHANTS)

    transactions: list[Transaction] = []
    now = datetime.now()

    for _ in range(n):
        idx = rng.choices(range(len(merchants)), weights=weights, k=1)[0]
        amount = round(rng.uniform(lows[idx], highs[idx]), 2)
        ts = now - timedelta(
            days=rng.randint(0, days_back),
            hours=rng.randint(8, 20),
            minutes=rng.randint(0, 59),
        )
        transactions.append(
            Transaction(
                id=f"TXN-{uuid.uuid4().hex[:8].upper()}",
                timestamp=ts,
                merchant=merchants[idx],
                category=categories[idx],
                amount=amount,
            )
        )

    transactions.sort(key=lambda t: t.timestamp, reverse=True)
    return transactions


def save_json(transactions: list[Transaction], path: Path) -> None:
    """Serialize transactions to a JSON file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = [t.model_dump(mode="json") for t in transactions]
    path.write_text(json.dumps(data, indent=2, default=str))
    print(f"Wrote {len(data)} transactions → {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate seed transaction data")
    parser.add_argument("--rows", type=int, default=30, help="Number of transactions")
    parser.add_argument("--days", type=int, default=30, help="Lookback window in days")
    parser.add_argument("--seed", type=int, default=42, help="RNG seed for reproducibility")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/seed_transactions.json"),
        help="Output file path",
    )
    args = parser.parse_args()

    txns = generate_transactions(n=args.rows, days_back=args.days, seed=args.seed)
    save_json(txns, args.out)


if __name__ == "__main__":
    main()
