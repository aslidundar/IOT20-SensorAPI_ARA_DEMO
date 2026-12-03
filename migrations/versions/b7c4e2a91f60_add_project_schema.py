##Mevcut yapıyı geliştiriyor
"""Add project schema fields and hourly summaries.

Revision ID: b7c4e2a91f60
Revises: 44537a6f61b2
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b7c4e2a91f60"
down_revision: Union[str, Sequence[str], None] = "44537a6f61b2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Mevcut verileri koruyarak proje şemasını geliştirir."""

    # 1. Sensörlere yeni alanları geçici olarak NULL kabul ederek ekle.
    op.add_column(
        "sensors",
        sa.Column("region", sa.String(length=150), nullable=True),
    )

    op.add_column(
        "sensors",
        sa.Column(
            "installed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    # 2. Eski alanlardaki bilgileri yeni alanlara aktar.
    op.execute("""
        UPDATE sensors
        SET
            region = location,
            installed_at = created_at
    """)

    # 3. Yeni alanları zorunlu hâle getir.
    op.alter_column(
        "sensors",
        "region",
        existing_type=sa.String(length=150),
        nullable=False,
    )

    op.alter_column(
        "sensors",
        "installed_at",
        existing_type=sa.DateTime(timezone=True),
        nullable=False,
    )

    # 4. Bölge sorgularında kullanılacak indeks.
    op.create_index(
        "ix_sensors_region",
        "sensors",
        ["region"],
        unique=False,
    )

    # 5. Saatlik özet tablosunu oluştur.
    op.create_table(
        "hourly_summaries",
        sa.Column("sensor_id", sa.Integer(), nullable=False),
        sa.Column(
            "hour",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column("min_value", sa.Float(), nullable=False),
        sa.Column("max_value", sa.Float(), nullable=False),
        sa.Column("avg_value", sa.Float(), nullable=False),
        sa.Column("measurement_count", sa.BigInteger(), nullable=False),

        sa.PrimaryKeyConstraint(
            "sensor_id",
            "hour",
            name="pk_hourly_summaries",
        ),

        sa.ForeignKeyConstraint(
            ["sensor_id"],
            ["sensors.id"],
            ondelete="CASCADE",
        ),

        sa.CheckConstraint(
            "measurement_count >= 0",
            name="ck_hourly_summaries_count",
        ),
    )

    # 6. Tarih aralığına göre özet sorguları için indeks.
    op.create_index(
        "ix_hourly_summaries_hour",
        "hourly_summaries",
        ["hour"],
        unique=False,
    )


def downgrade() -> None:
    """Eklenen yapıları geri alır.

    DİKKAT: Bu downgrade mevcut sensör alanlarını kaldırır.
    Proje veritabanında çalıştırılmamalıdır.
    """

    op.drop_index(
        "ix_hourly_summaries_hour",
        table_name="hourly_summaries",
    )

    op.drop_table("hourly_summaries")

    op.drop_index(
        "ix_sensors_region",
        table_name="sensors",
    )

    op.drop_column("sensors", "installed_at")
    op.drop_column("sensors", "region")
