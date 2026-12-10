#!/usr/bin/env python3
"""Build an Amdahl comparison from successful benchmark records."""

from __future__ import annotations

import argparse
import csv
import statistics
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
THREAD_COUNTS = (1, 2, 4, 6, 8, 12, 16, 18, 24, 32, 36)
SCHEDULES = ("static", "static1", "dynamic")
OUTPUT_COLUMNS = (
    "compiler", "dimension", "dataset", "schedule", "threads",
    "parallel_fraction", "theoretical_speedup", "theoretical_efficiency",
    "experimental_speedup", "experimental_efficiency",
)


def median_time(rows: list[dict[str, str]], field: str) -> float | None:
    values = [float(row[field]) for row in rows if row.get(field)]
    return statistics.median(values) if values else None


def make_rows(records: list[dict[str, str]]) -> list[dict[str, str]]:
    successful = [
        row for row in records
        if row.get("run_kind") == "measurement" and row.get("run_status") == "ok"
    ]
    baselines: dict[tuple[str, str, str], list[dict[str, str]]] = {}
    for row in successful:
        if row.get("schedule") == "sequential":
            key = (row["compiler"], row["dimension"], row["dataset"])
            baselines.setdefault(key, []).append(row)

    output: list[dict[str, str]] = []
    for compiler, dimension, dataset in sorted(baselines):
        baseline_rows = baselines[(compiler, dimension, dataset)]
        sequential_total = median_time(baseline_rows, "execution_time")
        sequential_compute = median_time(baseline_rows, "processing_time")
        if not sequential_total or sequential_total <= 0:
            continue
        if sequential_compute is None or sequential_compute < 0:
            continue
        if sequential_compute > sequential_total:
            raise ValueError(
                f"sequential compute exceeds total for {compiler}/{dimension}/{dataset}"
            )

        fraction = sequential_compute / sequential_total
        for schedule in SCHEDULES:
            for threads in THREAD_COUNTS:
                theoretical_speedup = 1.0 / (
                    (1.0 - fraction) + fraction / threads
                )
                experimental_rows = [
                    row for row in successful
                    if row.get("compiler") == compiler
                    and row.get("dimension") == dimension
                    and row.get("dataset") == dataset
                    and row.get("schedule") == schedule
                    and row.get("threads") == str(threads)
                ]
                parallel_total = median_time(experimental_rows, "execution_time")
                if parallel_total is not None and parallel_total > 0:
                    experimental_speedup = sequential_total / parallel_total
                    experimental_efficiency = experimental_speedup / threads
                    experimental_speedup_text = f"{experimental_speedup:.9f}"
                    experimental_efficiency_text = f"{experimental_efficiency:.9f}"
                else:
                    experimental_speedup_text = ""
                    experimental_efficiency_text = ""

                output.append({
                    "compiler": compiler,
                    "dimension": dimension,
                    "dataset": dataset,
                    "schedule": schedule,
                    "threads": str(threads),
                    "parallel_fraction": f"{fraction:.9f}",
                    "theoretical_speedup": f"{theoretical_speedup:.9f}",
                    "theoretical_efficiency": f"{theoretical_speedup / threads:.9f}",
                    "experimental_speedup": experimental_speedup_text,
                    "experimental_efficiency": experimental_efficiency_text,
                })
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "results" / "experiments.csv")
    parser.add_argument(
        "--output", type=Path,
        default=ROOT / "results" / "theoretical_performance.csv",
    )
    parser.add_argument("--force", action="store_true", help="replace an existing output")
    args = parser.parse_args()
    try:
        if args.output.exists() and not args.force:
            raise FileExistsError(f"output exists; use --force to replace it: {args.output}")
        with args.input.open(newline="", encoding="utf-8-sig") as file:
            records = list(csv.DictReader(file))
        rows = make_rows(records)
        if not rows:
            raise ValueError(f"no successful sequential baselines found in {args.input}")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        mode = "w" if args.force else "x"
        with args.output.open(mode, newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=OUTPUT_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
    except (OSError, ValueError, KeyError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    print(f"Wrote {len(rows)} rows to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
