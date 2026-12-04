"""
Centralized deny-by-default authorization service for TrustVault (Section 4 & 5).

All protected document views and API endpoints MUST call this module rather
than re-implementing ad-hoc permission checks.
"""

from enum import StrEnum
from django.core.exceptions import PermissionDenied
from django.http import Http404

from apps.documents.models import Document


class DocumentAction(StrEnum):
    VIEW = "VIEW"
    DOWNLOAD = "DOWNLOAD"
    SHARE = "SHARE"
    CHANGE_PERMISSION = "CHANGE_PERMISSION"
    REVOKE = "REVOKE"
    DELETE = "DELETE"


OWNER_ONLY_ACTIONS = {
    DocumentAction.SHARE,
    DocumentAction.CHANGE_PERMISSION,
    DocumentAction.REVOKE,
    DocumentAction.DELETE,
}


def get_effective_permission(user, document: Document) -> str | None:
    """
    Return the user's effective role/permission on an active document:
    'OWNER', 'DOWNLOAD', 'VIEW', or None.
    """
    if not user or not user.is_authenticated:
        return None
    if not document.is_active:
        return None
    if document.owner_id == user.pk:
        return "OWNER"

    try:
        from apps.sharing.models import DocumentPermission
    except ImportError:
        return None

    perm = (
        DocumentPermission.objects.filter(document=document, user=user)
        .values_list("permission", flat=True)
        .first()
    )
    return perm


def is_action_allowed(effective_role: str | None, action: DocumentAction) -> bool:
    """Evaluate the PRD Section 4 permission matrix."""
    if effective_role is None:
        return False
    if effective_role == "OWNER":
        return True
    if action in OWNER_ONLY_ACTIONS:
        return False
    if effective_role == "DOWNLOAD":
        return action in {DocumentAction.VIEW, DocumentAction.DOWNLOAD}
    if effective_role == "VIEW":
        return action == DocumentAction.VIEW
    return False


def authorize_document_action(
    user,
    document_id,
    action: DocumentAction,
) -> tuple[Document, str]:
    """
    Deny-by-default gatekeeper:
    1. Require authenticated user.
    2. Resolve active Document by UUID (return 404 without leaking details if missing/deleted).
    3. Compute effective role (OWNER / DOWNLOAD / VIEW / None).
    4. Enforce action against permission matrix.
       - Unshared user (None) -> Http404 (prevents document existence enumeration, FR-14).
       - Shared user lacking action privilege (e.g. VIEW calling DOWNLOAD or SHARE) -> PermissionDenied (403).
    """
    if not user or not user.is_authenticated:
        raise PermissionDenied("Authentication required.")

    try:
        document = Document.objects.select_related("owner").get(
            pk=document_id,
            status=Document.Status.ACTIVE,
            deleted_at__isnull=True,
        )
    except (Document.DoesNotExist, ValueError, TypeError):
        raise Http404("Document not found.")

    role = get_effective_permission(user, document)
    if role is None:
        # FR-14: Do not reveal document existence or private metadata to unshared users.
        raise Http404("Document not found.")

    if not is_action_allowed(role, action):
        raise PermissionDenied("You do not have permission to perform this action.")

    return document, role
