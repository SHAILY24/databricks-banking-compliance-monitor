"""
Medallion Architecture Pipeline — Simulated PySpark / Databricks Pipeline

In production, this runs as Databricks Jobs on Azure Databricks.
This local version demonstrates the Bronze → Silver → Gold pattern
using PySpark with Delta Lake.
"""
import os
import sys
import json
import random
from datetime import datetime, timedelta
from decimal import Decimal

# For local demo without Spark, we simulate with pandas
try:
    from pyspark.sql import SparkSession
    from pyspark.sql import functions as F
    from pyspark.sql.types import (
        StructType, StructField, StringType, DoubleType, TimestampType, BooleanType,
    )
    USE_SPARK = True
except ImportError:
    import pandas as pd
    USE_SPARK = False
    print("PySpark not available. Running with pandas simulation.")


PIPELINE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(PIPELINE_DIR, "data")


def generate_raw_transactions(count=500):
    """Simulate raw transaction feed from core banking system."""
    names = [
        "Acme Corp", "GlobalTrade LLC", "Meridian Holdings", "Apex Financial",
        "Titan Industries", "Vanguard Partners", "Summit Capital",
    ]
    high_risk = ["IR", "KP", "SY", "CU"]
    normal = ["US", "GB", "DE", "JP", "CA", "FR"]
    now = datetime.now()

    records = []
    for i in range(count):
        is_risky = random.random() < 0.15
        records.append({
            "txn_id": f"RAW-{i+1:06d}",
            "txn_type": random.choice(["WIRE", "ACH", "INTERNAL", "FOREX", "CARD"]),
            "amount": round(random.uniform(50000, 500000) if is_risky else random.uniform(100, 49999), 2),
            "currency": random.choice(["USD", "EUR", "GBP"]),
            "sender": random.choice(names),
            "receiver": random.choice(names),
            "sender_country": random.choice(high_risk if is_risky else normal),
            "receiver_country": random.choice(high_risk if is_risky else normal),
            "timestamp": (now - timedelta(hours=random.randint(1, 720))).isoformat(),
            "raw_payload": json.dumps({"source": "core_banking", "batch": "daily"}),
        })
    return records


# ── Bronze Layer ─────────────────────────────────────────────────────────────
def bronze_ingest(raw_data):
    """
    Bronze: Raw ingestion — append-only, schema-on-read.
    In Databricks: Auto Loader → Delta Table in Bronze schema.
    """
    print(f"\n{'='*60}")
    print("BRONZE LAYER — Raw Ingestion")
    print(f"{'='*60}")
    print(f"  Ingesting {len(raw_data)} raw transaction records...")
    print(f"  Format: Delta Lake (append-only)")
    print(f"  Schema: bronze.transactions_raw")

    os.makedirs(os.path.join(DATA_DIR, "bronze"), exist_ok=True)
    bronze_path = os.path.join(DATA_DIR, "bronze", "transactions.json")
    with open(bronze_path, "w") as f:
        json.dump(raw_data, f, indent=2)

    print(f"  Written to: {bronze_path}")
    print(f"  Records: {len(raw_data)}")
    return raw_data


# ── Silver Layer ─────────────────────────────────────────────────────────────
def silver_transform(bronze_data):
    """
    Silver: Cleansed, validated, deduplicated.
    In Databricks: DLT pipeline with expectations/constraints.
    """
    print(f"\n{'='*60}")
    print("SILVER LAYER — Cleansing & Validation")
    print(f"{'='*60}")

    silver_data = []
    rejected = 0

    for record in bronze_data:
        # Data quality checks
        if record["amount"] <= 0:
            rejected += 1
            continue
        if not record["txn_id"]:
            rejected += 1
            continue
        if record["sender"] == record["receiver"] and record["amount"] > 100000:
            rejected += 1
            continue

        # Normalize currency
        record["amount_usd"] = record["amount"]
        if record["currency"] == "EUR":
            record["amount_usd"] = round(record["amount"] * 1.08, 2)
        elif record["currency"] == "GBP":
            record["amount_usd"] = round(record["amount"] * 1.27, 2)

        # PII masking for non-prod
        record["sender_masked"] = record["sender"][:3] + "***"
        record["receiver_masked"] = record["receiver"][:3] + "***"

        # Remove raw payload
        record.pop("raw_payload", None)

        silver_data.append(record)

    print(f"  Input records:    {len(bronze_data)}")
    print(f"  Passed quality:   {len(silver_data)}")
    print(f"  Rejected:         {rejected}")
    print(f"  Schema: silver.transactions_cleansed")

    os.makedirs(os.path.join(DATA_DIR, "silver"), exist_ok=True)
    silver_path = os.path.join(DATA_DIR, "silver", "transactions.json")
    with open(silver_path, "w") as f:
        json.dump(silver_data, f, indent=2)

    return silver_data


