
import csv
from pathlib import Path
from statistics import median

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def main():
    base_dir = Path(__file__).resolve().parent.parent
    input_file = base_dir / "results" / "benchmark_results.csv"
    output_dir = base_dir / "results"
    output_dir.mkdir(exist_ok=True)

    if not input_file.exists():
        raise FileNotFoundError(
            f"Benchmark dosyasi bulunamadi: {input_file}"
        )

    df = pd.read_csv(input_file, encoding="utf-8-sig")

    required_columns = {
        "query", "mode", "repeat", "execution_time_ms", "plan"
    }
    missing = required_columns - set(df.columns)

    if missing:
        raise ValueError(f"Eksik CSV sutunlari: {missing}")

    df["execution_time_ms"] = pd.to_numeric(
        df["execution_time_ms"], errors="raise"
    )

    summary = (
        df.groupby(["query", "mode"])["execution_time_ms"]
        .agg(
            tekrar_sayisi="count",
            medyan_ms="median",
            ortalama_ms="mean",
            minimum_ms="min",
            maksimum_ms="max",
        )
        .reset_index()
    )

    summary["medyan_ms"] = summary["medyan_ms"].round(3)
    summary["ortalama_ms"] = summary["ortalama_ms"].round(3)
    summary["minimum_ms"] = summary["minimum_ms"].round(3)
    summary["maksimum_ms"] = summary["maksimum_ms"].round(3)

    summary_file = output_dir / "benchmark_ozet.csv"
    summary.to_csv(summary_file, index=False, encoding="utf-8-sig")

    # Indeksli ve indeks taramalari kapali medyan surelerini karsilastir.
    chart_data = summary.pivot(
        index="query", columns="mode", values="medyan_ms"
    )

    ax = chart_data.plot(kind="bar", figsize=(10, 6))
    ax.set_title("Indeks Kullaniminin Sorgu Surelerine Etkisi")
    ax.set_xlabel("Sorgu turu")
    ax.set_ylabel("Medyan sorgu suresi (ms)")
    ax.legend(title="Test durumu")
    ax.tick_params(axis="x", rotation=0)
    ax.grid(axis="y", linestyle="--", alpha=0.4)

    plt.tight_layout()
    chart_file = output_dir / "benchmark_grafik.png"
    plt.savefig(chart_file, dpi=200, bbox_inches="tight")
    plt.close()

    print("\nBENCHMARK OZETI")
    print(summary.to_string(index=False))
    print("\nOlusturulan dosyalar:")
    print(summary_file)
    print(chart_file)
    print(f"\nToplam olcum kaydi: {len(df)}")


if __name__ == "__main__":
    main()
