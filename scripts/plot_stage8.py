#!/usr/bin/env python3
"""Validate Stage 5-7 CSVs, summarize real measurements, and create plots."""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns


ROOT = Path(__file__).resolve().parents[1]
INPUT_NAMES = (
    "experiments.csv", "cpu_usage.csv", "thread_analysis.csv",
    "theoretical_performance.csv",
)
SCHEDULES = ("static", "static1", "dynamic")
THREAD_COUNTS = (1, 2, 4, 6, 8, 12, 16, 18, 24, 32, 36)
LOGICAL_CPU_COUNT = 36
SCHEDULE_LABELS = {
    "static": "static",
    "static1": "static,1",
    "dynamic": "dynamic",
    "sequential": "secuencial",
}
COLORS = dict(zip(SCHEDULES, sns.color_palette("colorblind", len(SCHEDULES))))
GROUP_COLUMNS = [
    "compiler", "dimension", "dataset", "width", "height", "depth",
    "schedule", "threads",
]
EXPERIMENT_COLUMNS = {
    "experiment_id", "case_id", "compiler", "dimension", "dataset", "width",
    "height", "depth", "total_elements", "input_size_bytes", "schedule",
    "threads", "repetition",
    "run_kind", "run_status", "load_time", "preparation_time",
    "processing_time", "execution_time", "peak_ram_mb", "cpu_usage_percent",
}
CPU_COLUMNS = {
    "case_id", "timestamp", "logical_cpu_id", "cpu_usage_percent",
}
THREAD_COLUMNS = {
    "experiment_id", "omp_thread_id", "execution_time", "active_time",
    "idle_time", "synchronization_time",
}
THEORY_COLUMNS = {
    "compiler", "dimension", "dataset", "schedule", "threads",
    "parallel_fraction", "theoretical_speedup", "theoretical_efficiency",
    "experimental_speedup", "experimental_efficiency",
}
NUMERIC_COLUMNS = {
    "experiments": (
        "width", "height", "depth", "total_elements", "input_size_bytes",
        "input_size_mb", "threads", "repetition", "warmup_index",
        "load_time", "preparation_time", "processing_time", "execution_time",
        "hausdorff_distance", "process_cpu_time", "cpu_usage_percent",
        "current_ram_mb", "peak_ram_mb", "server_cpu_usage_percent",
        "server_memory_used_mb", "cpu_frequency_mhz", "speedup", "efficiency",
        "openmp_speedup", "omp_num_threads", "order_index",
    ),
    "cpu_usage": ("logical_cpu_id", "cpu_usage_percent"),
    "thread_analysis": (
        "omp_thread_id", "execution_time", "active_time", "idle_time",
        "synchronization_time",
    ),
    "theoretical_performance": (
        "threads", "parallel_fraction", "theoretical_speedup",
        "theoretical_efficiency", "experimental_speedup",
        "experimental_efficiency",
    ),
}
T_CRITICAL_95 = {
    1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571,
    6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228,
    11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131,
    16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093, 20: 2.086,
    21: 2.080, 22: 2.074, 23: 2.069, 24: 2.064, 25: 2.060,
    26: 2.056, 27: 2.052, 28: 2.048, 29: 2.045, 30: 2.042,
}


class AnalysisError(RuntimeError):
    pass


def read_inputs(root: Path) -> dict[str, pd.DataFrame]:
    paths = {name.removesuffix(".csv"): root / name for name in INPUT_NAMES}
    missing = [str(path) for path in paths.values() if not path.is_file()]
    if missing:
        raise AnalysisError("CSV de entrada ausentes: " + ", ".join(missing))

    frames: dict[str, pd.DataFrame] = {}
    for key, path in paths.items():
        try:
            frames[key] = pd.read_csv(path, keep_default_na=True)
        except (OSError, pd.errors.ParserError, UnicodeError) as error:
            raise AnalysisError(f"No se pudo leer {path}: {error}") from error
    expected = {
        "experiments": EXPERIMENT_COLUMNS,
        "cpu_usage": CPU_COLUMNS,
        "thread_analysis": THREAD_COLUMNS,
        "theoretical_performance": THEORY_COLUMNS,
    }
    for key, columns in expected.items():
        absent = sorted(columns - set(frames[key].columns))
        if absent:
            raise AnalysisError(f"{paths[key]} no contiene columnas: {', '.join(absent)}")
    return frames


def check_row(checks: list[dict[str, object]], name: str, status: str,
              affected: int, details: str) -> None:
    checks.append({
        "validacion": name,
        "estado": status,
        "filas_afectadas": affected,
        "detalle": details,
    })