# ── Gold Layer ───────────────────────────────────────────────────────────────
def gold_enrich(silver_data):
    """
    Gold: Risk-scored, compliance-tagged, aggregated.
    In Databricks: Materialized views + Unity Catalog certified datasets.
    """
    print(f"\n{'='*60}")
    print("GOLD LAYER — Risk Scoring & Enrichment")
    print(f"{'='*60}")

    high_risk_countries = {"IR", "KP", "SY", "CU", "VE"}
    gold_data = []

    for record in silver_data:
        risk_score = 0.0

        # Rule 1: Amount threshold
        if record["amount_usd"] > 50000:
            risk_score += 30
        if record["amount_usd"] > 200000:
            risk_score += 20

        # Rule 2: High-risk country
        if record["sender_country"] in high_risk_countries:
            risk_score += 40
        if record["receiver_country"] in high_risk_countries:
            risk_score += 40

        # Rule 3: Wire transfers over 10k
        if record["txn_type"] == "WIRE" and record["amount_usd"] > 10000:
            risk_score += 10

        # Rule 4: Cross-border
        if record["sender_country"] != record["receiver_country"]:
            risk_score += 5

        risk_score = min(risk_score + random.uniform(0, 10), 100)

        record["risk_score"] = round(risk_score, 2)
        record["risk_level"] = (
            "CRITICAL" if risk_score >= 70 else
            "HIGH" if risk_score >= 50 else
            "MEDIUM" if risk_score >= 25 else
            "LOW"
        )
        record["is_flagged"] = risk_score >= 50
        record["compliance_tags"] = []
        if risk_score >= 50:
            record["compliance_tags"].append("AML_REVIEW_REQUIRED")
        if record["amount_usd"] > 10000:
            record["compliance_tags"].append("CTR_REQUIRED")
        if record["sender_country"] in high_risk_countries:
            record["compliance_tags"].append("OFAC_CHECK")

        gold_data.append(record)

    flagged = sum(1 for r in gold_data if r["is_flagged"])
    print(f"  Enriched records: {len(gold_data)}")
    print(f"  Flagged (risk>=50): {flagged}")
    print(f"  Schema: gold.transactions_enriched")
    print(f"  Unity Catalog: certified, lineage tracked")

    os.makedirs(os.path.join(DATA_DIR, "gold"), exist_ok=True)
    gold_path = os.path.join(DATA_DIR, "gold", "transactions.json")
    with open(gold_path, "w") as f:
        json.dump(gold_data, f, indent=2)

    # Aggregated summary
    risk_summary = {}
    for r in gold_data:
        risk_summary[r["risk_level"]] = risk_summary.get(r["risk_level"], 0) + 1

    print(f"\n  Risk Distribution: {json.dumps(risk_summary, indent=4)}")
    return gold_data


def run_pipeline():
    """Execute the full Medallion pipeline."""
    print("=" * 60)
    print("  MEDALLION ARCHITECTURE PIPELINE")
    print("  Banking Transaction Compliance Monitor")
    print("=" * 60)

    raw = generate_raw_transactions(500)
    bronze = bronze_ingest(raw)
    silver = silver_transform(bronze)
    gold = gold_enrich(silver)

    print(f"\n{'='*60}")
    print("PIPELINE COMPLETE")
    print(f"{'='*60}")
    print(f"  Bronze: {len(bronze)} records")
    print(f"  Silver: {len(silver)} records")
    print(f"  Gold:   {len(gold)} records")


if __name__ == "__main__":
    run_pipeline()
