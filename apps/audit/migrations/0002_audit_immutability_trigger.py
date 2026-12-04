"""
Database-level append-only triggers for audit_auditlog (PRD Section 5, G5).
Enforces immutability in PostgreSQL and SQLite against UPDATE or DELETE.
"""

from django.db import migrations


def create_immutability_triggers(apps, schema_editor):
    vendor = schema_editor.connection.vendor
    if vendor == "postgresql":
        schema_editor.execute(
            """
            CREATE OR REPLACE FUNCTION prevent_auditlog_mutation()
            RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION 'AuditLog records are append-only and cannot be modified or deleted.';
            END;
            $$ LANGUAGE plpgsql;

            DROP TRIGGER IF EXISTS trg_prevent_auditlog_mutation ON audit_auditlog;
            CREATE TRIGGER trg_prevent_auditlog_mutation
            BEFORE UPDATE OR DELETE ON audit_auditlog
            FOR EACH ROW
            EXECUTE FUNCTION prevent_auditlog_mutation();
            """
        )
    elif vendor == "sqlite":
        schema_editor.execute(
            """
            CREATE TRIGGER IF NOT EXISTS trg_prevent_auditlog_update
            BEFORE UPDATE ON audit_auditlog
            BEGIN
                SELECT RAISE(ABORT, 'AuditLog records are append-only and cannot be updated.');
            END;
            """
        )
        schema_editor.execute(
            """
            CREATE TRIGGER IF NOT EXISTS trg_prevent_auditlog_delete
            BEFORE DELETE ON audit_auditlog
            BEGIN
                SELECT RAISE(ABORT, 'AuditLog records are append-only and cannot be deleted.');
            END;
            """
        )


def drop_immutability_triggers(apps, schema_editor):
    vendor = schema_editor.connection.vendor
    if vendor == "postgresql":
        schema_editor.execute(
            """
            DROP TRIGGER IF EXISTS trg_prevent_auditlog_mutation ON audit_auditlog;
            DROP FUNCTION IF EXISTS prevent_auditlog_mutation();
            """
        )
    elif vendor == "sqlite":
        schema_editor.execute("DROP TRIGGER IF EXISTS trg_prevent_auditlog_update;")
        schema_editor.execute("DROP TRIGGER IF EXISTS trg_prevent_auditlog_delete;")


class Migration(migrations.Migration):
    dependencies = [
        ("audit", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(create_immutability_triggers, drop_immutability_triggers),
    ]