def validate_frames(frames: dict[str, pd.DataFrame]) -> tuple[
    dict[str, pd.DataFrame], list[dict[str, object]], pd.DataFrame, pd.DataFrame
]:
    checks: list[dict[str, object]] = []
    missing_records: list[dict[str, object]] = []
    for name, frame in frames.items():
        check_row(checks, f"archivo:{name}", "OK", 0,
                  f"{len(frame)} filas; columnas requeridas presentes")
        for column in NUMERIC_COLUMNS[name]:
            if column not in frame.columns:
                continue
            original = frame[column]
            numeric = pd.to_numeric(original, errors="coerce")
            invalid = original.notna() & numeric.isna()
            invalid_count = int(invalid.sum())
            if invalid_count:
                check_row(checks, f"tipo_numerico:{name}.{column}", "ERROR",
                          invalid_count, "Hay valores no numéricos")
            frame[column] = numeric

    experiments = frames["experiments"]
    cpu = frames["cpu_usage"]
    thread = frames["thread_analysis"]
    theory = frames["theoretical_performance"]

    if experiments["timestamp"].notna().any():
        parsed = pd.to_datetime(experiments["timestamp"], errors="coerce", utc=True)
        invalid = int((experiments["timestamp"].notna() & parsed.isna()).sum())
        check_row(checks, "timestamp:experiments",
                  "ERROR" if invalid else "OK", invalid,
                  "Timestamps ISO-8601 con zona horaria")
    if cpu["timestamp"].notna().any():
        parsed = pd.to_datetime(cpu["timestamp"], errors="coerce", utc=True)
        invalid = int((cpu["timestamp"].notna() & parsed.isna()).sum())
        check_row(checks, "timestamp:cpu_usage",
                  "ERROR" if invalid else "OK", invalid,
                  "Timestamps ISO-8601 con zona horaria")

    measurements = experiments[
        (experiments["run_kind"] == "measurement")
        & (experiments["run_status"] == "ok")
    ].copy()
    failed_measurements = int(
        ((experiments["run_kind"] == "measurement")
         & (experiments["run_status"] != "ok")).sum()
    )
    check_row(checks, "mediciones_fallidas",
              "WARNING" if failed_measurements else "OK",
              failed_measurements, "Ejecuciones measurement no exitosas")
    required_measurement_values = (
        "compiler", "dimension", "dataset", "schedule", "threads",
        "width", "height", "depth", "total_elements", "hausdorff_distance",
        "load_time", "preparation_time", "processing_time", "execution_time",
        "peak_ram_mb", "cpu_usage_percent",
    )
    missing_required = int(measurements[list(required_measurement_values)].isna().any(axis=1).sum())
    check_row(checks, "mediciones_completas", "ERROR" if missing_required else "OK",
              missing_required, "Campos obligatorios por fila medida exitosa")

    negative_times = 0
    for column in ("load_time", "preparation_time", "processing_time", "execution_time"):
        if column in measurements:
            negative_times += int((measurements[column].dropna() < 0).sum())
    invalid_exec = int((measurements["execution_time"].dropna() <= 0).sum())
    check_row(checks, "unidades_tiempo_s", "ERROR" if negative_times + invalid_exec else "OK",
              negative_times + invalid_exec,
              "Tiempos en segundos; ejecución total debe ser positiva")

    invalid_dims = 0
    for column in ("width", "height", "depth", "threads", "total_elements"):
        if column in measurements:
            invalid_dims += int((measurements[column].dropna() <= 0).sum())
            invalid_dims += int(
                ((measurements[column].dropna() % 1) != 0).sum()
            )
    check_row(checks, "dimensiones_y_hilos", "ERROR" if invalid_dims else "OK",
              invalid_dims, "Resoluciones, elementos e hilos deben ser enteros positivos")

    if "total_elements" in measurements:
        calculated = measurements["width"] * measurements["height"] * measurements["depth"]
        mismatched = int((calculated.notna()
                          & measurements["total_elements"].notna()
                          & (calculated != measurements["total_elements"])).sum())
        check_row(checks, "consistencia_elementos", "ERROR" if mismatched else "OK",
                  mismatched, "width × height × depth = total_elements")
        invalid_distance = int(
            (measurements["hausdorff_distance"].dropna() < 0).sum()
        )
        invalid_memory = int((measurements["peak_ram_mb"].dropna() < 0).sum())
        invalid_input_size = int((experiments["input_size_bytes"].dropna() < 0).sum())
        invalid_resource = invalid_distance + invalid_memory + invalid_input_size
        check_row(checks, "distancia_memoria_tamano_no_negativos",
                  "ERROR" if invalid_resource else "OK", invalid_resource,
                  "Distancia Hausdorff, RSS pico y tamaño de entrada")

    invalid_cpu = int(((cpu["cpu_usage_percent"].dropna() < 0)
                       | (cpu["cpu_usage_percent"].dropna() > 100)).sum())
    check_row(checks, "uso_cpu_logico_pct", "ERROR" if invalid_cpu else "OK",
              invalid_cpu, "Muestras por CPU lógica deben estar entre 0 y 100 %")
    invalid_cpu_ids = int(
        ((cpu["logical_cpu_id"].dropna() % 1) != 0).sum()
        + (cpu["logical_cpu_id"].dropna() < 0).sum()
        + (cpu["logical_cpu_id"].dropna() >= LOGICAL_CPU_COUNT).sum()
    )
    check_row(checks, "ids_cpu_logica_enteros",
              "ERROR" if invalid_cpu_ids else "OK", invalid_cpu_ids,
              f"ID de CPU lógica debe ser entero entre 0 y {LOGICAL_CPU_COUNT - 1}")
    invalid_process_cpu = int((measurements["cpu_usage_percent"].dropna() < 0).sum())
    check_row(checks, "uso_cpu_proceso_pct", "ERROR" if invalid_process_cpu else "OK",
              invalid_process_cpu,
              "Porcentaje del proceso por núcleo; valores mayores a 100 % son posibles")

    if not len(thread):
        check_row(checks, "analisis_hilos_disponible", "WARNING", 0,
                  "CSV solo contiene encabezado; no hay métricas de Extrae/Paraver")
    else:
        required_thread = ("execution_time", "active_time", "idle_time",
                           "synchronization_time")
        missing_thread = int(thread[list(required_thread)].isna().any(axis=1).sum())
        check_row(checks, "analisis_hilos_completo",
                  "WARNING" if missing_thread else "OK", missing_thread,
                  f"{len(thread)} filas de análisis de hilos")
        negative_thread_times = sum(
            int((thread[column].dropna() < 0).sum())
            for column in required_thread
        )
        check_row(checks, "tiempos_hilo_no_negativos",
                  "ERROR" if negative_thread_times else "OK",
                  negative_thread_times, "Tiempos de actividad en segundos")

    config_key = [
        "compiler", "dimension", "dataset", "schedule", "threads",
        "repetition", "warmup_index", "run_kind",
    ]
    duplicate_configs = measurements.duplicated(config_key, keep=False)
    duplicate_cases = experiments["case_id"].duplicated(keep=False)
    duplicate_count = int(duplicate_configs.sum() + duplicate_cases.sum())
    check_row(checks, "configuraciones_duplicadas",
              "WARNING" if duplicate_count else "OK", duplicate_count,
              "Llaves de caso y configuración experimental")

    cpu_key = ["case_id", "logical_cpu_id", "timestamp"]
    duplicate_cpu = cpu.duplicated(cpu_key, keep=False)
    check_row(checks, "muestras_cpu_duplicadas",
              "WARNING" if duplicate_cpu.any() else "OK",
              int(duplicate_cpu.sum()), "case_id, CPU lógica y timestamp")

    case_ids = set(experiments["case_id"].dropna())
    unmatched_cpu = int((~cpu["case_id"].isin(case_ids)).sum())
    check_row(checks, "muestras_cpu_sin_experimento",
              "WARNING" if unmatched_cpu else "OK", unmatched_cpu,
              "Cada muestra CPU debe asociarse a case_id")
    logical_cpus_per_case = cpu.groupby("case_id")["logical_cpu_id"].nunique()
    missing_cpu_cases = case_ids - set(cpu["case_id"].dropna())
    incomplete_cpu = int((logical_cpus_per_case != LOGICAL_CPU_COUNT).sum()
                         + len(missing_cpu_cases))
    check_row(checks, "cobertura_cpu_logica",
              "WARNING" if incomplete_cpu else "OK", incomplete_cpu,
              f"Cada caso debe cubrir {LOGICAL_CPU_COUNT} CPUs lógicas")

    theory_key = ["compiler", "dimension", "dataset", "schedule", "threads"]
    duplicate_theory = theory.duplicated(theory_key, keep=False)
    check_row(checks, "configuraciones_teoricas_duplicadas",
              "ERROR" if duplicate_theory.any() else "OK",
              int(duplicate_theory.sum()), "Llave de teoría por compiler/dataset/política/hilos")
    invalid_fraction = int(((theory["parallel_fraction"] < 0)
                            | (theory["parallel_fraction"] > 1)).sum())
    invalid_theory_speedup = int((theory["theoretical_speedup"] <= 0).sum())
    invalid_experimental_speedup = int(
        (theory["experimental_speedup"].dropna() <= 0).sum()
    )
    invalid_theory = invalid_fraction + invalid_theory_speedup + invalid_experimental_speedup
    check_row(checks, "rangos_modelo_speedup", "ERROR" if invalid_theory else "OK",
              invalid_theory, "f en [0,1] y speedups positivos")

    expected_threads = set(THREAD_COUNTS)
    incomplete: list[dict[str, object]] = []
    for key, group in measurements[measurements["schedule"].isin(SCHEDULES)].groupby(
        ["compiler", "dimension", "dataset"], dropna=False
    ):
        observed = set(
            (str(row.schedule), int(row.threads))
            for row in group[["schedule", "threads"]].dropna().itertuples(index=False)
        )
        expected = {(schedule, threads) for schedule in SCHEDULES
                    for threads in expected_threads}
        missing = sorted(expected - observed)
        incomplete.append({
            "compiler": key[0], "dimension": key[1], "dataset": key[2],
            "configuraciones_esperadas": len(expected),
            "configuraciones_observadas": len(observed),
            "configuraciones_faltantes": len(missing),
            "faltantes": ";".join(f"{schedule}:{threads}"
                                  for schedule, threads in missing),
        })
    missing_configs = sum(int(row["configuraciones_faltantes"]) for row in incomplete)
    check_row(checks, "matriz_openmp_completa",
              "WARNING" if missing_configs else "OK", missing_configs,
              f"Esperadas {len(SCHEDULES)} schedules × {len(THREAD_COUNTS)} hilos "
              "por compilador/dimensión/dataset")

    if not (measurements["dimension"] == "3D").any():
        check_row(checks, "mediciones_3d", "WARNING", 0,
                  "No hay ejecuciones experimentales 3D; comparación dimensional limitada")

    missing_exp_theory = int(theory["experimental_speedup"].isna().sum())
    check_row(checks, "speedup_experimental_teorico",
              "WARNING" if missing_exp_theory else "OK", missing_exp_theory,
              "Celdas vacías se conservan; no se imputan mediciones")
    superlinear = int(
        (theory["experimental_efficiency"].dropna() > 1).sum()
        + (measurements["efficiency"].dropna() > 1).sum()
    )
    check_row(checks, "eficiencia_observada_mayor_1",
              "WARNING" if superlinear else "OK", superlinear,
              "Señal para revisar comparabilidad; no se elimina automáticamente")

    phase_sum = measurements[
        ["load_time", "preparation_time", "processing_time"]
    ].sum(axis=1, min_count=3)
    phase_residual = measurements["execution_time"] - phase_sum
    phase_residual_fraction = phase_residual.abs() / measurements["execution_time"]
    phase_outliers = int((phase_residual_fraction > 0.10).sum())
    check_row(checks, "residuo_fases_vs_total",
              "WARNING" if phase_outliers else "OK", phase_outliers,
              "Aviso diagnóstico si |total − suma de fases| supera 10 % del total")

    for name, frame in frames.items():
        for column in frame.columns:
            missing_records.append({
                "archivo": name, "columna": column,
                "valores_ausentes": int(frame[column].isna().sum()),
                "filas": len(frame),
            })

    return frames, checks, pd.DataFrame(missing_records), pd.DataFrame(incomplete)


