"""
Management command to verify the tamper-evident AuditLog hash chain (G5).
"""

from django.core.management.base import BaseCommand, CommandError
from apps.audit.services import verify_audit_chain


class Command(BaseCommand):
    help = "Verify the integrity of the TrustVault AuditLog hash chain."

    def add_arguments(self, parser):
        parser.add_argument(
            "--check-anchor",
            action="store_true",
            help="Also compare the latest hash against the external anchor file.",
        )

    def handle(self, *args, **options):
        result = verify_audit_chain(check_anchor=options["check_anchor"])
        if not result.valid:
            raise CommandError(
                f"AUDIT INTEGRITY FAILURE at event #{result.broken_at_id}: {result.reason}"
            )
        self.stdout.write(
            self.style.SUCCESS(
                f"Audit chain verified ({result.total_events} events). Tip hash: {result.latest_hash}"
            )
        )
