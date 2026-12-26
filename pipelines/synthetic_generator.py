"""Configurable synthetic financial transaction generator with realistic fraud typologies."""

import random
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

MERCHANT_CATEGORIES = [
    ("groceries", 18.0, 140.0),
    ("utilities", 45.0, 260.0),
    ("ecommerce", 25.0, 420.0),
    ("electronics", 80.0, 1600.0),
    ("travel", 120.0, 2400.0),
    ("healthcare", 30.0, 500.0),
    ("gaming", 10.0, 300.0),
    ("luxury_retail", 250.0, 4500.0),
    ("crypto_exchange", 200.0, 6500.0),
    ("wire_transfer", 400.0, 9500.0),
]

COUNTRIES = ["US", "GB", "CA", "DE", "SG", "IN", "AU"]
HIGH_RISK_FOREIGN = ["NG", "RU", "BR", "RO", "UA", "VN"]
CHANNELS = ["web", "mobile", "pos", "atm", "api"]


def generate_synthetic_transactions(
    count: int = 200,
    fraud_rate: float = 0.06,
    seed: int = 42,
    start_time: datetime | None = None,
    inject_invalid_count: int = 0,
    data_source: str = "synthetic",
) -> List[Dict[str, Any]]:
    """
    Generate realistic synthetic financial transactions with embedded fraud patterns:
    - Account takeover (new device + cross-border + high spend)
    - Rapid balance drain (TRANSFER/CASH_OUT draining >=85% balance)
    - Card-testing velocity burst (multiple rapid small-to-medium charges)
    - High-value crypto/wire anomaly at late night
    """
    rng = random.Random(seed)
    base_time = start_time or (datetime.now(timezone.utc) - timedelta(hours=48))

    # Create 40 synthetic customer accounts with home country, device, and balance
    accounts = []
    for i in range(1, 41):
        home_country = rng.choice(COUNTRIES)
        accounts.append(
            {
                "account_id": f"ACCT-{1000 + i}",
                "home_country": home_country,
                "primary_device": f"dev_{1000 + i}_primary",
                "balance": round(rng.uniform(2500.0, 45000.0), 2),
                "avg_spend": round(rng.uniform(45.0, 320.0), 2),
            }
        )

    transactions: List[Dict[str, Any]] = []
    num_fraud = max(1, int(round(count * fraud_rate))) if fraud_rate > 0 and count >= 10 else 0
    fraud_indices = set(rng.sample(range(count), min(num_fraud, count)))

    current_ts = base_time
    for idx in range(count):
        acct = rng.choice(accounts)
        current_ts = current_ts + timedelta(seconds=rng.randint(15, 420))
        is_fraud = idx in fraud_indices

        if not is_fraud:
            cat, min_a, max_a = rng.choice(MERCHANT_CATEGORIES[:7])
            amount = round(rng.uniform(min_a, min(max_a, acct["avg_spend"] * 2.5)), 2)
            bal_before = max(acct["balance"], amount + 200.0)
            bal_after = round(bal_before - amount, 2)
            acct["balance"] = max(bal_after, 1200.0)

            tx_type = rng.choice(["CARD_PURCHASE", "PAYMENT", "TRANSFER"])
            channel = rng.choice(["pos", "mobile", "web"])
            country = acct["home_country"]
            device_id = acct["primary_device"]
            tx_ts = current_ts
        else:
            typology = rng.choice(["takeover", "balance_drain", "velocity_burst", "crypto_spike"])
            if typology == "takeover":
                cat = rng.choice(["electronics", "luxury_retail", "travel"])
                amount = round(rng.uniform(2800.0, 9200.0), 2)
                bal_before = max(acct["balance"], amount + 500.0)
                bal_after = round(bal_before - amount, 2)
                tx_type = "CARD_PURCHASE"
                channel = rng.choice(["web", "api"])
                country = rng.choice(HIGH_RISK_FOREIGN)
                device_id = f"new_dev_{rng.randint(100, 999)}"
                tx_ts = current_ts.replace(hour=rng.choice([1, 2, 3, 23]))
            elif typology == "balance_drain":
                cat = "wire_transfer"
                bal_before = round(rng.uniform(4000.0, 18000.0), 2)
                amount = round(bal_before * rng.uniform(0.88, 0.98), 2)
                bal_after = round(max(bal_before - amount, 0.0), 2)
                tx_type = rng.choice(["TRANSFER", "CASH_OUT", "WIRE"])
                channel = rng.choice(["api", "web"])
                country = rng.choice(HIGH_RISK_FOREIGN)
                device_id = f"new_dev_{rng.randint(100, 999)}"
                tx_ts = current_ts
            elif typology == "velocity_burst":
                cat = rng.choice(["gaming", "ecommerce", "crypto_exchange"])
                amount = round(rng.uniform(650.0, 2200.0), 2)
                bal_before = max(acct["balance"], amount + 100.0)
                bal_after = round(bal_before - amount, 2)
                tx_type = "CARD_PURCHASE"
                channel = "web"
                country = acct["home_country"] if rng.random() < 0.4 else rng.choice(HIGH_RISK_FOREIGN)
                device_id = f"new_dev_{rng.randint(100, 999)}"
                tx_ts = current_ts
            else:  # crypto_spike
                cat = "crypto_exchange"
                amount = round(rng.uniform(5200.0, 14500.0), 2)
                bal_before = max(acct["balance"], amount + 200.0)
                bal_after = round(bal_before - amount, 2)
                tx_type = "WIRE"
                channel = "api"
                country = rng.choice(HIGH_RISK_FOREIGN)
                device_id = f"new_dev_{rng.randint(100, 999)}"
                tx_ts = current_ts.replace(hour=rng.choice([0, 2, 4]))

        transactions.append(
            {
                "transaction_id": f"TX-{uuid.uuid4().hex[:12].upper()}",
                "account_id": acct["account_id"],
                "counterparty_id": f"CP-{rng.randint(2000, 9999)}",
                "amount": amount,
                "currency": "USD",
                "transaction_type": tx_type,
                "channel": channel,
                "merchant_id": f"MERCH-{rng.randint(100, 999)}",
                "merchant_category": cat,
                "country": country,
                "home_country": acct["home_country"],
                "device_id": device_id,
                "ip_address": f"198.51.{rng.randint(1, 250)}.{rng.randint(1, 254)}",
                "account_balance_before": bal_before,
                "account_balance_after": bal_after,
                "is_known_fraud": is_fraud,
                "data_source": data_source,
                "transaction_timestamp": tx_ts.isoformat(),
            }
        )

    # Optionally inject malformed rows for DLQ testing
    for i in range(inject_invalid_count):
        transactions.append(
            {
                "transaction_id": f"TX-BAD-{i}-{uuid.uuid4().hex[:6].upper()}",
                "account_id": "",
                "amount": -50.0,
                "transaction_type": "UNKNOWN_TYPE",
                "transaction_timestamp": "not-a-timestamp",
            }
        )

    return transactions
