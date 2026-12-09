"""Benchmark reproducible: 5 tamaños, 5 repeticiones, promedio y memoria pico."""

import argparse
import csv
import gc
import random
import statistics
import time
import tracemalloc
from pathlib import Path

from abv_bm.core import OriginalABVBM, ImprovedABVBM


def make_records(n):
    return {f"registro-{i:08d}": f"contenido-{i}" for i in range(n)}


def measure(factory, records, queries, batch_size):
    gc.collect()
    tracemalloc.start()
    start_build = time.perf_counter()
    structure = factory(records) if batch_size is None else factory(records, batch_size=batch_size)
    build_seconds = time.perf_counter() - start_build
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    start = time.perf_counter()
    for key in queries:
        structure.query(key)
    query_seconds = time.perf_counter() - start
    del structure
    gc.collect()
    return build_seconds, query_seconds / len(queries), peak_bytes


def run(sizes, repeats, query_count, batch_size, output_dir):
    output_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for n in sizes:
        records = make_records(n)
        rng = random.Random(2026 + n)
        existing = list(records.keys())
        queries = [
            (rng.choice(existing) if i % 2 == 0 else f"ausente-{n}-{i}")
            for i in range(query_count)
        ]
        for label, factory, bsize in (
            ("Original", OriginalABVBM, None),
            ("Mejorado_por_lotes", ImprovedABVBM, batch_size),
        ):
            builds, query_means, memories = [], [], []
            for _ in range(repeats):
                build_t, query_t, peak = measure(factory, records, queries, bsize)
                builds.append(build_t)
                query_means.append(query_t)
                memories.append(peak)
            row = {
                "n": n,
                "version": label,
                "repeticiones": repeats,
                "consultas_por_repeticion": query_count,
                "construccion_promedio_s": statistics.mean(builds),
                "consulta_promedio_ms": statistics.mean(query_means) * 1000,
                "memoria_pico_promedio_MiB": statistics.mean(memories) / (1024 * 1024),
                "desv_consulta_ms": statistics.stdev(query_means) * 1000 if repeats > 1 else 0,
            }
            rows.append(row)
            print(row)

    csv_path = output_dir / "resultados.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    try:
        import matplotlib.pyplot as plt
        for metric, ylabel, filename in (
            ("consulta_promedio_ms", "Tiempo promedio por consulta (ms)", "tiempo_vs_n.png"),
            ("memoria_pico_promedio_MiB", "Memoria pico promedio (MiB)", "memoria_vs_n.png"),
        ):
            plt.figure()
            for version in ("Original", "Mejorado_por_lotes"):
                subset = [r for r in rows if r["version"] == version]
                xs = [r["n"] for r in subset]
                ys = [r[metric] for r in subset]
                plt.plot(xs, ys, marker="o", label=version)
            plt.xlabel("Tamaño de entrada n")
            plt.ylabel(ylabel)
            plt.title(ylabel + " vs tamaño de entrada")
            plt.grid(True, alpha=0.3)
            plt.legend()
            plt.tight_layout()
            plt.savefig(output_dir / filename, dpi=160)
            plt.close()

        # Curvas teóricas normalizadas al primer punto medido: O(log n) y O(log b).
        plt.figure()
        for version in ("Original", "Mejorado_por_lotes"):
            subset = [r for r in rows if r["version"] == version]
            xs = [r["n"] for r in subset]
            measured = [r["consulta_promedio_ms"] for r in subset]
            if version == "Original":
                theory = [measured[0] * (1 + __import__("math").log2(x) /
                                         __import__("math").log2(xs[0])) / 2 for x in xs]
            else:
                b = batch_size
                theory = [measured[0] * (1 + __import__("math").log2(min(x, b)) /
                                         __import__("math").log2(min(xs[0], b))) / 2 for x in xs]
            plt.plot(xs, measured, marker="o", label=f"{version} medida")
            plt.plot(xs, theory, linestyle="--", label=f"{version} tendencia teórica")
        plt.xlabel("Tamaño de entrada n")
        plt.ylabel("Tiempo promedio por consulta (ms)")
        plt.title("Comparación experimental y tendencia teórica")
        plt.grid(True, alpha=0.3)
        plt.legend()
        plt.tight_layout()
        plt.savefig(output_dir / "comparacion_teorica.png", dpi=160)
        plt.close()
    except ImportError:
        print("Matplotlib no está instalado: se generó CSV, pero no las gráficas.")
    print(f"\nResultados guardados en: {output_dir.resolve()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sizes", nargs="+", type=int, default=[1000, 5000, 10000, 25000, 50000])
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--queries", type=int, default=500)
    parser.add_argument("--batch-size", type=int, default=1000)
    parser.add_argument("--out", type=Path, default=Path("resultados"))
    args = parser.parse_args()
    run(args.sizes, args.repeats, args.queries, args.batch_size, args.out)
