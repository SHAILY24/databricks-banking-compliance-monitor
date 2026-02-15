"""Seed the database with sample banking transactions for demo purposes."""
import random
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from compliance.models import Transaction, ComplianceReview, RiskRule


SAMPLE_NAMES = [
    "Acme Corp", "GlobalTrade LLC", "Meridian Holdings", "Apex Financial",
    "Titan Industries", "Vanguard Partners", "Summit Capital", "Pinnacle Group",
    "Sterling Associates", "Horizon Ventures", "Blue Harbor Inc", "RedRock Energy",
    "Pacific Rim Trading", "Atlantic Bridge Co", "Northern Trust LLC",
]

HIGH_RISK_COUNTRIES = ["IR", "KP", "SY", "CU", "VE"]
NORMAL_COUNTRIES = ["US", "GB", "DE", "JP", "CA", "FR", "AU", "SG", "CH", "NL"]


class Command(BaseCommand):
    help = "Seed database with sample banking transactions"

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=200)

    def handle(self, *args, **options):
        count = options["count"]

        # Create risk rules
        rules = [
            RiskRule(
                name="Large Transaction Alert",
                description="Flag transactions over $50,000",
                rule_type="AMOUNT_THRESHOLD",
                threshold_value=50000,
                risk_weight=2.0,
            ),
            RiskRule(
                name="High-Risk Country",
                description="Flag transactions involving sanctioned countries",
                rule_type="COUNTRY_WATCHLIST",
                country_codes=",".join(HIGH_RISK_COUNTRIES),
                risk_weight=5.0,
            ),
            RiskRule(
                name="Rapid Succession",
                description="Flag multiple transactions within short timeframe",
                rule_type="FREQUENCY",
                threshold_value=5,
                risk_weight=1.5,
            ),
            RiskRule(
                name="Round Amount Pattern",
                description="Flag suspiciously round transaction amounts",
                rule_type="PATTERN",
                risk_weight=1.0,
            ),
        ]
        RiskRule.objects.bulk_create(rules, ignore_conflicts=True)
        self.stdout.write(f"Created {len(rules)} risk rules")

        # Generate transactions
        now = timezone.now()
        transactions = []
        for i in range(count):
            tx_type = random.choice(["WIRE", "ACH", "INTERNAL", "FOREX", "CARD"])
            is_high_risk = random.random() < 0.15
            amount = (
                Decimal(random.uniform(50000, 500000)).quantize(Decimal("0.01"))
                if is_high_risk
                else Decimal(random.uniform(100, 49999)).quantize(Decimal("0.01"))
            )

            sender_country = random.choice(
                HIGH_RISK_COUNTRIES if (is_high_risk and random.random() < 0.5) else NORMAL_COUNTRIES
            )
            receiver_country = random.choice(
                HIGH_RISK_COUNTRIES if (is_high_risk and random.random() < 0.5) else NORMAL_COUNTRIES
            )

            risk_score = 0.0
            if amount > 50000:
                risk_score += 30
            if sender_country in HIGH_RISK_COUNTRIES or receiver_country in HIGH_RISK_COUNTRIES:
                risk_score += 40
            if tx_type == "WIRE" and amount > 10000:
                risk_score += 10
            risk_score += random.uniform(0, 20)
            risk_score = min(risk_score, 100)

            if risk_score >= 70:
                risk_level = "CRITICAL"
            elif risk_score >= 50:
                risk_level = "HIGH"
            elif risk_score >= 25:
                risk_level = "MEDIUM"
            else:
                risk_level = "LOW"

            # Medallion layer assignment based on processing
            if risk_score >= 50:
                layer = "GOLD"
            elif risk_score >= 20:
                layer = "SILVER"
            else:
                layer = "BRONZE"

            transactions.append(
                Transaction(
                    transaction_ref=f"TXN-{i+1:06d}",
                    transaction_type=tx_type,
                    amount=amount,
                    currency=random.choice(["USD", "EUR", "GBP", "JPY"]),
                    sender_account=f"ACC-{random.randint(10000, 99999)}",
                    receiver_account=f"ACC-{random.randint(10000, 99999)}",
                    sender_name=random.choice(SAMPLE_NAMES),
                    receiver_name=random.choice(SAMPLE_NAMES),
                    sender_country=sender_country,
                    receiver_country=receiver_country,
                    timestamp=now - timedelta(hours=random.randint(1, 720)),
                    risk_score=round(risk_score, 2),
                    risk_level=risk_level,
                    is_flagged=risk_score >= 50,
                    medallion_layer=layer,
                )
            )

        Transaction.objects.bulk_create(transactions)
        self.stdout.write(f"Created {count} transactions")

        # Create compliance reviews for flagged transactions
        flagged = Transaction.objects.filter(is_flagged=True)
        reviews = []
        for txn in flagged:
            reviews.append(
                ComplianceReview(
                    transaction=txn,
                    status=random.choice(["PENDING", "PENDING", "IN_REVIEW"]),
                    assigned_to=random.choice(
                        ["analyst_1@bank.com", "analyst_2@bank.com", ""]
                    ),
                    workflow_step="initial_screening",
                )
            )
        ComplianceReview.objects.bulk_create(reviews)
        self.stdout.write(f"Created {len(reviews)} compliance reviews")
        self.stdout.write(self.style.SUCCESS("Seed data created successfully!"))
