
import base64
import csv
import io
import json
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import and_, desc, func, or_, select
from sqlalchemy.orm import Session

from .database import SessionLocal, get_db
from .models import HourlySummary, Sensor, SensorMeasurement
from .schemas import (
    HourlySummaryOut,
    MeasurementOut,
    MeasurementSummary,
    SensorCreate,
    SensorOut,
)


app = FastAPI(
    title="IOT-20 Sensor Data API",
    description=(
        "Sensör verilerinde şema, indeks, sayfalama "
        "ve sorgu süresi ölçümü projesi."
    ),
    version="2.0.0",
)


def ensure_timezone(value: datetime) -> datetime:
    """Saat dilimi olmayan tarihleri UTC kabul eder."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def encode_cursor(recorded_at: datetime, measurement_id: int) -> str:
    """Keyset sayfalama imlecini Base64 biçiminde kodlar."""
    cursor_data = {
        "recorded_at": recorded_at.isoformat(),
        "id": measurement_id,
    }
    raw = json.dumps(cursor_data).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("utf-8")


def decode_cursor(cursor: str) -> tuple[datetime, int]:
    """Keyset sayfalama imlecini çözer."""
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("utf-8"))
        data = json.loads(raw.decode("utf-8"))

        recorded_at = datetime.fromisoformat(data["recorded_at"])
        measurement_id = int(data["id"])

        return ensure_timezone(recorded_at), measurement_id

    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        raise HTTPException(
            status_code=400,
            detail="Geçersiz sayfalama imleci.",
        )


@app.get("/")
def root():
    return {
        "project": "IOT-20 Sensor Data API",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
def health(db: Annotated[Session, Depends(get_db)]):
    try:
        db.execute(select(1))
        return {
            "status": "ok",
            "database": "connected",
        }
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed",
        ) from exc


# ---------------------------------------------------------
# SENSÖR İŞLEMLERİ
# ---------------------------------------------------------

@app.post("/sensors", response_model=SensorOut, status_code=201)
def create_sensor(
    payload: SensorCreate,
    db: Annotated[Session, Depends(get_db)],
):
    existing = db.scalar(
        select(Sensor).where(Sensor.name == payload.name)
    )

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Bu isimde bir sensör zaten var.",
        )

    sensor_data = payload.model_dump(exclude_none=True)

    sensor_data["region"] = payload.region or payload.location
    sensor_data["installed_at"] = (
        payload.installed_at or datetime.now(timezone.utc)
    )

    sensor = Sensor(**sensor_data)

    db.add(sensor)
    db.commit()
    db.refresh(sensor)

    return sensor


@app.get("/sensors", response_model=list[SensorOut])
def list_sensors(
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    statement = (
        select(Sensor)
        .order_by(Sensor.id)
        .limit(limit)
        .offset(offset)
    )

    return list(db.scalars(statement).all())


# ---------------------------------------------------------
# MEVCUT ÖLÇÜM LİSTELEME VE FİLTRELEME
# ---------------------------------------------------------

@app.get("/measurements", response_model=list[MeasurementOut])
def list_measurements(
    db: Annotated[Session, Depends(get_db)],
    sensor_id: int | None = Query(default=None, ge=1),
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
):
    if start_time is not None:
        start_time = ensure_timezone(start_time)

    if end_time is not None:
        end_time = ensure_timezone(end_time)

    if start_time and end_time and start_time > end_time:
        raise HTTPException(
            status_code=400,
            detail="start_time, end_time değerinden sonra olamaz.",
        )

    statement = select(SensorMeasurement)

    if sensor_id is not None:
        statement = statement.where(
            SensorMeasurement.sensor_id == sensor_id
        )

    if start_time is not None:
        statement = statement.where(
            SensorMeasurement.recorded_at >= start_time
        )

    if end_time is not None:
        statement = statement.where(
            SensorMeasurement.recorded_at <= end_time
        )

    statement = (
        statement
        .order_by(
            desc(SensorMeasurement.recorded_at),
            desc(SensorMeasurement.id),
        )
        .limit(limit)
        .offset(offset)
    )

    return list(db.scalars(statement).all())


# ---------------------------------------------------------
# SORGU 1: TEK SENSÖRÜN SON 24 SAATLİK VERİLERİ
# ---------------------------------------------------------

@app.get(
    "/sensors/{sensor_id}/measurements/last-24-hours",
    response_model=list[MeasurementOut],
)
def get_sensor_last_24_hours(
    sensor_id: int,
    db: Annotated[Session, Depends(get_db)],
):
    sensor = db.get(Sensor, sensor_id)

    if sensor is None:
        raise HTTPException(
            status_code=404,
            detail="Sensör bulunamadı.",
        )

    end_time = datetime.now(timezone.utc)
    start_time = end_time - timedelta(hours=24)

    statement = (
        select(SensorMeasurement)
        .where(
            SensorMeasurement.sensor_id == sensor_id,
            SensorMeasurement.recorded_at >= start_time,
            SensorMeasurement.recorded_at <= end_time,
        )
        .order_by(SensorMeasurement.recorded_at)
    )

    return list(db.scalars(statement).all())


# ---------------------------------------------------------
# SORGU 2: BİR BÖLGEDEKİ TÜM SENSÖRLERİN SON ÖLÇÜMLERİ
# ---------------------------------------------------------

@app.get("/regions/{region}/latest-measurements")
def get_latest_measurements_by_region(
    region: str,
    db: Annotated[Session, Depends(get_db)],
):
    ranked_measurements = (
        select(
            SensorMeasurement.id.label("measurement_id"),
            SensorMeasurement.sensor_id.label("sensor_id"),
            SensorMeasurement.value.label("value"),
            SensorMeasurement.unit.label("unit"),
            SensorMeasurement.recorded_at.label("recorded_at"),
            func.row_number()
            .over(
                partition_by=SensorMeasurement.sensor_id,
                order_by=(
                    desc(SensorMeasurement.recorded_at),
                    desc(SensorMeasurement.id),
                ),
            )
            .label("row_number"),
        )
        .join(
            Sensor,
            Sensor.id == SensorMeasurement.sensor_id,
        )
        .where(Sensor.region == region)
        .subquery()
    )

    statement = (
        select(ranked_measurements)
        .where(ranked_measurements.c.row_number == 1)
        .order_by(ranked_measurements.c.sensor_id)
    )

    rows = db.execute(statement).mappings().all()

    return [
        {
            "measurement_id": row["measurement_id"],
            "sensor_id": row["sensor_id"],
            "value": row["value"],
            "unit": row["unit"],
            "recorded_at": row["recorded_at"],
        }
        for row in rows
    ]


# ---------------------------------------------------------
# MEVCUT SENSÖR BAZLI ÖZET
# ---------------------------------------------------------

@app.get(
    "/measurements/summary",
    response_model=list[MeasurementSummary],
)
def measurement_summary(
    db: Annotated[Session, Depends(get_db)],
    start_time: datetime | None = None,
    end_time: datetime | None = None,
):
    if start_time is not None:
        start_time = ensure_timezone(start_time)

    if end_time is not None:
        end_time = ensure_timezone(end_time)

    if start_time and end_time and start_time > end_time:
        raise HTTPException(
            status_code=400,
            detail="Başlangıç tarihi bitiş tarihinden sonra olamaz.",
        )

    statement = select(
        SensorMeasurement.sensor_id.label("sensor_id"),
        func.count(SensorMeasurement.id).label("measurement_count"),
        func.avg(SensorMeasurement.value).label("average_value"),
        func.min(SensorMeasurement.value).label("minimum_value"),
        func.max(SensorMeasurement.value).label("maximum_value"),
    )

    if start_time is not None:
        statement = statement.where(
            SensorMeasurement.recorded_at >= start_time
        )

    if end_time is not None:
        statement = statement.where(
            SensorMeasurement.recorded_at <= end_time
        )

    statement = (
        statement
        .group_by(SensorMeasurement.sensor_id)
        .order_by(SensorMeasurement.sensor_id)
    )

    rows = db.execute(statement).mappings().all()

    return [dict(row) for row in rows]



# ---------------------------------------------------------
# SORGU 3: BİR HAFTALIK SAATLİK ORTALAMALAR
# ---------------------------------------------------------

@app.get("/measurements/hourly-average")
def get_hourly_average(
    db: Annotated[Session, Depends(get_db)],
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    use_preaggregated: bool = False,
):
    if end_time is None:
        end_time = datetime.now(timezone.utc)

    end_time = ensure_timezone(end_time)

    if start_time is None:
        start_time = end_time - timedelta(days=7)
    else:
        start_time = ensure_timezone(start_time)

    if start_time >= end_time:
        raise HTTPException(
            status_code=400,
            detail="Başlangıç tarihi bitiş tarihinden önce olmalıdır.",
        )

    if use_preaggregated:
        statement = (
            select(
                HourlySummary.sensor_id.label("sensor_id"),
                HourlySummary.hour.label("hour"),
                HourlySummary.avg_value.label("average_value"),
                HourlySummary.min_value.label("minimum_value"),
                HourlySummary.max_value.label("maximum_value"),
                HourlySummary.measurement_count.label(
                    "measurement_count"
                ),
            )
            .where(
                HourlySummary.hour >= start_time,
                HourlySummary.hour < end_time,
            )
            .order_by(
                HourlySummary.sensor_id,
                HourlySummary.hour,
            )
        )

    else:
        # date_trunc ifadesini yalnızca bir kez oluşturuyoruz.
        # Böylece SELECT, GROUP BY ve ORDER BY aynı SQL
        # ifadesini kullanıyor.
        hour_expression = func.date_trunc(
            "hour",
            SensorMeasurement.recorded_at,
        )

        statement = (
            select(
                SensorMeasurement.sensor_id.label("sensor_id"),
                hour_expression.label("hour"),
                func.avg(
                    SensorMeasurement.value
                ).label("average_value"),
                func.min(
                    SensorMeasurement.value
                ).label("minimum_value"),
                func.max(
                    SensorMeasurement.value
                ).label("maximum_value"),
                func.count(
                    SensorMeasurement.id
                ).label("measurement_count"),
            )
            .where(
                SensorMeasurement.recorded_at >= start_time,
                SensorMeasurement.recorded_at < end_time,
            )
            .group_by(
                SensorMeasurement.sensor_id,
                hour_expression,
            )
            .order_by(
                SensorMeasurement.sensor_id,
                hour_expression,
            )
        )

    rows = db.execute(statement).mappings().all()

    return [dict(row) for row in rows]



# ---------------------------------------------------------
# SORGU 4: EŞİK DEĞERİNİ AŞAN ÖLÇÜMLER - OFFSET
# ---------------------------------------------------------

##Belirlenen eşik değerini aşan ölçümleri buluyor. limit kaç kayıt getirileceğini, offset kaç kaydın atlanacağını belirliyor.
@app.get("/measurements/threshold")
def get_threshold_measurements(
    threshold: float,
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=100, ge=1, le=10000),
    offset: int = Query(default=0, ge=0),
):
    statement = (
        select(SensorMeasurement)
        .where(SensorMeasurement.value > threshold)
        .order_by(
            desc(SensorMeasurement.recorded_at),
            desc(SensorMeasurement.id),
        )
        .limit(limit)
        .offset(offset)
    )

    rows = db.scalars(statement).all()

    return {
        "threshold": threshold,
        "limit": limit,
        "offset": offset,
        "count": len(rows),
        "data": [
            MeasurementOut.model_validate(row).model_dump()
            for row in rows
        ],
    }


# ---------------------------------------------------------
# SORGU 4: EŞİK DEĞERİNİ AŞAN ÖLÇÜMLER - KEYSET
# ---------------------------------------------------------

@app.get("/measurements/threshold/keyset")
def get_threshold_measurements_keyset(
    threshold: float,
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=100, ge=1, le=10000),
    cursor: str | None = None,
):
    statement = select(SensorMeasurement).where(
        SensorMeasurement.value > threshold
    )

    if cursor:
        cursor_time, cursor_id = decode_cursor(cursor)

        statement = statement.where(
            or_(
                SensorMeasurement.recorded_at < cursor_time,
                and_(
                    SensorMeasurement.recorded_at == cursor_time,
                    SensorMeasurement.id < cursor_id,
                ),
            )
        )

    statement = (
        statement
        .order_by(
            desc(SensorMeasurement.recorded_at),
            desc(SensorMeasurement.id),
        )
        .limit(limit + 1)
    )

    rows = list(db.scalars(statement).all())

    has_more = len(rows) > limit
    page_rows = rows[:limit]

    next_cursor = None

    if has_more and page_rows:
        last_row = page_rows[-1]
        next_cursor = encode_cursor(
            last_row.recorded_at,
            last_row.id,
        )

    return {
        "threshold": threshold,
        "limit": limit,
        "count": len(page_rows),
        "has_more": has_more,
        "next_cursor": next_cursor,
        "data": [
            MeasurementOut.model_validate(row).model_dump()
            for row in page_rows
        ],
    }


# ---------------------------------------------------------
# SORGU 5: İKİ TARİH ARASINDAKİ ÖLÇÜMLERİ CSV OLARAK DIŞA AKTAR
# ---------------------------------------------------------

@app.get("/measurements/export")
def export_measurements(
    start_time: datetime,
    end_time: datetime,
    sensor_id: int | None = Query(default=None, ge=1),
):
    start_time = ensure_timezone(start_time)
    end_time = ensure_timezone(end_time)

    if start_time >= end_time:
        raise HTTPException(
            status_code=400,
            detail="Başlangıç tarihi bitiş tarihinden önce olmalıdır.",
        )

    def generate_csv():
        db = SessionLocal()

        try:
            output = io.StringIO()
            writer = csv.writer(output)

            writer.writerow([
                "id",
                "sensor_id",
                "value",
                "unit",
                "recorded_at",
            ])

            yield output.getvalue()
            output.seek(0)
            output.truncate(0)

            statement = (
                select(
                    SensorMeasurement.id,
                    SensorMeasurement.sensor_id,
                    SensorMeasurement.value,
                    SensorMeasurement.unit,
                    SensorMeasurement.recorded_at,
                )
                .where(
                    SensorMeasurement.recorded_at >= start_time,
                    SensorMeasurement.recorded_at <= end_time,
                )
                .order_by(SensorMeasurement.recorded_at)
                .execution_options(stream_results=True)
            )

            if sensor_id is not None:
                statement = statement.where(
                    SensorMeasurement.sensor_id == sensor_id
                )

            result = db.execute(statement).yield_per(5000)

            for row in result:
                writer.writerow([
                    row.id,
                    row.sensor_id,
                    row.value,
                    row.unit,
                    row.recorded_at.isoformat(),
                ])

                yield output.getvalue()
                output.seek(0)
                output.truncate(0)

        finally:
            db.close()

    filename = "sensor_measurements.csv"

    return StreamingResponse(
        generate_csv(),
        media_type="text/csv",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{filename}"'
            )
        },
    )
