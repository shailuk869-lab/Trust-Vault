"""
Centralized hash-chained audit service and verification utility (G5, SEC-09).
"""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import uuid
from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from apps.audit.models import AuditLog, GENESIS_HASH


@dataclass
class ChainVerificationResult:
    valid: bool
    total_events: int
    broken_at_id: int | None = None
    reason: str = "OK"
    latest_hash: str = GENESIS_HASH
    anchor_verified: bool | None = None


def build_canonical_payload(
    *,
    actor_id: int | None,
    actor_username: str,
    action: str,
    document_uuid: str | None,
    timestamp_iso: str,
    request_id: str,
    ip_address: str | None,
    metadata: dict,
) -> str:
    """Serialize event fields into a deterministic, canonical JSON string."""
    payload = {
        "actor_id": actor_id,
        "actor_username": actor_username,
        "action": action,
        "document_uuid": document_uuid,
        "timestamp": timestamp_iso,
        "request_id": request_id,
        "ip_address": ip_address,
        "metadata": metadata or {},
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)


def compute_event_hash(previous_hash: str, canonical_payload: str) -> str:
    """Compute SHA-256 chain link hash."""
    raw = f"{previous_hash}|{canonical_payload}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _extract_client_ip(request) -> str | None:
    if request is None:
        return None
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def _write_external_anchor(entry: AuditLog) -> None:
    """Persist latest chain tip hash outside the database for external tamper checks."""
    anchor_path = getattr(settings, "AUDIT_ANCHOR_FILE", None)
    if not anchor_path:
        return
    try:
        path = Path(anchor_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "latest_id": entry.id,
            "latest_hash": entry.event_hash,
            "timestamp": entry.timestamp.isoformat(),
        }
        path.write_text(json.dumps(data, sort_keys=True), encoding="utf-8")
    except OSError:
        pass


def record_audit_event(
    *,
    actor,
    action: str,
    request=None,
    document=None,
    metadata: dict | None = None,
) -> AuditLog:
    """
    Append a tamper-evident AuditLog row linked to the previous event's hash.
    Designed to participate inside the caller's transaction.atomic() block.
    """
    now = timezone.now().replace(microsecond=0)
    actor_id = actor.pk if actor and getattr(actor, "is_authenticated", True) and getattr(actor, "pk", None) else None
    actor_obj = actor if actor_id is not None else None
    actor_username = actor.username if actor_obj is not None else ""
    doc_uuid_str = str(document.id) if document is not None else None
    req_uuid = uuid.uuid4()
    ip_addr = _extract_client_ip(request)
    meta = metadata or {}

    canonical = build_canonical_payload(
        actor_id=actor_id,
        actor_username=actor_username,
        action=action,
        document_uuid=doc_uuid_str,
        timestamp_iso=now.isoformat(),
        request_id=str(req_uuid),
        ip_address=ip_addr,
        metadata=meta,
    )

    with transaction.atomic():
        if connection.vendor == "postgresql":
            # Serialize hash-chain appends across concurrent workers in READ COMMITTED mode.
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_xact_lock(918273645);")
        last_entry = AuditLog.objects.order_by("-id").first()
        prev_hash = last_entry.event_hash if last_entry else GENESIS_HASH
        ev_hash = compute_event_hash(prev_hash, canonical)

        entry = AuditLog.objects.create(
            actor=actor_obj,
            actor_username=actor_username,
            action=action,
            document=document,
            document_uuid=document.id if document is not None else None,
            timestamp=now,
            request_id=req_uuid,
            ip_address=ip_addr,
            metadata=meta,
            canonical_payload=canonical,
            previous_hash=prev_hash,
            event_hash=ev_hash,
        )
        transaction.on_commit(lambda: _write_external_anchor(entry))

    return entry


def verify_audit_chain(*, check_anchor: bool = False) -> ChainVerificationResult:
    """
    Walk the entire AuditLog in ascending ID order and verify:
    1. previous_hash links sequentially from GENESIS_HASH.
    2. canonical_payload matches stored fields.
    3. event_hash matches SHA-256(previous_hash | canonical_payload).
    4. Optional external anchor matches the chain tip.
    """
    events = AuditLog.objects.order_by("id")
    expected_prev = GENESIS_HASH
    count = 0
    latest_id = None

    for ev in events:
        count += 1
        latest_id = ev.id
        if ev.previous_hash != expected_prev:
            return ChainVerificationResult(
                valid=False,
                total_events=count,
                broken_at_id=ev.id,
                reason=f"previous_hash mismatch at event #{ev.id}",
                latest_hash=expected_prev,
            )

        recomputed_payload = build_canonical_payload(
            actor_id=ev.actor_id,
            actor_username=ev.actor_username,
            action=ev.action,
            document_uuid=str(ev.document_uuid) if ev.document_uuid else None,
            timestamp_iso=ev.timestamp.isoformat(),
            request_id=str(ev.request_id),
            ip_address=ev.ip_address,
            metadata=ev.metadata,
        )
        if ev.canonical_payload != recomputed_payload:
            return ChainVerificationResult(
                valid=False,
                total_events=count,
                broken_at_id=ev.id,
                reason=f"canonical_payload altered at event #{ev.id}",
                latest_hash=expected_prev,
            )

        recomputed_hash = compute_event_hash(ev.previous_hash, ev.canonical_payload)
        if ev.event_hash != recomputed_hash:
            return ChainVerificationResult(
                valid=False,
                total_events=count,
                broken_at_id=ev.id,
                reason=f"event_hash mismatch at event #{ev.id}",
                latest_hash=expected_prev,
            )

        expected_prev = ev.event_hash

    anchor_ok = None
    if check_anchor and count > 0:
        anchor_path = getattr(settings, "AUDIT_ANCHOR_FILE", None)
        if anchor_path and Path(anchor_path).exists():
            try:
                anchor = json.loads(Path(anchor_path).read_text(encoding="utf-8"))
                anchor_ok = (
                    anchor.get("latest_id") == latest_id
                    and anchor.get("latest_hash") == expected_prev
                )
                if not anchor_ok:
                    return ChainVerificationResult(
                        valid=False,
                        total_events=count,
                        broken_at_id=latest_id,
                        reason="External audit anchor mismatch (possible chain rewrite or truncation).",
                        latest_hash=expected_prev,
                        anchor_verified=False,
                    )
            except (OSError, ValueError):
                anchor_ok = False

    return ChainVerificationResult(
        valid=True,
        total_events=count,
        broken_at_id=None,
        reason="All audit events verified.",
        latest_hash=expected_prev,
        anchor_verified=anchor_ok,
    )
