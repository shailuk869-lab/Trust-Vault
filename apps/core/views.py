"""
Core dashboard and health-check views (PRD Section 9).
"""

from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import render

from apps.audit.models import AuditLog
from apps.audit.services import verify_audit_chain
from apps.documents.models import Document
from apps.sharing.models import DocumentPermission


@login_required
def home_or_dashboard(request):
    """Render the authenticated user's TrustVault security dashboard."""
    owned_qs = Document.objects.filter(
        owner=request.user,
        status=Document.Status.ACTIVE,
        deleted_at__isnull=True,
    ).order_by("-created_at")

    shared_with_me_qs = (
        DocumentPermission.objects.filter(
            user=request.user,
            document__status=Document.Status.ACTIVE,
            document__deleted_at__isnull=True,
        )
        .select_related("document", "document__owner")
        .order_by("-created_at")
    )

    outgoing_shares_count = DocumentPermission.objects.filter(
        document__owner=request.user,
        document__status=Document.Status.ACTIVE,
        document__deleted_at__isnull=True,
    ).count()

    recent_audit = (
        AuditLog.objects.filter(
            Q(actor=request.user) | Q(document__owner=request.user)
        )
        .select_related("document")
        .order_by("-id")[:6]
    )

    chain_status = verify_audit_chain(check_anchor=False)

    return render(
        request,
        "core/dashboard.html",
        {
            "owned_count": owned_qs.count(),
            "shared_with_me_count": shared_with_me_qs.count(),
            "outgoing_shares_count": outgoing_shares_count,
            "recent_owned": owned_qs[:5],
            "recent_shared": shared_with_me_qs[:5],
            "recent_audit": recent_audit,
            "chain_status": chain_status,
        },
    )


def health_check(request):
    """Lightweight health probe for deployment readiness."""
    return JsonResponse({"status": "ok", "service": "trustvault"})


def csrf_failure_view(request, reason=""):
    """User-friendly 403 CSRF page (e.g. stale form after browser Back)."""
    return render(request, "403_csrf.html", status=403)
