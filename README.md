@'
# IOT-20 Sensor Data API

**Project Status: Work in Progress**

A sensor data API project focused on database schema design, indexing strategies, query performance, and load testing.

## Technologies
- Python
- FastAPI
- PostgreSQL
- SQLAlchemy
- Alembic
- Pandas
- Pytest
- Locust

## Project Overview

This project provides a REST API for storing, filtering, and querying sensor measurements. Its main goal is to investigate how database indexes and query strategies affect performance when working with large datasets.

## Features
- REST API built with FastAPI
- PostgreSQL database integration
- Sensor and measurement management
- Database migrations with Alembic
- Filtering by sensor and date
- Pagination and measurement summaries
- Index-based performance comparisons
- Automated tests with Pytest
- Load testing with Locust

## Dataset
- 100 sensors
- 100,800 measurements per sensor
- 10,080,000 measurements in total

The large dataset generation has been completed. Performance benchmarking on this dataset is still in progress.

## Earlier Benchmark Results

These results are from an earlier test conducted on October 29, 2026. They are not measurements from the 10,080,000-record dataset.

| Query Type | Indexes Enabled | Indexes Disabled |
|---|---:|---:|
| Sensor-based query (median) | 0.168 ms | 4.158 ms |
| Date-based query (median) | 0.279 ms | 23.861 ms |

## Earlier Load Test
- Total requests: 2,234
- Failed requests: 0
- Average response time: 13.81 ms

## Automated Tests

Seven Pytest tests passed in an earlier test run.

## Installation

1. Start PostgreSQL.
2. Copy `.env.example` to `.env`.
3. Configure `DATABASE_URL` in `.env`.
4. Install dependencies:

   `pip install -r requirements.txt`

5. Apply database migrations:

   `alembic upgrade head`

6. Start the API:

   `uvicorn app.main:app --reload`

7. Open Swagger UI at `http://127.0.0.1:8000/docs`.

## Planned Work
- Benchmarking on the 10-million-record dataset
- Further index and query optimization
- PostgreSQL checkpoint and configuration analysis
- Additional load testing
- Performance report improvements

## Notes

The dataset is synthetically generated for development and experimentation. Benchmark results depend on the test environment and database configuration.
'@ | Set-Content -Path ".\README.md" -Encoding UTF8