import argparse
import sys
from pathlib import Path
from datetime import datetime, timedelta

# Projenin ana klasörünü Python modül arama yoluna ekle.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import text
from app.database import engine

# ============================================================
# IOT-20 PROJESİ - 10 MİLYON ÖLÇÜM VERİSİ ÜRETİMİ
# ============================================================

TOTAL_SENSORS = 100
READINGS_PER_SENSOR = 100_800  # 70 gün x 24 saat x 60 dakika

EXPECTED_CURRENT_SENSORS = 20
EXPECTED_CURRENT_MEASUREMENTS = 100_000
EXPECTED_TEST_SENSORS = 2
EXPECTED_READINGS_PER_OLD_SENSOR = 5_000

BASE_TIME = datetime.fromisoformat(
    "2026-09-01T03:28:14.124992+03:00"
)

def get_database_state(conn):
    """Veritabanındaki mevcut üretim sensörlerini ve ölçümleri okur."""

    sensors = conn.execute(text("""
        SELECT
            s.id,
            s.name,
            s.region,
            s.sensor_type,
            COUNT(m.id) AS measurement_count,
            MIN(m.recorded_at) AS first_reading,
            MAX(m.recorded_at) AS last_reading
        FROM sensors s
        LEFT JOIN sensor_measurements m
            ON m.sensor_id = s.id
        WHERE s.name ~ '^sensor-[0-9]{3}$'
        GROUP BY
            s.id,
            s.name,
            s.region,
            s.sensor_type
        ORDER BY s.name
    """)).mappings().all()

    test_sensor_count = conn.execute(text("""
        SELECT COUNT(*)
        FROM sensors
        WHERE name LIKE 'Test Sensor %'
    """)).scalar_one()

    measurement_count = conn.execute(text("""
        SELECT COUNT(*)
        FROM sensor_measurements
    """)).scalar_one()

    duplicate_count = conn.execute(text("""
        SELECT COUNT(*)
        FROM (
            SELECT sensor_id, recorded_at
            FROM sensor_measurements
            GROUP BY sensor_id, recorded_at
            HAVING COUNT(*) > 1
        ) AS duplicates
    """)).scalar_one()

    return (
        sensors,
        test_sensor_count,
        measurement_count,
        duplicate_count
    )


def validate_current_database(
    sensors,
    test_sensor_count,
    measurement_count,
    duplicate_count
):
    """Beklenmeyen veritabanı durumunda işlemi durdurur."""

    if len(sensors) != EXPECTED_CURRENT_SENSORS:
        raise RuntimeError(
            f"20 üretim sensörü bekleniyordu. Bulunan: {len(sensors)}"
        )

    if test_sensor_count != EXPECTED_TEST_SENSORS:
        raise RuntimeError(
            f"2 test sensörü bekleniyordu. Bulunan: {test_sensor_count}"
        )

    if measurement_count != EXPECTED_CURRENT_MEASUREMENTS:
        raise RuntimeError(
            f"100.000 ölçüm bekleniyordu. Bulunan: {measurement_count}"
        )

    if duplicate_count != 0:
        raise RuntimeError(
            f"Mükerrer sensör-zaman kaydı bulundu: {duplicate_count}"
        )

    expected_names = {
        f"sensor-{number:03d}"
        for number in range(1, 21)
    }

    actual_names = {sensor["name"] for sensor in sensors}

    if actual_names != expected_names:
        raise RuntimeError(
            "Mevcut sensör isimleri beklenen sensor-001 ... "
            "sensor-020 düzeniyle uyuşmuyor."
        )

    for sensor in sensors:
        if sensor["measurement_count"] != EXPECTED_READINGS_PER_OLD_SENSOR:
            raise RuntimeError(
                f'{sensor["name"]} için 5.000 ölçüm bulunamadı.'
            )

        if sensor["first_reading"] is None:
            raise RuntimeError(
                f'{sensor["name"]} sensörünün ölçüm kaydı yok.'
            )

        duration = (
            sensor["last_reading"] - sensor["first_reading"]
        ).total_seconds()

        expected_duration = (
            EXPECTED_READINGS_PER_OLD_SENSOR - 1
        ) * 60

        if duration != expected_duration:
            raise RuntimeError(
                f'{sensor["name"]} ölçümlerinin zaman aralığı '
                "60 saniyelik düzenle uyuşmuyor."
            )

        base_time = BASE_TIME
    end_time = base_time + timedelta(days=70)

    for sensor in sensors:
        for reading_time in (
            sensor["first_reading"],
            sensor["last_reading"]
        ):
            elapsed = (reading_time - base_time).total_seconds()

            if elapsed < 0 or elapsed >= 70 * 24 * 60 * 60:
                raise RuntimeError(
                    f'{sensor["name"]} ölçümü 70 günlük aralığın dışında.'
                )

            if elapsed % 60 != 0:
                raise RuntimeError(
                    f'{sensor["name"]} ölçüm zamanı dakika düzenine uymuyor.'
                )

    return base_time


