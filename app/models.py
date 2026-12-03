
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

##SENSÖR TABLOSU
class Sensor(Base):
    __tablename__ = "sensors"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        unique=True,
    )

    # Eski alan: geriye dönük uyumluluk için korunuyor.
    location: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    sensor_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    # Eski alan: geriye dönük uyumluluk için korunuyor.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Yeni alanlar.
    region: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    installed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    measurements: Mapped[list["SensorMeasurement"]] = relationship(
        back_populates="sensor",
        cascade="all, delete-orphan",
    )

    hourly_summaries: Mapped[list["HourlySummary"]] = relationship(
        back_populates="sensor",
        passive_deletes=True,
    )

##ÖLÇÜM TABLOSU
class SensorMeasurement(Base):
    __tablename__ = "sensor_measurements"

    __table_args__ = (
        CheckConstraint(
            "value = value",
            name="ck_measurement_value_not_nan",
        ),
        ##sensör kimliği ve ölçüm zamanına göre arama yaparken kullanılabilecek birleşik B-tree indeksidir.
        Index(
            "ix_measurements_sensor_recorded",
            "sensor_id",
            "recorded_at",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    sensor_id: Mapped[int] = mapped_column(
        ForeignKey("sensors.id", ondelete="CASCADE"),
        nullable=False,
    )

    value: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    unit: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    sensor: Mapped["Sensor"] = relationship(
        back_populates="measurements",
    )

##Saatlik özet tablosu
class HourlySummary(Base):
    __tablename__ = "hourly_summaries"

    __table_args__ = (
        CheckConstraint(
            "measurement_count >= 0",
            name="ck_hourly_summaries_count",
        ),
        Index(
            "ix_hourly_summaries_hour",
            "hour",
        ),
    )

    sensor_id: Mapped[int] = mapped_column(
        ForeignKey("sensors.id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
    )

    hour: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        primary_key=True,
        nullable=False,
    )

    min_value: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    max_value: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    avg_value: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    measurement_count: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    sensor: Mapped["Sensor"] = relationship(
        back_populates="hourly_summaries",
    )
