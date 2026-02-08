from django.contrib import admin
from .models import Transaction, ComplianceReview, AuditLog, RiskRule

admin.site.register(Transaction)
admin.site.register(ComplianceReview)
admin.site.register(AuditLog)
admin.site.register(RiskRule)