def confidence_interval(values: np.ndarray) -> tuple[float, float]:
    if len(values) < 2:
        return math.nan, math.nan
    mean = float(np.mean(values))
    standard_deviation = float(np.std(values, ddof=1))
    degrees_freedom = len(values) - 1
    critical = T_CRITICAL_95.get(degrees_freedom, 1.96)
    margin = critical * standard_deviation / math.sqrt(len(values))
    return mean - margin, mean + margin


def statistics_table(frame: pd.DataFrame, groups: list[str],
                     metrics: list[str]) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for keys, group in frame.groupby(groups, dropna=False, sort=True):
        if not isinstance(keys, tuple):
            keys = (keys,)
        key_values = dict(zip(groups, keys))
        for metric in metrics:
            values = pd.to_numeric(group[metric], errors="coerce").dropna().to_numpy(dtype=float)
            if not len(values):
                continue
            lower, upper = confidence_interval(values)
            rows.append({
                **key_values,
                "metric": metric,
                "n": len(values),
                "mean": float(np.mean(values)),
                "median": float(np.median(values)),
                "std_sample": float(np.std(values, ddof=1)) if len(values) >= 2 else math.nan,
                "min": float(np.min(values)),
                "max": float(np.max(values)),
                "ci95_low": lower,
                "ci95_high": upper,
            })
    return pd.DataFrame(rows)