def show_plan(sensors, test_sensor_count, measurement_count, base_time):
    """Eklenecek sensör ve ölçüm sayısını hesaplar."""

    existing_names = {
        sensor["name"]
        for sensor in sensors
    }

    new_sensor_count = sum(
        1
        for number in range(1, TOTAL_SENSORS + 1)
        if f"sensor-{number:03d}" not in existing_names
    )

    additions_for_existing = sum(
        READINGS_PER_SENSOR - sensor["measurement_count"]
        for sensor in sensors
    )

    additions_for_new = (
        new_sensor_count * READINGS_PER_SENSOR
    )

    total_additions = (
        additions_for_existing + additions_for_new
    )

    print("\n========== VERİ ÜRETİM PLANI ==========")
    print(f"Mevcut üretim sensörü       : {len(sensors)}")
    print(f"Eklenecek üretim sensörü    : {new_sensor_count}")
    print(f"Korunacak test sensörü      : {test_sensor_count}")
    print(f"Mevcut toplam ölçüm         : {measurement_count:,}")
    print(f"Mevcut sensörlere eklenecek : {additions_for_existing:,}")
    print(f"Yeni sensörlere eklenecek   : {additions_for_new:,}")
    print(f"Toplam eklenecek ölçüm      : {total_additions:,}")
    print(
        "Nihai üretim ölçümü        : "
        f"{TOTAL_SENSORS * READINGS_PER_SENSOR:,}"
    )
    print(f"Her sensörde hedef          : {READINGS_PER_SENSOR:,}")
    print(f"Başlangıç zamanı            : {base_time}")
    print(f"Bitiş zamanı (hariç)        : {base_time + timedelta(days=70)}")
    print("Ölçüm aralığı               : 60 saniye")
    print("Bölgeler                    : Bolge-1 ... Bolge-5")
    print("Mevcut ölçümler             : KORUNACAK")
    print("Test sensörleri             : KORUNACAK")
    print("========================================\n")


def create_new_sensors(conn):
    """Eksik olan sensor-021 ... sensor-100 kayıtlarını oluşturur."""

    conn.execute(text("""
        INSERT INTO sensors (
            name,
            location,
            sensor_type,
            created_at,
            region,
            installed_at
        )
        SELECT
            'sensor-' || LPAD(n::text, 3, '0'),
            'Bolge-' || (((n - 1) % 5) + 1)::text,
            CASE
                WHEN n % 2 = 1 THEN 'temperature'
                ELSE 'humidity'
            END,
            NOW(),
            'Bolge-' || (((n - 1) % 5) + 1)::text,
                        TIMESTAMPTZ '2026-09-01 03:28:14.124992+03:00'
        FROM generate_series(21, 100) AS n
        WHERE NOT EXISTS (
            SELECT 1
            FROM sensors s
            WHERE s.name = 'sensor-' || LPAD(n::text, 3, '0')
        )
    """))


def generate_measurements(conn):
    """
    Her üretim sensörünü 100.800 ölçüme tamamlar.

    Eski sensörlerin mevcut 5.000 kaydı korunur.
    Eksik dakikalar tamamlanır.
    Yeni sensörlere 100.800 ölçüm eklenir.
    """

    conn.execute(text("""
                WITH base AS (
            SELECT TIMESTAMPTZ
                '2026-09-01 03:28:14.124992+03:00'
                AS base_time
        ),

        production_sensors AS (
                        SELECT
                s.id,
                s.sensor_type
            FROM sensors s
            WHERE s.name ~ '^sensor-[0-9]{3}$'
              AND s.name BETWEEN 'sensor-001' AND 'sensor-100'
        ),

        generated_times AS (
            SELECT
                s.id AS sensor_id,
                s.sensor_type,
                g.minute_index,
                b.base_time
                    + g.minute_index * INTERVAL '1 minute'
                    AS recorded_at
            FROM production_sensors s
            CROSS JOIN base b
                        CROSS JOIN LATERAL generate_series(
                0,
                100799
            ) AS g(minute_index)
        )

        INSERT INTO sensor_measurements (
            sensor_id,
            value,
            unit,
            recorded_at
        )

        SELECT
            g.sensor_id,

            CASE
                WHEN g.sensor_type = 'temperature' THEN
                    25.0
                    + 7.0 * SIN(
                        (g.minute_index::double precision / 60.0) * 0.1
                        + g.sensor_id::double precision
                    )
                    + (
                        MOD(
                            g.sensor_id::bigint * 7919
                            + g.minute_index::bigint * 104729,
                            1000
                        )::double precision / 1000.0 - 0.5
                    ) * 2.0

                ELSE
                    55.0
                    + 20.0 * SIN(
                        (g.minute_index::double precision / 60.0) * 0.1
                        + g.sensor_id::double precision
                    )
                    + (
                        MOD(
                            g.sensor_id::bigint * 7919
                            + g.minute_index::bigint * 104729,
                            1000
                        )::double precision / 1000.0 - 0.5
                    ) * 4.0
            END,

            CASE
                WHEN g.sensor_type = 'temperature' THEN 'C'
                ELSE '%'
            END,

            g.recorded_at

        FROM generated_times g

        WHERE NOT EXISTS (
            SELECT 1
            FROM sensor_measurements existing
            WHERE existing.sensor_id = g.sensor_id
              AND existing.recorded_at = g.recorded_at
        )
    """))


