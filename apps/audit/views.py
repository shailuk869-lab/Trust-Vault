"""
Audit history views (FR-12) and read-only integrity status API.
"""

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import render
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.audit.models import AuditLog
from apps.audit.services import verify_audit_chain


@login_required
def audit_history_view(request):
    """
    Display permitted audit events (FR-12):
    - Staff/superusers see all records (and their inspection can be audited).
    - Regular users see events where they are the actor or the document owner.
    Ordinary users have NO edit or delete capability.
    """
    if request.user.is_staff or request.user.is_superuser:
        base_qs = AuditLog.objects.select_related("actor", "document")
    else:
        base_qs = AuditLog.objects.filter(
            Q(actor=request.user) | Q(document__owner=request.user)
        ).select_related("actor", "document")

    available_actions = (
        base_qs.values_list("action", flat=True).distinct().order_by("action")
    )

    qs = base_qs
    action_filter = request.GET.get("action", "").strip()
    if action_filter:
        qs = qs.filter(action=action_filter)

    paginator = Paginator(qs.order_by("-id"), 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    chain_status = verify_audit_chain(check_anchor=False)

    return render(
        request,
        "audit/history.html",
        {
            "page_obj": page_obj,
            "chain_status": chain_status,
            "action_filter": action_filter,
            "available_actions": available_actions,
        },
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def audit_integrity_api(request):
    """Return tamper-evident hash chain verification summary."""
    res = verify_audit_chain(check_anchor=False)
    return Response(
        {
            "valid": res.valid,
            "total_events": res.total_events,
            "broken_at_id": res.broken_at_id,
            "reason": res.reason,
            "latest_hash": res.latest_hash,
        }
    )
