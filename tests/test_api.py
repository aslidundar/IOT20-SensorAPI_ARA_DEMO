
from uuid import uuid4

from sqlalchemy import text
from fastapi.testclient import TestClient

from app.main import app
from app.database import engine


def test_root():
    with TestClient(app) as client:
        response = client.get("/")

        assert response.status_code == 200
        assert response.json()["status"] == "running"


def test_health():
    with TestClient(app) as client:
        response = client.get("/health")

        assert response.status_code == 200
        assert response.json()["database"] == "connected"


def test_list_sensors_pagination():
    with TestClient(app) as client:
        response = client.get("/sensors?limit=5&offset=0")

        assert response.status_code == 200
        assert isinstance(response.json(), list)
        assert len(response.json()) <= 5


def test_list_measurements_pagination():
    with TestClient(app) as client:
        response = client.get("/measurements?limit=5&offset=0")

        assert response.status_code == 200
        assert isinstance(response.json(), list)
        assert len(response.json()) <= 5


def test_filter_measurements_by_sensor():
    with TestClient(app) as client:
        response = client.get("/measurements?sensor_id=10&limit=10")

        assert response.status_code == 200
        assert all(
            item["sensor_id"] == 10
            for item in response.json()
        )


def test_invalid_time_range():
    with TestClient(app) as client:
        response = client.get(
            "/measurements",
            params={
                "start_time": "2026-10-30T12:00:00",
                "end_time": "2026-10-29T12:00:00",
            },
        )

        assert response.status_code == 400


def test_create_sensor():
    unique_name = f"Test Sensor {uuid4().hex}"

    try:
        with TestClient(app) as client:
            response = client.post(
                "/sensors",
                json={
                    "name": unique_name,
                    "location": "Test Location",
                    "sensor_type": "temperature",
                },
            )

            assert response.status_code == 201
            assert response.json()["name"] == unique_name

    finally:
        # Yalnızca bu testin oluşturduğu sensörü temizle.
        with engine.begin() as conn:
            conn.execute(
                text("""
                    DELETE FROM sensors
                    WHERE name = :sensor_name
                """),
                {"sensor_name": unique_name},
            )