def save_figure(fig: plt.Figure, output: Path, stem: str) -> None:
    output.mkdir(parents=True, exist_ok=True)
    fig.savefig(output / f"{stem}.png", dpi=220, bbox_inches="tight")
    fig.savefig(output / f"{stem}.pdf", bbox_inches="tight")
    plt.close(fig)


def plot_metric_by_threads(experiments: pd.DataFrame, output: Path,
                           metric: str, stem: str, title: str, ylabel: str,
                           log_y: bool = False, sequential_reference: bool = False) -> None:
    comps = sorted(experiments["compiler"].dropna().unique())
    fig, axes = plt.subplots(1, max(1, len(comps)), figsize=(6.2 * max(1, len(comps)), 4.5),
                             squeeze=False)
    axes = axes[0]
    for ax, compiler in zip(axes, comps):
        subset = experiments[experiments["compiler"] == compiler]
        for schedule in SCHEDULES:
            data = subset[(subset["schedule"] == schedule) & subset[metric].notna()]
            if data.empty:
                continue
            data = data.sort_values("threads")
            ax.plot(data["threads"], data[metric], marker="o",
                    color=COLORS[schedule], label=SCHEDULE_LABELS[schedule])
        if sequential_reference:
            reference = subset[(subset["schedule"] == "sequential") & subset[metric].notna()]
            if not reference.empty:
                ax.axhline(float(reference[metric].median()), color="black",
                           linestyle="--", label="Referencia secuencial")
        if log_y and (subset[metric].dropna() > 0).all():
            ax.set_yscale("log")
        ax.set_title(compiler.upper())
        ax.set_xlabel("Hilos OpenMP")
        ax.set_xticks(sorted(subset["threads"].dropna().astype(int).unique()))
        ax.set_ylabel(ylabel)
        ax.grid(True, which="both", alpha=0.25)
        ax.legend()
    fig.suptitle(title)
    fig.tight_layout()
    save_figure(fig, output, stem)


