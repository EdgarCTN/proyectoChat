"""Tablas de demostración de ventas"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA sales")
    op.create_table(
        "customers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("city", sa.String(60), nullable=False),
        sa.Column("registered_on", sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_customers"),
        schema="sales",
    )
    op.create_table(
        "products",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("category", sa.String(60), nullable=False),
        sa.Column("unit_price", sa.Numeric(10, 2), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_products"),
        sa.UniqueConstraint("name", name="uq_products_name"),
        sa.CheckConstraint("unit_price > 0", name=op.f("ck_products_price_positive")),
        schema="sales",
    )
    op.create_table(
        "orders",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("ordered_on", sa.Date(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_orders"),
        sa.ForeignKeyConstraint(
            ["customer_id"], ["sales.customers.id"], name="fk_orders_customer_id"
        ),
        sa.CheckConstraint(
            "status IN ('completed', 'cancelled')", name=op.f("ck_orders_status_valid")
        ),
        schema="sales",
    )
    op.create_table(
        "order_items",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.Numeric(10, 2), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_order_items"),
        sa.ForeignKeyConstraint(["order_id"], ["sales.orders.id"], name="fk_order_items_order_id"),
        sa.ForeignKeyConstraint(
            ["product_id"], ["sales.products.id"], name="fk_order_items_product_id"
        ),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_order_items_quantity_positive")),
        schema="sales",
    )
    op.create_index("ix_orders_customer_id", "orders", ["customer_id"], schema="sales")
    op.create_index("ix_orders_ordered_on", "orders", ["ordered_on"], schema="sales")
    op.create_index("ix_order_items_order_id", "order_items", ["order_id"], schema="sales")
    op.create_index("ix_order_items_product_id", "order_items", ["product_id"], schema="sales")


def downgrade() -> None:
    for table in ("order_items", "orders", "products", "customers"):
        op.drop_table(table, schema="sales")
    op.execute("DROP SCHEMA sales")
