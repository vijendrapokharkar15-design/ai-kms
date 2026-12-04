"""retrieval: embeddings, full-text search column, conflict review items

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-04
"""
from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

EMBEDDING_DIM = 1536  # text-embedding-3-small


def upgrade() -> None:
    # One embedding per record (its current version). Derived index data, rebuilt on content change.
    op.create_table(
        "record_embeddings",
        sa.Column("record_id", sa.UUID(), sa.ForeignKey("records.record_id"), primary_key=True),
        sa.Column("record_version", sa.Integer(), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("embedding", Vector(EMBEDDING_DIM), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.execute(
        "CREATE INDEX ix_record_embeddings_hnsw ON record_embeddings "
        "USING hnsw (embedding vector_cosine_ops)"
    )

    # Keyword search: a generated tsvector over title, summary and body.
    op.execute("""
        ALTER TABLE records ADD COLUMN search_tsv tsvector
        GENERATED ALWAYS AS (
            to_tsvector('english',
                coalesce(title, '') || ' ' || coalesce(summary, '') || ' ' || coalesce(content->>'body', ''))
        ) STORED
    """)
    op.execute("CREATE INDEX ix_records_search_tsv ON records USING gin (search_tsv)")

    # Conflict candidates waiting for a human decision.
    op.create_table(
        "review_items",
        sa.Column("review_id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("older_record_id", sa.UUID(), sa.ForeignKey("records.record_id"), nullable=False),
        sa.Column("newer_record_id", sa.UUID(), sa.ForeignKey("records.record_id"), nullable=False),
        sa.Column("similarity", sa.Float(), nullable=True),
        sa.Column("signal", sa.String(40), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("decided_by", sa.String(100), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decision_note", sa.Text(), nullable=True),
        sa.CheckConstraint("status IN ('pending', 'approved', 'rejected', 'resolved')", name="ck_review_status"),
        sa.CheckConstraint("kind IN ('supersede_candidate')", name="ck_review_kind"),
        sa.CheckConstraint("older_record_id <> newer_record_id", name="ck_review_not_self"),
        sa.UniqueConstraint("kind", "older_record_id", "newer_record_id", name="uq_review_pair"),
    )
    op.create_index("ix_review_items_status", "review_items", ["status"])


def downgrade() -> None:
    op.drop_index("ix_review_items_status", table_name="review_items")
    op.drop_table("review_items")
    op.execute("DROP INDEX IF EXISTS ix_records_search_tsv")
    op.execute("ALTER TABLE records DROP COLUMN IF EXISTS search_tsv")
    op.execute("DROP INDEX IF EXISTS ix_record_embeddings_hnsw")
    op.drop_table("record_embeddings")