def plot_speedup_and_efficiency(experiments: pd.DataFrame, theory: pd.DataFrame,
                                output: Path, metric: str, stem: str,
                                title: str, ylabel: str) -> None:
    comps = sorted(experiments["compiler"].dropna().unique())
    fig, axes = plt.subplots(2, max(1, len(comps)),
                             figsize=(6.2 * max(1, len(comps)), 8.0), squeeze=False)
    colors = COLORS
    for col, compiler in enumerate(comps):
        ax_total = axes[0, col]
        t = theory[(theory["compiler"] == compiler) & (theory["schedule"] == "static")]
        if metric == "speedup":
            ax_total.plot(t["threads"], t["threads"], color="gray", linestyle=":",
                          label="Ideal (S=p)")
            theory_column = "theoretical_speedup"
            exp_column = "experimental_speedup"
        else:
            ax_total.axhline(1.0, color="gray", linestyle=":", label="Ideal (E=1)")
            theory_column = "theoretical_efficiency"
            exp_column = "experimental_efficiency"
        if not t.empty:
            ax_total.plot(t["threads"], t[theory_column], color="black",
                          linestyle="--", marker=".", label="Amdahl (total, teórico)")
        for schedule in SCHEDULES:
            d = theory[(theory["compiler"] == compiler)
                       & (theory["schedule"] == schedule)
                       & theory[exp_column].notna()].sort_values("threads")
            if not d.empty:
                ax_total.plot(d["threads"], d[exp_column], marker="o",
                              linestyle="-", color=colors[schedule],
                              label=f"{SCHEDULE_LABELS[schedule]} (total, observado)")
        ax_total.set_title(f"{compiler.upper()} — aplicación completa")
        ax_total.set_xlabel("Hilos OpenMP")
        ax_total.set_ylabel(ylabel)
        ax_total.set_xticks(THREAD_COUNTS)
        ax_total.grid(True, which="both", alpha=0.25)
        if metric == "speedup":
            ax_total.set_yscale("log")
        else:
            ax_total.set_yscale("log")
        ax_total.legend(fontsize="small")

        ax_compute = axes[1, col]
        if metric == "speedup":
            ax_compute.plot(THREAD_COUNTS, THREAD_COUNTS, color="gray",
                            linestyle=":", label="Ideal (S=p)")
            experimental_column = "speedup"
        else:
            ax_compute.axhline(1.0, color="gray", linestyle=":", label="Ideal (E=1)")
            experimental_column = "efficiency"
        d0 = experiments[
            (experiments["compiler"] == compiler)
            & (experiments["schedule"].isin(SCHEDULES))
            & experiments[experimental_column].notna()
        ]
        for schedule in SCHEDULES:
            d = d0[d0["schedule"] == schedule].sort_values("threads")
            if not d.empty:
                ax_compute.plot(d["threads"], d[experimental_column], marker="o",
                                color=colors[schedule], label=SCHEDULE_LABELS[schedule])
        ax_compute.set_title(f"{compiler.upper()} — solo cálculo")
        ax_compute.set_xlabel("Hilos OpenMP")
        ax_compute.set_ylabel(ylabel)
        ax_compute.set_xticks(THREAD_COUNTS)
        ax_compute.grid(True, which="both", alpha=0.25)
        ax_compute.set_yscale("log")
        ax_compute.legend(fontsize="small")
    fig.suptitle(title + " (las métricas total y cálculo se muestran por separado)")
    fig.tight_layout()
    save_figure(fig, output, stem)


def plot_cpu_heatmap(cpu_experiments: pd.DataFrame, output: Path) -> None:
    valid = cpu_experiments[
        (cpu_experiments["run_kind"] == "measurement")
        & (cpu_experiments["run_status"] == "ok")
    ].copy()
    if valid.empty:
        return
    valid["logical_cpu_id"] = valid["logical_cpu_id"].astype(int)
    valid["config_label"] = (
        valid["compiler"].str.upper() + " / "
        + valid["schedule"].map(SCHEDULE_LABELS).fillna(valid["schedule"]) + " / p="
        + valid["threads"].astype(int).astype(str)
    )
    matrix = valid.pivot_table(
        index="config_label", columns="logical_cpu_id",
        values="cpu_usage_percent", aggfunc="mean",
    )
    fig, ax = plt.subplots(figsize=(13, max(5, 0.34 * len(matrix))))
    sns.heatmap(matrix, ax=ax, cmap="mako", vmin=0, vmax=100,
                cbar_kws={"label": "Uso de CPU lógica (%)"})
    ax.set_title("Uso observado por CPU lógica y configuración")
    ax.set_xlabel("ID de CPU lógica")
    ax.set_ylabel("Compilador / política / hilos")
    fig.tight_layout()
    save_figure(fig, output, "06_mapa_calor_cpu_logica")


