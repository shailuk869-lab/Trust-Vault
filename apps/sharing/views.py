"""
Sharing and permission management views (FR-05, FR-06, FR-09, FR-10, G4).
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.core.permissions import DocumentAction, authorize_document_action
from apps.documents.models import Document
from apps.sharing.forms import ShareDocumentForm, UpdatePermissionForm
from apps.sharing.models import DocumentPermission


def _safe_audit_log(*, actor, action, request=None, document=None, metadata=None):
    try:
        from apps.audit.services import record_audit_event
    except ImportError:
        return
    record_audit_event(
        actor=actor,
        action=action,
        request=request,
        document=document,
        metadata=metadata or {},
    )


@login_required
def shared_with_me_view(request):
    """List documents actively shared with the signed-in user (FR-06)."""
    qs = (
        DocumentPermission.objects.filter(
            user=request.user,
            document__status=Document.Status.ACTIVE,
            document__deleted_at__isnull=True,
        )
        .select_related("document", "document__owner", "granted_by")
        .order_by("-created_at")
    )
    paginator = Paginator(qs, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(request, "sharing/shared_with_me.html", {"page_obj": page_obj})


@login_required
def manage_permissions_overview_view(request):
    """Overview of owned documents and their active shares (supports ?filter=shared)."""
    docs = (
        Document.objects.filter(
            owner=request.user,
            status=Document.Status.ACTIVE,
            deleted_at__isnull=True,
        )
        .prefetch_related("permissions__user")
        .order_by("-created_at")
    )
    filter_mode = request.GET.get("filter", "").strip().lower()
    if filter_mode == "shared":
        docs = docs.filter(permissions__isnull=False).distinct()

    paginator = Paginator(docs, 10)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "sharing/overview.html",
        {"page_obj": page_obj, "filter_mode": filter_mode},
    )


@login_required
def manage_document_shares_view(request, document_id):
    """Owner-only page to share a document, adjust permissions, or revoke access (FR-05, FR-10)."""
    document, _ = authorize_document_action(
        request.user, document_id, DocumentAction.SHARE
    )

    if request.method == "POST":
        form = ShareDocumentForm(request.POST, owner=request.user)
        if form.is_valid():
            recipient = form.cleaned_data["recipient"]
            perm_level = form.cleaned_data["permission"]

            with transaction.atomic():
                existing = DocumentPermission.objects.filter(
                    document=document, user=recipient
                ).first()
                if existing:
                    old_perm = existing.permission
                    existing.permission = perm_level
                    existing.granted_by = request.user
                    existing.save(update_fields=["permission", "granted_by", "updated_at"])
                    _safe_audit_log(
                        actor=request.user,
                        action="PERMISSION_CHANGE",
                        request=request,
                        document=document,
                        metadata={
                            "recipient": recipient.username,
                            "old_permission": old_perm,
                            "new_permission": perm_level,
                        },
                    )
                    messages.success(
                        request,
                        f"Updated {recipient.username}'s permission to {perm_level}.",
                    )
                else:
                    DocumentPermission.objects.create(
                        document=document,
                        user=recipient,
                        permission=perm_level,
                        granted_by=request.user,
                    )
                    _safe_audit_log(
                        actor=request.user,
                        action="DOCUMENT_SHARE",
                        request=request,
                        document=document,
                        metadata={
                            "recipient": recipient.username,
                            "permission": perm_level,
                        },
                    )
                    messages.success(
                        request,
                        f"Shared with {recipient.username} ({perm_level}).",
                    )
            return redirect("sharing:manage_document", document_id=document.id)
    else:
        form = ShareDocumentForm(owner=request.user)

    shares = (
        DocumentPermission.objects.filter(document=document)
        .select_related("user", "granted_by")
        .order_by("-created_at")
    )

    return render(
        request,
        "sharing/manage_document.html",
        {
            "document": document,
            "form": form,
            "shares": shares,
            "permission_choices": DocumentPermission.PermissionLevel.choices,
        },
    )


@login_required
@require_POST
def update_permission_view(request, document_id, permission_id):
    """Owner-only endpoint to change VIEW <-> DOWNLOAD permission (FR-10, G4)."""
    document, _ = authorize_document_action(
        request.user, document_id, DocumentAction.CHANGE_PERMISSION
    )
    share = get_object_or_404(DocumentPermission, pk=permission_id, document=document)
    form = UpdatePermissionForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Invalid permission selected.")
        return redirect("sharing:manage_document", document_id=document.id)

    new_perm = form.cleaned_data["permission"]
    old_perm = share.permission
    if new_perm != old_perm:
        with transaction.atomic():
            share.permission = new_perm
            share.granted_by = request.user
            share.save(update_fields=["permission", "granted_by", "updated_at"])
            _safe_audit_log(
                actor=request.user,
                action="PERMISSION_CHANGE",
                request=request,
                document=document,
                metadata={
                    "recipient": share.user.username,
                    "old_permission": old_perm,
                    "new_permission": new_perm,
                },
            )
        messages.success(request, f"Changed {share.user.username}'s access to {new_perm}.")

    return redirect("sharing:manage_document", document_id=document.id)


@login_required
@require_POST
def revoke_permission_view(request, document_id, permission_id):
    """Owner-only immediate revocation of recipient access (FR-09, FR-10, G2, G4)."""
    document, _ = authorize_document_action(
        request.user, document_id, DocumentAction.REVOKE
    )
    share = get_object_or_404(DocumentPermission, pk=permission_id, document=document)
    recipient_username = share.user.username
    prev_perm = share.permission

    with transaction.atomic():
        share.delete()
        _safe_audit_log(
            actor=request.user,
            action="DOCUMENT_REVOKE",
            request=request,
            document=document,
            metadata={
                "recipient": recipient_username,
                "revoked_permission": prev_perm,
            },
        )

    messages.success(request, f"Access immediately revoked for {recipient_username}.")
    return redirect("sharing:manage_document", document_id=document.id)
