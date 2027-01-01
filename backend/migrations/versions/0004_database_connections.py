"""Conexiones a bases propias"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "database_connections",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("host", sa.String(255), nullable=False),
        sa.Column("port", sa.Integer(), nullable=False),
        sa.Column("database", sa.String(63), nullable=False),
        sa.Column("username", sa.String(63), nullable=False),
        sa.Column("password_encrypted", sa.Text(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.PrimaryKeyConstraint("id", name="pk_database_connections"),
        sa.UniqueConstraint("user_id", "name", name="uq_database_connections_user_id"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_database_connections_user_id",
            ondelete="CASCADE",
        ),
    )
    op.add_column("conversations", sa.Column("connection_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_conversations_connection_id",
        "conversations",
        "database_connections",
        ["connection_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_conversations_connection_id", "conversations", ["connection_id"])


def downgrade() -> None:
    # Sin la columna, esas conversaciones pasarían por ser de la demo
    op.execute("DELETE FROM conversations WHERE connection_id IS NOT NULL")
    op.drop_column("conversations", "connection_id")
    op.drop_table("database_connections")