def plot_dimension_comparison(experiments: pd.DataFrame, output: Path) -> None:
    comps = sorted(experiments["compiler"].dropna().unique())
    fig, axes = plt.subplots(1, max(1, len(comps)),
                             figsize=(6.2 * max(1, len(comps)), 4.5), squeeze=False)
    for ax, compiler in zip(axes[0], comps):
        subset = experiments[
            (experiments["compiler"] == compiler)
            & experiments["schedule"].isin(SCHEDULES)
            & experiments["processing_time"].notna()
        ]
        if not subset.empty:
            subset = subset.copy()
            subset["schedule_label"] = subset["schedule"].map(SCHEDULE_LABELS)
            sns.stripplot(
                data=subset, x="dimension", y="processing_time", hue="schedule_label",
                hue_order=[SCHEDULE_LABELS[schedule] for schedule in SCHEDULES],
                order=("2D", "3D"), jitter=False, dodge=True,
                palette={SCHEDULE_LABELS[key]: value for key, value in COLORS.items()},
                ax=ax,
            )
        ax.set_title(compiler.upper())
        ax.set_xlabel("Dimensión")
        ax.set_ylabel("Cálculo Hausdorff (s)")
        ax.set_xticks((0, 1), labels=("2D", "3D"))
        ax.text(0.98, 0.96, "3D: sin mediciones",
                transform=ax.transAxes, ha="right", va="top",
                bbox={"facecolor": "white", "alpha": 0.8, "edgecolor": "gray"})
        ax.legend(title="Política")
        ax.grid(True, axis="y", alpha=0.25)
    fig.suptitle("Comparación dimensional — solo observaciones experimentales disponibles")
    fig.tight_layout()
    save_figure(fig, output, "08_comparacion_2d_vs_3d")


def plot_physical_vs_smt(theory: pd.DataFrame, output: Path) -> None:
    comps = sorted(theory["compiler"].dropna().unique())
    fig, axes = plt.subplots(1, max(1, len(comps)),
                             figsize=(6.4 * max(1, len(comps)), 4.8), squeeze=False)
    for ax, compiler in zip(axes[0], comps):
        all_rows = theory[theory["compiler"] == compiler]
        t = all_rows[all_rows["schedule"] == "static"].sort_values("threads")
        if not t.empty:
            ax.plot(t["threads"], t["threads"], color="gray", linestyle=":",
                    label="Ideal (S=p)")
            ax.plot(t["threads"], t["theoretical_speedup"], color="black",
                    linestyle="--", marker=".", label="Amdahl teórico (total)")
        for schedule in SCHEDULES:
            d = all_rows[(all_rows["schedule"] == schedule)
                         & all_rows["experimental_speedup"].notna()]
            if not d.empty:
                ax.plot(d["threads"], d["experimental_speedup"], marker="o",
                        linestyle="none", color=COLORS[schedule],
                        label=f"{SCHEDULE_LABELS[schedule]} observado")
        ax.axvline(18, color="gray", linestyle="-.")
        ax.axvspan(18.5, 36.5, color="orange", alpha=0.12,
                   label="Rango SMT; sin datos medidos")
        ax.text(19, ax.get_ylim()[1] * 0.8, "Hyper-Threading",
                color="darkred", fontsize="small")
        ax.set_title(compiler.upper())
        ax.set_xlabel("Hilos OpenMP")
        ax.set_ylabel("Speedup de ejecución total")
        ax.set_xticks(THREAD_COUNTS)
        ax.set_yscale("log")
        ax.grid(True, which="both", alpha=0.25)
        ax.legend(fontsize="small")
    fig.suptitle("Escalabilidad física y rango SMT: separar mediciones de teoría")
    fig.tight_layout()
    save_figure(fig, output, "09_escalabilidad_fisica_vs_hyperthreading")


