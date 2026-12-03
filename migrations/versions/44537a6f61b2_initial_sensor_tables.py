##Veritabanının temel yapısını oluşturuyor:
"""initial_sensor_tables

Revision ID: 44537a6f61b2
Revises:
Create Date: 2026-10-29 22:19:13.344246
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Alembic migration identifiers
revision: str = "44537a6f61b2"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Sensör ve ölçüm tablolarını oluşturur."""

    op.create_table(
        "sensors",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("location", sa.String(length=150), nullable=False),
        sa.Column("sensor_type", sa.String(length=50), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )

    op.create_index(
        "ix_sensors_id",
        "sensors",
        ["id"],
        unique=False,
    )

    op.create_table(
        "sensor_measurements",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("sensor_id", sa.Integer(), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(length=20), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "value = value",
            name="ck_measurement_value_not_nan",
        ),
        sa.ForeignKeyConstraint(
            ["sensor_id"],
            ["sensors.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_measurements_sensor_recorded",
        "sensor_measurements",
        ["sensor_id", "recorded_at"],
        unique=False,
    )

    op.create_index(
        "ix_sensor_measurements_recorded_at",
        "sensor_measurements",
        ["recorded_at"],
        unique=False,
    )


def downgrade() -> None:
    """Tabloları kaldırır; bu işlem tablolardaki verileri de siler."""

    op.drop_index(
        "ix_sensor_measurements_recorded_at",
        table_name="sensor_measurements",
    )

    op.drop_index(
        "ix_measurements_sensor_recorded",
        table_name="sensor_measurements",
    )

    op.drop_table("sensor_measurements")

    op.drop_index(
        "ix_sensors_id",
        table_name="sensors",
    )

    op.drop_table("sensors")