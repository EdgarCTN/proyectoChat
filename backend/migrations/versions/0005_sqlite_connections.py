"""Conexiones SQLite"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

TABLE = "database_connections"
NETWORK = (
    ("host", sa.String(255)),
    ("port", sa.Integer()),
    ("database", sa.String(63)),
    ("username", sa.String(63)),
    ("password_encrypted", sa.Text()),
)


def upgrade() -> None:
    op.add_column(
        TABLE, sa.Column("engine", sa.String(10), nullable=False, server_default="postgresql")
    )
    op.add_column(TABLE, sa.Column("filename", sa.String(40), nullable=True))
    for name, type_ in NETWORK:
        op.alter_column(TABLE, name, existing_type=type_, nullable=True)


def downgrade() -> None:
    op.execute("DELETE FROM database_connections WHERE engine = 'sqlite'")
    for name, type_ in NETWORK:
        op.alter_column(TABLE, name, existing_type=type_, nullable=False)
    op.drop_column(TABLE, "filename")
    op.drop_column(TABLE, "engine")