def plot_variability(experiments: pd.DataFrame, output: Path) -> None:
    valid = experiments[
        (experiments["schedule"].isin(SCHEDULES))
        & experiments["processing_time"].notna()
    ].copy()
    comps = sorted(valid["compiler"].dropna().unique())
    fig, axes = plt.subplots(1, max(1, len(comps)),
                             figsize=(6.4 * max(1, len(comps)), 4.8), squeeze=False)
    for ax, compiler in zip(axes[0], comps):
        subset = valid[valid["compiler"] == compiler]
        subset = subset.copy()
        subset["schedule_label"] = subset["schedule"].map(SCHEDULE_LABELS)
        sns.stripplot(
            data=subset, x="threads", y="processing_time", hue="schedule_label",
            hue_order=[SCHEDULE_LABELS[schedule] for schedule in SCHEDULES],
            jitter=False, dodge=True,
            palette={SCHEDULE_LABELS[key]: value for key, value in COLORS.items()},
            ax=ax,
        )
        ax.set_title(f"{compiler.upper()} — una observación por configuración")
        ax.set_xlabel("Hilos OpenMP")
        ax.set_ylabel("Cálculo Hausdorff (s)")
        ax.set_yscale("log")
        ax.legend(title="Política")
        ax.grid(True, axis="y", which="both", alpha=0.25)
        ax.text(0.98, 0.96, "n=1: desviación e IC no estimables",
                transform=ax.transAxes, ha="right", va="top",
                bbox={"facecolor": "white", "alpha": 0.8, "edgecolor": "gray"})
    fig.suptitle("Observaciones disponibles para evaluar variabilidad (sin inferir dispersión)")
    fig.tight_layout()
    save_figure(fig, output, "10_variabilidad_entre_repeticiones")


def plot_all(experiments: pd.DataFrame, cpu_experiments: pd.DataFrame,
             theory: pd.DataFrame, output: Path) -> None:
    valid = experiments[
        (experiments["run_kind"] == "measurement")
        & (experiments["run_status"] == "ok")
    ].copy()
    plot_metric_by_threads(
        valid, output, "execution_time", "01_tiempo_ejecucion_vs_hilos",
        "Tiempo total de ejecución vs hilos", "Ejecución total (s)",
        log_y=True, sequential_reference=True,
    )
    plot_speedup_and_efficiency(
        valid, theory, output, "speedup", "02_speedup_vs_hilos",
        "Speedup vs hilos", "Speedup (adimensional)",
    )
    plot_speedup_and_efficiency(
        valid, theory, output, "efficiency", "03_eficiencia_vs_hilos",
        "Eficiencia vs hilos", "Eficiencia (adimensional)",
    )
    plot_metric_by_threads(
        valid, output, "peak_ram_mb", "04_memoria_ram_vs_hilos",
        "Memoria residente pico vs hilos", "RSS pico del proceso (MB)",
    )
    plot_metric_by_threads(
        valid, output, "cpu_usage_percent", "05_uso_cpu_proceso_vs_hilos",
        "Uso de CPU del proceso vs hilos", "CPU del proceso (% de un núcleo)",
    )
    plot_cpu_heatmap(cpu_experiments, output)
    plot_metric_by_threads(
        valid, output, "load_time", "07_tiempo_carga_vs_hilos",
        "Tiempo de carga de imágenes/volúmenes vs hilos", "Carga (s)",
        log_y=True, sequential_reference=True,
    )
    plot_dimension_comparison(valid, output)
    plot_physical_vs_smt(theory, output)
    plot_variability(valid, output)


