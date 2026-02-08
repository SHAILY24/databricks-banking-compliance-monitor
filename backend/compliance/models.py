import uuid
from django.db import models


class Transaction(models.Model):
    """Bronze-layer: raw banking transaction."""

    TRANSACTION_TYPES = [
        ("WIRE", "Wire Transfer"),
        ("ACH", "ACH Transfer"),
        ("INTERNAL", "Internal Transfer"),
        ("FOREX", "Foreign Exchange"),
        ("CARD", "Card Payment"),
    ]

    RISK_LEVELS = [
        ("LOW", "Low"),
        ("MEDIUM", "Medium"),
        ("HIGH", "High"),
        ("CRITICAL", "Critical"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    transaction_ref = models.CharField(max_length=50, unique=True)
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES)
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    currency = models.CharField(max_length=3, default="USD")
    sender_account = models.CharField(max_length=30)
    receiver_account = models.CharField(max_length=30)
    sender_name = models.CharField(max_length=200)
    receiver_name = models.CharField(max_length=200)
    sender_country = models.CharField(max_length=3, default="US")
    receiver_country = models.CharField(max_length=3, default="US")
    timestamp = models.DateTimeField()
    risk_score = models.FloatField(default=0.0)
    risk_level = models.CharField(max_length=10, choices=RISK_LEVELS, default="LOW")
    is_flagged = models.BooleanField(default=False)
    medallion_layer = models.CharField(
        max_length=10,
        choices=[("BRONZE", "Bronze"), ("SILVER", "Silver"), ("GOLD", "Gold")],
        default="BRONZE",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):
        return f"{self.transaction_ref} - {self.amount} {self.currency}"


class ComplianceReview(models.Model):
    """BPMN workflow-driven compliance review for flagged transactions."""

    STATUS_CHOICES = [
        ("PENDING", "Pending Review"),
        ("IN_REVIEW", "Under Investigation"),
        ("ESCALATED", "Escalated to Manager"),
        ("APPROVED", "Approved / Cleared"),
        ("REJECTED", "Suspicious Activity Report Filed"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    transaction = models.ForeignKey(
        Transaction, on_delete=models.CASCADE, related_name="reviews"
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING")
    assigned_to = models.CharField(max_length=100, blank=True)
    review_notes = models.TextField(blank=True)
    risk_justification = models.TextField(blank=True)
    workflow_step = models.CharField(max_length=50, default="initial_screening")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Review {self.id} - {self.status}"


class AuditLog(models.Model):
    """Audit trail for regulatory compliance."""

    ACTION_TYPES = [
        ("CREATE", "Created"),
        ("UPDATE", "Updated"),
        ("STATUS_CHANGE", "Status Changed"),
        ("ESCALATION", "Escalated"),
        ("SAR_FILED", "SAR Filed"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    review = models.ForeignKey(
        ComplianceReview, on_delete=models.CASCADE, related_name="audit_logs"
    )
    action = models.CharField(max_length=20, choices=ACTION_TYPES)
    old_value = models.TextField(blank=True)
    new_value = models.TextField(blank=True)
    performed_by = models.CharField(max_length=100)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp"]


class RiskRule(models.Model):
    """Configurable risk scoring rules (Gold layer enrichment)."""

    name = models.CharField(max_length=100)
    description = models.TextField()
    rule_type = models.CharField(
        max_length=30,
        choices=[
            ("AMOUNT_THRESHOLD", "Amount Threshold"),
            ("COUNTRY_WATCHLIST", "Country Watchlist"),
            ("FREQUENCY", "Transaction Frequency"),
            ("PATTERN", "Pattern Detection"),
        ],
    )
    threshold_value = models.FloatField(null=True, blank=True)
    country_codes = models.CharField(max_length=200, blank=True)
    risk_weight = models.FloatField(default=1.0)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name
