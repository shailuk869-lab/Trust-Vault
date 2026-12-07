"""
Document management and protected streaming views (Phases 3 & 5).
Every view and download request authenticates, re-authorizes, audits, and streams
directly from private storage with no public or presigned URLs (Section 7).
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.core.permissions import DocumentAction, authorize_document_action
from apps.documents.forms import DocumentUploadForm
from apps.documents.models import Document
from apps.documents.storage import PrivateStorageError, generate_opaque_storage_key, get_private_storage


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
def my_documents_view(request):
    """List paginated active documents owned by the authenticated user (FR-04)."""
    qs = (
        Document.objects.filter(
            owner=request.user,
            status=Document.Status.ACTIVE,
            deleted_at__isnull=True,
        )
        .select_related("owner")
        .prefetch_related("permissions__user")
        .order_by("-created_at")
    )

    paginator = Paginator(qs, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "documents/my_documents.html",
        {"page_obj": page_obj, "total_count": qs.count()},
    )


@login_required
def upload_document_view(request):
    """Validate and store an uploaded document in private storage under an opaque key (FR-03)."""
    if request.method == "POST":
        form = DocumentUploadForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file = form.cleaned_data["file"]
            safe_name, canonical_mime, size_bytes, checksum = form.validated_metadata
            storage_key = generate_opaque_storage_key()
            storage = get_private_storage()

            try:
                storage.save(storage_key, uploaded_file)
            except PrivateStorageError:
                messages.error(request, "Unable to store document securely. Please try again.")
                return render(request, "documents/upload.html", {"form": form})

            try:
                with transaction.atomic():
                    doc = Document.objects.create(
                        owner=request.user,
                        original_filename=safe_name,
                        storage_key=storage_key,
                        content_type=canonical_mime,
                        size_bytes=size_bytes,
                        checksum=checksum,
                    )
                    _safe_audit_log(
                        actor=request.user,
                        action="DOCUMENT_UPLOAD",
                        request=request,
                        document=doc,
                        metadata={
                            "filename": doc.original_filename,
                            "content_type": doc.content_type,
                            "size_bytes": doc.size_bytes,
                        },
                    )
            except Exception:
                try:
                    storage.delete(storage_key)
                except PrivateStorageError:
                    pass
                raise

            messages.success(request, f'"{doc.original_filename}" uploaded securely to private storage.')
            return redirect("documents:my_documents")
    else:
        form = DocumentUploadForm()

    return render(request, "documents/upload.html", {"form": form})


@login_required
def document_detail_view(request, document_id):
    """Inspect metadata and available actions for an authorized document (FR-04, FR-07)."""
    document, role = authorize_document_action(
        request.user, document_id, DocumentAction.VIEW
    )
    active_shares = []
    if role == "OWNER":
        try:
            from apps.sharing.models import DocumentPermission

            active_shares = (
                DocumentPermission.objects.filter(document=document)
                .select_related("user", "granted_by")
                .order_by("-created_at")
            )
        except ImportError:
            active_shares = []

    return render(
        request,
        "documents/detail.html",
        {
            "document": document,
            "effective_role": role,
            "is_owner": role == "OWNER",
            "can_download": role in {"OWNER", "DOWNLOAD"},
            "active_shares": active_shares,
        },
    )


@login_required
def viewer_view(request, document_id):
    """Render the in-app Bootstrap document viewer after authorization (FR-07)."""
    document, role = authorize_document_action(
        request.user, document_id, DocumentAction.VIEW
    )

    preview_kind = "unsupported"
    text_preview = None
    if document.content_type == "application/pdf":
        preview_kind = "pdf"
    elif document.content_type in {"image/png", "image/jpeg"}:
        preview_kind = "image"
    elif document.content_type in {"text/plain", "text/csv"}:
        preview_kind = "text"
        storage = get_private_storage()
        try:
            with storage.open_stream(document.storage_key) as stream:
                raw = stream.read(512 * 1024)  # Cap preview at 512 KB in viewer
                text_preview = raw.decode("utf-8", errors="replace")
            _safe_audit_log(
                actor=request.user,
                action="DOCUMENT_VIEW",
                request=request,
                document=document,
                metadata={"mode": "text_viewer", "role": role},
            )
        except PrivateStorageError:
            raise Http404("Document content is unavailable.")

    return render(
        request,
        "documents/viewer.html",
        {
            "document": document,
            "effective_role": role,
            "is_owner": role == "OWNER",
            "can_download": role in {"OWNER", "DOWNLOAD"},
            "preview_kind": preview_kind,
            "text_preview": text_preview,
        },
    )


@login_required
def stream_view_document(request, document_id):
    """
    Authorized inline stream for previewing PDF/image/text bytes (FR-07, G1, G2).
    Re-checks permission on every request and sets strict no-cache + nosniff headers.
    """
    document, role = authorize_document_action(
        request.user, document_id, DocumentAction.VIEW
    )
    storage = get_private_storage()
    try:
        stream = storage.open_stream(document.storage_key)
    except PrivateStorageError:
        raise Http404("Document content is unavailable.")

    _safe_audit_log(
        actor=request.user,
        action="DOCUMENT_VIEW",
        request=request,
        document=document,
        metadata={"mode": "inline_stream", "role": role},
    )

    response = FileResponse(
        stream,
        as_attachment=False,
        filename=document.original_filename,
        content_type=document.content_type,
    )
    response["Content-Disposition"] = f'inline; filename="{document.original_filename}"'
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
    response["Pragma"] = "no-cache"
    return response


@login_required
def download_document_view(request, document_id):
    """
    Authorized file download endpoint (FR-08, G2, G3).
    VIEW recipients are strictly denied with 403 by backend authorization.
    """
    try:
        document, role = authorize_document_action(
            request.user, document_id, DocumentAction.DOWNLOAD
        )
    except PermissionDenied:
        # Log denied download attempt for audit visibility if document exists
        doc_obj = Document.objects.filter(pk=document_id, status=Document.Status.ACTIVE).first()
        _safe_audit_log(
            actor=request.user,
            action="ACCESS_DENIED",
            request=request,
            document=doc_obj,
            metadata={"attempted_action": "DOWNLOAD"},
        )
        raise

    storage = get_private_storage()
    try:
        stream = storage.open_stream(document.storage_key)
    except PrivateStorageError:
        raise Http404("Document content is unavailable.")

    _safe_audit_log(
        actor=request.user,
        action="DOCUMENT_DOWNLOAD",
        request=request,
        document=document,
        metadata={"role": role, "size_bytes": document.size_bytes},
    )

    response = FileResponse(
        stream,
        as_attachment=True,
        filename=document.original_filename,
        content_type=document.content_type,
    )
    response["Content-Disposition"] = f'attachment; filename="{document.original_filename}"'
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
    response["Pragma"] = "no-cache"
    return response


@login_required
@require_POST
def delete_document_view(request, document_id):
    """Owner-only soft delete + removal of private storage bytes (FR-10, G4)."""
    try:
        document, _ = authorize_document_action(
            request.user, document_id, DocumentAction.DELETE
        )
    except PermissionDenied:
        doc_obj = Document.objects.filter(pk=document_id, status=Document.Status.ACTIVE).first()
        _safe_audit_log(
            actor=request.user,
            action="ACCESS_DENIED",
            request=request,
            document=doc_obj,
            metadata={"attempted_action": "DELETE"},
        )
        raise

    storage = get_private_storage()
    filename = document.original_filename

    with transaction.atomic():
        document.status = Document.Status.DELETED
        document.deleted_at = timezone.now()
        document.save(update_fields=["status", "deleted_at"])
        _safe_audit_log(
            actor=request.user,
            action="DOCUMENT_DELETE",
            request=request,
            document=document,
            metadata={"filename": filename},
        )
        transaction.on_commit(lambda: _safe_delete_bytes(storage, document.storage_key))

    messages.success(request, f'"{filename}" has been deleted.')
    return redirect("documents:my_documents")


def _safe_delete_bytes(storage, storage_key: str) -> None:
    try:
        storage.delete(storage_key)
    except PrivateStorageError:
        pass
