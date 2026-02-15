from rest_framework import serializers
from .models import Transaction, ComplianceReview, AuditLog, RiskRule


class TransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transaction
        fields = "__all__"


class ComplianceReviewSerializer(serializers.ModelSerializer):
    transaction_ref = serializers.CharField(
        source="transaction.transaction_ref", read_only=True
    )
    transaction_amount = serializers.DecimalField(
        source="transaction.amount", max_digits=15, decimal_places=2, read_only=True
    )

    class Meta:
        model = ComplianceReview
        fields = "__all__"


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = "__all__"


class RiskRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = RiskRule
        fields = "__all__"


class DashboardStatsSerializer(serializers.Serializer):
    total_transactions = serializers.IntegerField()
    flagged_transactions = serializers.IntegerField()
    pending_reviews = serializers.IntegerField()
    total_amount = serializers.DecimalField(max_digits=20, decimal_places=2)
    risk_distribution = serializers.DictField()
    medallion_distribution = serializers.DictField()


class WorkflowActionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=["approve", "reject", "escalate", "investigate"]
    )
    notes = serializers.CharField(required=False, allow_blank=True)
    assigned_to = serializers.CharField(required=False, allow_blank=True)
