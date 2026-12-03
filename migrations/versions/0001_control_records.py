"""control records, versions, relations, audit log

Revision ID: 0001
Revises: 
Create Date: 2026-12-03 19:37:18.209117
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
    op.execute("CREATE SEQUENCE IF NOT EXISTS record_ref_seq")

    op.create_table('audit_log',
    sa.Column('audit_id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('occurred_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('actor', sa.String(length=100), nullable=False),
    sa.Column('action', sa.String(length=30), nullable=False),
    sa.Column('record_id', sa.UUID(), nullable=True),
    sa.Column('version', sa.Integer(), nullable=True),
    sa.Column('reason', sa.Text(), nullable=True),
    sa.Column('approved_by', sa.String(length=100), nullable=True),
    sa.Column('details', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.CheckConstraint("action IN ('create', 'update', 'transition', 'supersede', 'rollback', 'relate')", name='ck_audit_action'),
    sa.PrimaryKeyConstraint('audit_id')
    )
    op.create_index(op.f('ix_audit_log_record_id'), 'audit_log', ['record_id'], unique=False)
    op.create_table('records',
    sa.Column('record_id', sa.UUID(), nullable=False),
    sa.Column('ref', sa.String(length=20), nullable=False),
    sa.Column('record_type', sa.String(length=30), nullable=False),
    sa.Column('title', sa.String(length=300), nullable=False),
    sa.Column('summary', sa.Text(), nullable=False),
    sa.Column('source', sa.String(length=200), nullable=False),
    sa.Column('created_by', sa.String(length=100), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('lifecycle_status', sa.String(length=30), nullable=False),
    sa.Column('validation_status', sa.String(length=30), nullable=False),
    sa.Column('epistemic_status', sa.String(length=30), nullable=False),
    sa.Column('confidence_score', sa.Float(), nullable=False),
    sa.Column('content', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('category', sa.String(length=100), nullable=True),
    sa.Column('project_id', sa.String(length=100), nullable=True),
    sa.Column('source_reference', sa.Text(), nullable=True),
    sa.Column('tags', postgresql.ARRAY(sa.String(length=50)), nullable=False),
    sa.Column('expiry_date', sa.Date(), nullable=True),
    sa.Column('review_date', sa.Date(), nullable=True),
    sa.Column('supersedes_id', sa.UUID(), nullable=True),
    sa.Column('access_level', sa.String(length=20), nullable=False),
    sa.Column('usage_count', sa.Integer(), nullable=False),
    sa.Column('last_accessed', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("access_level IN ('public', 'internal', 'restricted')", name='ck_records_access'),
    sa.CheckConstraint("epistemic_status IN ('raw', 'verified_fact', 'assumption', 'temporary_context', 'operational_rule')", name='ck_records_epistemic'),
    sa.CheckConstraint("lifecycle_status IN ('captured', 'processing', 'validated', 'active', 'under_review', 'superseded', 'archived', 'deleted')", name='ck_records_lifecycle'),
    sa.CheckConstraint("record_type IN ('knowledge', 'decision', 'error', 'lesson', 'context_snapshot')", name='ck_records_type'),
    sa.CheckConstraint("validation_status IN ('unverified', 'auto_validated', 'human_approved', 'rejected')", name='ck_records_validation'),
    sa.CheckConstraint('confidence_score >= 0 AND confidence_score <= 1', name='ck_records_confidence'),
    sa.CheckConstraint('version >= 1', name='ck_records_version'),
    sa.ForeignKeyConstraint(['supersedes_id'], ['records.record_id'], ),
    sa.PrimaryKeyConstraint('record_id'),
    sa.UniqueConstraint('ref')
    )
    op.create_index(op.f('ix_records_category'), 'records', ['category'], unique=False)
    op.create_index(op.f('ix_records_epistemic_status'), 'records', ['epistemic_status'], unique=False)
    op.create_index(op.f('ix_records_lifecycle_status'), 'records', ['lifecycle_status'], unique=False)
    op.create_index(op.f('ix_records_project_id'), 'records', ['project_id'], unique=False)
    op.create_index(op.f('ix_records_record_type'), 'records', ['record_type'], unique=False)
    op.create_table('record_relations',
    sa.Column('source_id', sa.UUID(), nullable=False),
    sa.Column('target_id', sa.UUID(), nullable=False),
    sa.Column('relation_type', sa.String(length=30), nullable=False),
    sa.Column('created_by', sa.String(length=100), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("relation_type IN ('derived_from', 'supersedes', 'used', 'caused_by', 'prevents', 'related_to', 'contradicts')", name='ck_relations_type'),
    sa.CheckConstraint('source_id <> target_id', name='ck_relations_not_self'),
    sa.ForeignKeyConstraint(['source_id'], ['records.record_id'], ),
    sa.ForeignKeyConstraint(['target_id'], ['records.record_id'], ),
    sa.PrimaryKeyConstraint('source_id', 'target_id', 'relation_type')
    )
    op.create_index(op.f('ix_record_relations_target_id'), 'record_relations', ['target_id'], unique=False)
    op.create_table('record_versions',
    sa.Column('version_id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('record_id', sa.UUID(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('snapshot', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('changed_by', sa.String(length=100), nullable=False),
    sa.Column('change_reason', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['record_id'], ['records.record_id'], ),
    sa.PrimaryKeyConstraint('version_id'),
    sa.UniqueConstraint('record_id', 'version', name='uq_record_versions_record_version')
    )
    op.create_index(op.f('ix_record_versions_record_id'), 'record_versions', ['record_id'], unique=False)

    # Append-only enforcement: history and audit can never be edited or removed,
    # even with direct SQL.
    op.execute("""
        CREATE OR REPLACE FUNCTION kms_block_modification() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION '% is append-only: % is not allowed', TG_TABLE_NAME, TG_OP;
        END;
        $$ LANGUAGE plpgsql;
    """)
    for table in ("audit_log", "record_versions"):
        op.execute(f"""
            CREATE TRIGGER {table}_no_update_delete
            BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION kms_block_modification();
        """)
        op.execute(f"""
            CREATE TRIGGER {table}_no_truncate
            BEFORE TRUNCATE ON {table}
            FOR EACH STATEMENT EXECUTE FUNCTION kms_block_modification();
        """)


def downgrade() -> None:
    for table in ("audit_log", "record_versions"):
        op.execute(f"DROP TRIGGER IF EXISTS {table}_no_update_delete ON {table}")
        op.execute(f"DROP TRIGGER IF EXISTS {table}_no_truncate ON {table}")
    op.execute("DROP FUNCTION IF EXISTS kms_block_modification()")
    op.drop_index(op.f('ix_record_versions_record_id'), table_name='record_versions')
    op.drop_table('record_versions')
    op.drop_index(op.f('ix_record_relations_target_id'), table_name='record_relations')
    op.drop_table('record_relations')
    op.drop_index(op.f('ix_records_record_type'), table_name='records')
    op.drop_index(op.f('ix_records_project_id'), table_name='records')
    op.drop_index(op.f('ix_records_lifecycle_status'), table_name='records')
    op.drop_index(op.f('ix_records_epistemic_status'), table_name='records')
    op.drop_index(op.f('ix_records_category'), table_name='records')
    op.drop_table('records')
    op.drop_index(op.f('ix_audit_log_record_id'), table_name='audit_log')
    op.drop_table('audit_log')
    op.execute("DROP SEQUENCE IF EXISTS record_ref_seq")