def run_analysis(root: Path, output: Path, force: bool) -> None:
    frames = read_inputs(root / "results")
    output_names = [
        f"{number:02d}_{name}.{extension}"
        for number, name in enumerate((
            "tiempo_ejecucion_vs_hilos", "speedup_vs_hilos",
            "eficiencia_vs_hilos", "memoria_ram_vs_hilos",
            "uso_cpu_proceso_vs_hilos", "mapa_calor_cpu_logica",
            "tiempo_carga_vs_hilos", "comparacion_2d_vs_3d",
            "escalabilidad_fisica_vs_hyperthreading",
            "variabilidad_entre_repeticiones",
        ), start=1)
        for extension in ("png", "pdf")
    ] + [
        "statistics_summary.csv", "cpu_usage_statistics.csv",
        "data_quality.csv", "missing_values.csv",
        "incomplete_configurations.csv", "phase_consistency.csv",
        "analysis_summary.md",
    ]
    existing = [str(output / name) for name in output_names if (output / name).exists()]
    if existing and not force:
        raise AnalysisError(
            "Ya existen resultados de gráficos; use --force para reemplazarlos: "
            + ", ".join(existing[:4])
        )

    frames, checks, missing_values, incomplete = validate_frames(frames)
    output.mkdir(parents=True, exist_ok=True)
    experiments = frames["experiments"]
    valid = experiments[
        (experiments["run_kind"] == "measurement")
        & (experiments["run_status"] == "ok")
    ].copy()
    for column in ("threads", "width", "height", "depth", "total_elements"):
        valid[column] = pd.to_numeric(valid[column], errors="coerce")

    experiment_stats = statistics_table(
        valid, GROUP_COLUMNS,
        [
            "load_time", "preparation_time", "processing_time", "execution_time",
            "peak_ram_mb", "cpu_usage_percent", "speedup", "efficiency",
        ],
    )
    experiment_stats.to_csv(output / "statistics_summary.csv", index=False, na_rep="")

    metadata = valid[[
        "case_id", "compiler", "dimension", "dataset", "width", "height",
        "depth", "schedule", "threads", "run_kind", "run_status",
    ]].drop_duplicates("case_id")
    cpu_experiments = frames["cpu_usage"].merge(
        metadata, on="case_id", how="left", validate="many_to_one",
    )
    cpu_experiments["threads"] = pd.to_numeric(cpu_experiments["threads"], errors="coerce")
    cpu_stats_groups = [
        "compiler", "dimension", "dataset", "width", "height", "depth",
        "schedule", "threads", "logical_cpu_id",
    ]
    cpu_stats = statistics_table(
        cpu_experiments, cpu_stats_groups, ["cpu_usage_percent"],
    )
    cpu_stats.to_csv(output / "cpu_usage_statistics.csv", index=False, na_rep="")

    phase_table = valid[[
        "experiment_id", "case_id", "compiler", "dimension", "dataset",
        "schedule", "threads", "load_time", "preparation_time",
        "processing_time", "execution_time",
    ]].copy()
    phase_table["phase_sum_s"] = phase_table[
        ["load_time", "preparation_time", "processing_time"]
    ].sum(axis=1, min_count=3)
    phase_table["residual_s"] = phase_table["execution_time"] - phase_table["phase_sum_s"]
    phase_table["residual_fraction"] = (
        phase_table["residual_s"].abs() / phase_table["execution_time"]
    )
    phase_table["diagnostic_warning_over_10pct"] = phase_table["residual_fraction"] > 0.10
    phase_table.to_csv(output / "phase_consistency.csv", index=False, na_rep="")

    pd.DataFrame(checks).to_csv(output / "data_quality.csv", index=False)
    missing_values.to_csv(output / "missing_values.csv", index=False)
    incomplete.to_csv(output / "incomplete_configurations.csv", index=False)
    plot_all(valid, cpu_experiments, frames["theoretical_performance"], output)

    parallel = valid[valid["schedule"].isin(SCHEDULES)]
    dimensions = sorted(valid["dimension"].dropna().unique())
    schedules = sorted(parallel["schedule"].dropna().unique())
    configs = parallel.groupby(["compiler", "dimension", "dataset", "schedule", "threads"]).size()
    single_sample = int((configs == 1).sum())
    summary = [
        "# ETAPA 8: resumen del análisis de datos reales",
        "",
        f"- Filas leídas: experiments={len(experiments)}, "
        f"cpu_usage={len(frames['cpu_usage'])}, "
        f"thread_analysis={len(frames['thread_analysis'])}, "
        f"theoretical_performance={len(frames['theoretical_performance'])}.",
        f"- Mediciones exitosas: {len(valid)}; dimensiones observadas: "
        f"{', '.join(dimensions) if dimensions else 'ninguna'}.",
        f"- Políticas observadas: {', '.join(schedules) if schedules else 'ninguna'}.",
        f"- Configuraciones OpenMP con n=1: {single_sample}. Media/mediana coinciden "
        "con la muestra y no se puede estimar variabilidad ni IC para esas celdas.",
        "- `thread_analysis.csv` no contiene mediciones; no se infieren estados de hilos.",
        "- No hay casos experimentales 3D ni mediciones para 4–36 hilos; se muestran "
        "como ausentes, nunca como cero.",
        "- Las eficiencias experimentales superiores a 1 y las diferencias entre "
        "`execution_time` y la suma de fases quedan señaladas para diagnóstico; no "
        "se interpretan causalmente.",
        "- Las mediciones por CPU lógica son muestras del host durante cada ejecución; "
        "no equivalen a actividad de hilos OpenMP.",
        "- `phase_consistency.csv` expone el residuo entre ejecución total y suma de "
        "fases; el umbral del 10 % es una alerta de diagnóstico, no un descarte automático.",
        "",
        "Observaciones experimentales y limitaciones están separadas de cualquier "
        "hipótesis explicativa. Consultar `data_quality.csv`, "
        "`incomplete_configurations.csv` y las tablas estadísticas.",
    ]
    (output / "analysis_summary.md").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print(f"Análisis terminado: {output}")
    print(f"Mediciones válidas: {len(valid)}; filas CPU: {len(frames['cpu_usage'])}")
    print(f"Figuras PNG/PDF: {sum((output / name).is_file() for name in output_names if name.endswith(('.png','.pdf')))}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT,
                        help="raíz del repositorio (default: ubicación del script)")
    parser.add_argument("--output", type=Path, default=None,
                        help="directorio de salida (default: <root>/plots)")
    parser.add_argument("--force", action="store_true",
                        help="reemplazar gráficos e informes existentes")
    args = parser.parse_args()
    root = args.root.resolve()
    output = args.output.resolve() if args.output else root / "plots"
    try:
        run_analysis(root, output, args.force)
    except (AnalysisError, OSError, ValueError, KeyError, pd.errors.MergeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