def verify_result(conn):
    """Üretim sonrasında sensör ve ölçüm sayılarını doğrular."""

    result = conn.execute(text("""
        SELECT
            COUNT(*) AS sensor_count,
            MIN(reading_count) AS min_readings,
            MAX(reading_count) AS max_readings,
            SUM(reading_count) AS total_readings
        FROM (
            SELECT
                s.id,
                COUNT(m.id) AS reading_count
            FROM sensors s
            LEFT JOIN sensor_measurements m
                ON m.sensor_id = s.id
            WHERE s.name ~ '^sensor-[0-9]{3}$'
              AND s.name BETWEEN 'sensor-001' AND 'sensor-100'
            GROUP BY s.id
        ) AS counts
    """)).one()

    duplicates = conn.execute(text("""
        SELECT COUNT(*)
        FROM (
            SELECT sensor_id, recorded_at
            FROM sensor_measurements
            GROUP BY sensor_id, recorded_at
            HAVING COUNT(*) > 1
        ) AS d
    """)).scalar_one()

    print("\n========== SONUÇ KONTROLÜ ==========")
    print(f"Üretim sensörü       : {result.sensor_count}")
    print(f"En az ölçüm          : {result.min_readings:,}")
    print(f"En fazla ölçüm       : {result.max_readings:,}")
    print(f"Toplam ölçüm         : {result.total_readings:,}")
    print(f"Mükerrer kayıt grubu : {duplicates}")
    print("====================================")

    if (
        result.sensor_count != TOTAL_SENSORS
        or result.min_readings != READINGS_PER_SENSOR
        or result.max_readings != READINGS_PER_SENSOR
        or result.total_readings != TOTAL_SENSORS * READINGS_PER_SENSOR
        or duplicates != 0
    ):
        raise RuntimeError(
            "Son doğrulama başarısız. Transaction geri alınacak."
        )


def main():
    parser = argparse.ArgumentParser(
        description="IOT-20 10 milyon ölçüm veri üretimi"
    )

    parser.add_argument(
        "--execute",
        action="store_true",
        help="Veritabanına gerçekten veri ekler."
    )

    args = parser.parse_args()

    try:
        # İlk aşama: yalnızca mevcut durumu oku.
        with engine.connect() as conn:
            (
                sensors,
                test_sensor_count,
                measurement_count,
                duplicate_count
            ) = get_database_state(conn)

            base_time = validate_current_database(
                sensors,
                test_sensor_count,
                measurement_count,
                duplicate_count
            )

            show_plan(
                sensors,
                test_sensor_count,
                measurement_count,
                base_time
            )

        # --execute verilmediyse hiçbir veri değiştirilmez.
        if not args.execute:
            print("DENEME MODU TAMAMLANDI.")
            print("Veritabanında hiçbir değişiklik yapılmadı.")
            print("Gerçek üretim için --execute parametresi gerekir.")
            return 0

        # İkinci aşama: tek transaction içinde üretim.
        print("Gerçek veri üretimi başlıyor...")
        print("İşlem tamamlanana kadar PowerShell'i kapatma.")

        with engine.begin() as conn:
            (
                sensors,
                test_sensor_count,
                measurement_count,
                duplicate_count
            ) = get_database_state(conn)

            base_time = validate_current_database(
                sensors,
                test_sensor_count,
                measurement_count,
                duplicate_count
            )

            create_new_sensors(conn)
            generate_measurements(conn)
            verify_result(conn)

        print("\nBAŞARILI: Veriler oluşturuldu ve transaction kaydedildi.")
        return 0

    except Exception as error:
        print(f"\nHATA: {error}", file=sys.stderr)
        print("İşlem başarısız oldu. Açık transaction geri alınır.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())