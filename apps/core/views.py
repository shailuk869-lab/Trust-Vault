"""
Core dashboard, health-check, and CSRF failure views (PRD Section 9).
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
    owned_qs = (
        Document.objects.filter(
            owner=request.user,
            status=Document.Status.ACTIVE,
            deleted_at__isnull=True,
        )
        .prefetch_related("permissions__user")
        .order_by("-created_at")
    )

    shared_with_me_qs = (
        DocumentPermission.objects.filter(
            user=request.user,
            document__status=Document.Status.ACTIVE,
            document__deleted_at__isnull=True,
        )
        .select_related("document", "document__owner")
        .order_by("-created_at")
    )

    outgoing_shares_qs = (
        DocumentPermission.objects.filter(
            document__owner=request.user,
            document__status=Document.Status.ACTIVE,
            document__deleted_at__isnull=True,
        )
        .select_related("document", "user")
        .order_by("-created_at")
    )
    outgoing_shares_count = outgoing_shares_qs.count()

    recent_audit = (
        AuditLog.objects.filter(
            Q(actor=request.user) | Q(document__owner=request.user)
        )
        .select_related("document")
        .order_by("-id")[:6]
    )

    chain_status = verify_audit_chain(check_anchor=False)

    # Documents the signed-in user is authorized to send via Nearby / Bluetooth Quick Share
    nearby_share_docs = list(owned_qs[:15])
    for share in shared_with_me_qs.filter(permission=DocumentPermission.PermissionLevel.DOWNLOAD)[:10]:
        nearby_share_docs.append(share.document)

    return render(
        request,
        "core/dashboard.html",
        {
            "owned_count": owned_qs.count(),
            "shared_with_me_count": shared_with_me_qs.count(),
            "outgoing_shares_count": outgoing_shares_count,
            "active_outgoing_shares": outgoing_shares_qs[:20],
            "owned_docs_for_share": owned_qs[:25],
            "recent_owned": owned_qs[:5],
            "recent_shared": shared_with_me_qs[:5],
            "recent_audit": recent_audit,
            "chain_status": chain_status,
            "nearby_share_docs": nearby_share_docs,
        },
    )


def health_check(request):
    """Lightweight health probe for deployment readiness."""
    return JsonResponse({"status": "ok", "service": "trustvault"})


def csrf_failure_view(request, reason=""):
    """User-friendly 403 CSRF page (e.g. stale form after browser Back)."""
    return render(request, "403_csrf.html", status=403)
