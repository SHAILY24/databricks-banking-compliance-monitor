from django.db.models import Sum, Count, Q
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view
from rest_framework.response import Response

from .models import Transaction, ComplianceReview, AuditLog, RiskRule
from .serializers import (
    TransactionSerializer,
    ComplianceReviewSerializer,
    AuditLogSerializer,
    RiskRuleSerializer,
    DashboardStatsSerializer,
    WorkflowActionSerializer,
)


class TransactionViewSet(viewsets.ModelViewSet):
    queryset = Transaction.objects.all()
    serializer_class = TransactionSerializer
    filterset_fields = ["risk_level", "is_flagged", "transaction_type", "medallion_layer"]

    @action(detail=False, methods=["get"])
    def flagged(self, request):
        flagged = self.queryset.filter(is_flagged=True)
        serializer = self.get_serializer(flagged, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def by_risk(self, request):
        level = request.query_params.get("level", "HIGH")
        txns = self.queryset.filter(risk_level=level)
        serializer = self.get_serializer(txns, many=True)
        return Response(serializer.data)


class ComplianceReviewViewSet(viewsets.ModelViewSet):
    queryset = ComplianceReview.objects.select_related("transaction").all()
    serializer_class = ComplianceReviewSerializer

    @action(detail=True, methods=["post"])
    def workflow_action(self, request, pk=None):
        """BPMN workflow state transition for compliance review."""
        review = self.get_object()
        serializer = WorkflowActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        action_type = serializer.validated_data["action"]
        notes = serializer.validated_data.get("notes", "")
        old_status = review.status

        # BPMN workflow transitions
        transitions = {
            "investigate": {
                "from": ["PENDING"],
                "to": "IN_REVIEW",
                "step": "detailed_investigation",
            },
            "escalate": {
                "from": ["PENDING", "IN_REVIEW"],
                "to": "ESCALATED",
                "step": "manager_review",
            },
            "approve": {
                "from": ["IN_REVIEW", "ESCALATED"],
                "to": "APPROVED",
                "step": "completed",
            },
            "reject": {
                "from": ["IN_REVIEW", "ESCALATED"],
                "to": "REJECTED",
                "step": "sar_filing",
            },
        }

        transition = transitions.get(action_type)
        if not transition:
            return Response(
                {"error": f"Unknown action: {action_type}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if review.status not in transition["from"]:
            return Response(
                {
                    "error": f"Cannot {action_type} from status {review.status}. "
                    f"Allowed from: {transition['from']}"
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        review.status = transition["to"]
        review.workflow_step = transition["step"]
        review.review_notes = notes
        if action_type in ("approve", "reject"):
            review.completed_at = timezone.now()
        if serializer.validated_data.get("assigned_to"):
            review.assigned_to = serializer.validated_data["assigned_to"]
        review.save()

        # Create audit log
        AuditLog.objects.create(
            review=review,
            action="STATUS_CHANGE",
            old_value=old_status,
            new_value=review.status,
            performed_by=request.data.get("performed_by", "system"),
        )

        return Response(ComplianceReviewSerializer(review).data)


class RiskRuleViewSet(viewsets.ModelViewSet):
    queryset = RiskRule.objects.all()
    serializer_class = RiskRuleSerializer


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.all()
    serializer_class = AuditLogSerializer


@api_view(["GET"])
def dashboard_stats(request):
    """Aggregated Gold-layer dashboard statistics."""
    transactions = Transaction.objects.all()

    risk_dist = dict(
        transactions.values_list("risk_level")
        .annotate(count=Count("id"))
        .values_list("risk_level", "count")
    )

    medallion_dist = dict(
        transactions.values_list("medallion_layer")
        .annotate(count=Count("id"))
        .values_list("medallion_layer", "count")
    )

    stats = {
        "total_transactions": transactions.count(),
        "flagged_transactions": transactions.filter(is_flagged=True).count(),
        "pending_reviews": ComplianceReview.objects.filter(status="PENDING").count(),
        "total_amount": transactions.aggregate(total=Sum("amount"))["total"] or 0,
        "risk_distribution": risk_dist,
        "medallion_distribution": medallion_dist,
    }

    serializer = DashboardStatsSerializer(stats)
    return Response(serializer.data)
