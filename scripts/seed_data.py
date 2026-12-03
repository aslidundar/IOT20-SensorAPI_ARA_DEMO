import random
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.models import Sensor, SensorMeasurement

SENSOR_COUNT = 20
MEASUREMENTS_PER_SENSOR = 5000  # Toplam 100.000 ölçüm


def main():
    Base.metadata.create_all(bind=engine)
    random.seed(42)
    now = datetime.now(timezone.utc)

    with SessionLocal() as db:
        sensors = list(db.scalars(select(Sensor).order_by(Sensor.id)).all())
        if not sensors:
            for number in range(1, SENSOR_COUNT + 1):
                sensor = Sensor(
                    name=f"sensor-{number:03d}",
                    location=f"Bolge-{(number - 1) % 5 + 1}",
                    sensor_type="temperature" if number % 2 else "humidity",
                )
                db.add(sensor)
            db.commit()
            sensors = list(db.scalars(select(Sensor).order_by(Sensor.id)).all())

        existing_count = db.query(SensorMeasurement).count()
        if existing_count:
            print(f"Veritabanında zaten {existing_count} ölçüm var. Yeni ölçüm eklenmedi.")
            return

        batch = []
        total = 0
        for sensor in sensors:
            unit = "C" if sensor.sensor_type == "temperature" else "%"
            for index in range(MEASUREMENTS_PER_SENSOR):
                recorded_at = now - timedelta(minutes=index)
                if sensor.sensor_type == "temperature":
                    value = round(random.uniform(15, 35), 2)
                else:
                    value = round(random.uniform(25, 85), 2)

                batch.append(
                    SensorMeasurement(
                        sensor_id=sensor.id,
                        value=value,
                        unit=unit,
                        recorded_at=recorded_at,
                    )
                )
                if len(batch) >= 5000:
                    db.add_all(batch)
                    db.commit()
                    total += len(batch)
                    batch.clear()
                    print(f"Eklenen ölçüm: {total}")

        if batch:
            db.add_all(batch)
            db.commit()
            total += len(batch)

        print(f"Tamamlandı. Eklenen ölçüm sayısı: {total}")


if __name__ == "__main__":
    main()
