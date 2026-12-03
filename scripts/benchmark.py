
import csv
import re
from pathlib import Path
from statistics import median

from sqlalchemy import text
from app.database import engine


REPEAT_COUNT = 5

QUERIES = {
    "Sensör numarasına göre": """
        SELECT id, sensor_id, value, recorded_at
        FROM sensor_measurements
        WHERE sensor_id = 10
        ORDER BY recorded_at DESC
        LIMIT 1000
    """,
    "Tarihe göre": """
        SELECT id, sensor_id, value, recorded_at
        FROM sensor_measurements
        WHERE recorded_at >= NOW() - INTERVAL '7 days'
        ORDER BY recorded_at DESC
        LIMIT 1000
    """,
}

MODES = ("İndeksler açık", "İndeks taramaları kapalı")


def run_benchmark():
    results_dir = Path("results")
    results_dir.mkdir(exist_ok=True)
    csv_path = results_dir / "benchmark_results.csv"
    all_results = []

    with engine.connect() as connection:
        with connection.begin():
            connection.execute(text("ANALYZE sensor_measurements"))

        for query_name, query in QUERIES.items():
            for mode in MODES:
                times = []

                for repeat in range(1, REPEAT_COUNT + 1):
                    with connection.begin():
                        if mode == "İndeks taramaları kapalı":
                            connection.execute(
                                text("SET LOCAL enable_indexscan = off")
                            )
                            connection.execute(
                                text("SET LOCAL enable_indexonlyscan = off")
                            )
                            connection.execute(
                                text("SET LOCAL enable_bitmapscan = off")
                            )

                        rows = connection.execute(
                            text(
                                "EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) "
                                + query
                            )
                        ).fetchall()

                    plan = "\n".join(row[0] for row in rows)
                    match = re.search(
                        r"Execution Time: ([\d.]+) ms", plan
                    )

                    if not match:
                        raise RuntimeError(
                            f"Sorgu süresi okunamadı: {query_name}"
                        )

                    elapsed_ms = float(match.group(1))
                    times.append(elapsed_ms)

                    all_results.append({
                        "query": query_name,
                        "mode": mode,
                        "repeat": repeat,
                        "execution_time_ms": elapsed_ms,
                        "plan": plan,
                    })

                    print(
                        f"{query_name} | {mode} | "
                        f"Tekrar {repeat}: {elapsed_ms:.3f} ms"
                    )

                print(
                    f"MEDYAN | {query_name} | {mode}: "
                    f"{median(times):.3f} ms\n"
                )

    with csv_path.open(
        "w", newline="", encoding="utf-8-sig"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "query",
                "mode",
                "repeat",
                "execution_time_ms",
                "plan",
            ],
        )
        writer.writeheader()
        writer.writerows(all_results)

    print(f"Tamamlandı. Sonuç dosyası: {csv_path.resolve()}")


if __name__ == "__main__":
    run_benchmark()
