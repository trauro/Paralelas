#!/usr/bin/env python3
"""Run resumable OpenMP experiments on Linux and record measured resources."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import random
import re
import shlex
import signal
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
THREAD_COUNTS = (1, 2, 4, 6, 8, 12, 16, 18, 24, 32, 36)
SCHEDULES = ("static", "static1", "dynamic")
RESOLUTIONS_2D = (64, 128, 256, 512, 1024)
VARIANTS_2D = ("", "s", "d", "w", "dd")
SMOKE_DATASETS_2D = tuple(f"{size}{suffix}" for size in RESOLUTIONS_2D
                          for suffix in VARIANTS_2D)
PAIRS_3D = (("A0", "A1"), ("C0", "C1"), ("E0", "E1"))
METRICS_PATTERN = re.compile(r"([a-z_]+)=([^\s]+)")

EXPERIMENT_COLUMNS = (
    "experiment_id", "case_id", "timestamp", "git_commit", "compiler",
    "compiler_version", "dimension", "dataset", "width", "height", "depth",
    "total_elements", "input_size_bytes", "input_size_mb", "schedule",
    "threads", "thread_class", "repetition", "run_kind", "run_status",
    "warmup_index",
    "load_time", "preparation_time", "processing_time", "execution_time",
    "hausdorff_distance", "process_cpu_time", "cpu_usage_percent",
    "current_ram_mb", "peak_ram_mb", "server_cpu_usage_percent",
    "server_memory_used_mb", "cpu_frequency_mhz", "speedup", "efficiency",
    "openmp_speedup", "omp_num_threads", "omp_proc_bind", "omp_places",
    "affinity_verified", "worker_affinity_masks", "order_index",
    "cpu_turbo_enabled", "cpu_driver", "cpu_governor",
    "cpu_max_freq_khz", "cpu_frequency_source",
)
CPU_COLUMNS = (
    "experiment_id", "case_id", "timestamp", "logical_cpu_id",
    "cpu_usage_percent",
)
ERROR_COLUMNS = (
    "experiment_id", "case_id", "timestamp", "compiler", "dataset",
    "executable", "return_code", "error",
)


def read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        raise RuntimeError(f"Configuration file not found: {path}")
    for line_number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, raw_value = stripped.split("=", 1)
        key = key.strip()
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            raise RuntimeError(f"Invalid .env key on line {line_number}")
        try:
            tokens = shlex.split(raw_value, comments=True, posix=True)
        except ValueError as error:
            raise RuntimeError(f"Invalid .env syntax on line {line_number}") from error
        values[key] = " ".join(tokens)
    return values


def append_csv(path: Path, columns: tuple[str, ...], row: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    exists = path.exists() and path.stat().st_size > 0
    if exists:
        with path.open(newline="", encoding="utf-8") as file:
            header = tuple(next(csv.reader(file), []))
        if header != columns:
            if not header or header != columns[:len(header)]:
                raise RuntimeError(f"Existing CSV has an incompatible header: {path}")
            temporary_path: Path | None = None
            try:
                with tempfile.NamedTemporaryFile(
                    "w", newline="", encoding="utf-8", dir=path.parent,
                    prefix=f".{path.name}.", suffix=".tmp", delete=False,
                ) as temporary:
                    temporary_path = Path(temporary.name)
                    reader_file = path.open(newline="", encoding="utf-8")
                    try:
                        reader = csv.DictReader(reader_file)
                        writer = csv.DictWriter(temporary, fieldnames=columns, extrasaction="ignore")
                        writer.writeheader()
                        for old_row in reader:
                            writer.writerow(old_row)
                        temporary.flush()
                        os.fsync(temporary.fileno())
                    finally:
                        reader_file.close()
                os.chmod(temporary_path, path.stat().st_mode & 0o777)
                os.replace(temporary_path, path)
            finally:
                if temporary_path and temporary_path.exists():
                    temporary_path.unlink()
            exists = True
    with path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=columns, extrasaction="ignore")
        if not exists:
            writer.writeheader()
        writer.writerow(row)
        file.flush()
        os.fsync(file.fileno())


def existing_cases(path: Path, experiment_id: str) -> set[str]:
    if not path.is_file():
        return set()
    with path.open(newline="", encoding="utf-8") as file:
        return {
            row["case_id"]
            for row in csv.DictReader(file)
            if row.get("experiment_id") == experiment_id
            and row.get("run_status") == "ok"
        }


def prior_measurements(path: Path, experiment_id: str) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8") as file:
        return [
            row for row in csv.DictReader(file)
            if row.get("experiment_id") == experiment_id
            and row.get("run_kind") == "measurement"
            and row.get("run_status") == "ok"
        ]


def last_order_index(path: Path, experiment_id: str) -> int:
    if not path.is_file():
        return 0
    with path.open(newline="", encoding="utf-8") as file:
        orders = [
            int(row["order_index"]) for row in csv.DictReader(file)
            if row.get("experiment_id") == experiment_id
            and row.get("order_index", "").isdigit()
        ]
    return max(orders, default=0)


def natural_key(path: Path) -> list[object]:
    return [int(part) if part.isdigit() else part.lower()
            for part in re.split(r"(\d+)", path.name)]


def png_dimensions(path: Path) -> tuple[int, int]:
    with path.open("rb") as file:
        header = file.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
        raise RuntimeError(f"Not a readable PNG file: {path}")
    width = int.from_bytes(header[16:20], "big")
    height = int.from_bytes(header[20:24], "big")
    return width, height


def discover_datasets() -> list[dict[str, object]]:
    datasets: list[dict[str, object]] = []
    root_2d = ROOT / "datasets" / "2D"
    for resolution in RESOLUTIONS_2D:
        for suffix in VARIANTS_2D:
            name = f"{resolution}{suffix}"
            directory = root_2d / name
            first, second = directory / "a.png", directory / "b.png"
            if not first.is_file() or not second.is_file():
                raise RuntimeError(f"Missing selected 2D dataset pair: {directory}")
            dimensions = png_dimensions(first)
            if dimensions != png_dimensions(second):
                raise RuntimeError(f"2D input images have different dimensions: {name}")
            datasets.append({
                "dimension": "2D", "dataset": name,
                "inputs": (first, second), "width": dimensions[0],
                "height": dimensions[1], "depth": 1,
            })

    root_3d = ROOT / "datasets" / "3D" / "Thresholded Hepatocyte Cells (BBBC026)"
    for first_name, second_name in PAIRS_3D:
        first_dir, second_dir = root_3d / first_name, root_3d / second_name
        first_slices = sorted(first_dir.glob("*.png"), key=natural_key)
        second_slices = sorted(second_dir.glob("*.png"), key=natural_key)
        if not first_slices or len(first_slices) != len(second_slices):
            raise RuntimeError(f"Missing or mismatched 3D stacks: {first_name}/{second_name}")
        dimensions = png_dimensions(first_slices[0])
        for image in (first_slices[-1], second_slices[0], second_slices[-1]):
            if png_dimensions(image) != dimensions:
                raise RuntimeError(f"Inconsistent 3D slice dimensions: {image}")
        datasets.append({
            "dimension": "3D", "dataset": f"BBBC026_{first_name}-{second_name}",
            "inputs": (first_dir, second_dir), "width": dimensions[0],
            "height": dimensions[1], "depth": len(first_slices),
        })
    return datasets


def selected_datasets(mode: str, smoke_dataset: str) -> list[dict[str, object]]:
    datasets = discover_datasets()
    if mode == "full":
        return datasets
    return [dataset for dataset in datasets
            if dataset["dimension"] == "2D" and dataset["dataset"] == smoke_dataset]


def input_size_bytes(dataset: dict[str, object]) -> int:
    total = 0
    for input_path in dataset["inputs"]:
        if input_path.is_dir():
            total += sum(path.stat().st_size for path in input_path.glob("*.png"))
        else:
            total += input_path.stat().st_size
    return total


def cpu_snapshot() -> dict[str, tuple[int, int]]:
    snapshot: dict[str, tuple[int, int]] = {}
    with Path("/proc/stat").open(encoding="ascii") as file:
        for line in file:
            fields = line.split()
            if not fields or not re.fullmatch(r"cpu\d*", fields[0]):
                continue
            values = [int(value) for value in fields[1:]]
            idle = values[3] + (values[4] if len(values) > 4 else 0)
            snapshot[fields[0][3:] or "all"] = (sum(values), idle)
    return snapshot


def cpu_percent(before: tuple[int, int], after: tuple[int, int]) -> float | None:
    total = after[0] - before[0]
    idle = after[1] - before[1]
    if total <= 0:
        return None
    return max(0.0, min(100.0, 100.0 * (total - idle) / total))


def wait_for_server_idle(env: dict[str, str]) -> tuple[bool, float | None, float]:
    threshold_raw = env.get("BENCHMARK_MAX_SERVER_CPU_PERCENT", "").strip()
    if not threshold_raw:
        return True, None, 0.0
    threshold = float(threshold_raw)
    wait_limit = float(env.get("BENCHMARK_SERVER_IDLE_WAIT_SECONDS", "0"))
    started = time.monotonic()
    before = cpu_snapshot()
    while True:
        time.sleep(0.5)
        after = cpu_snapshot()
        load = cpu_percent(before["all"], after["all"])
        elapsed = time.monotonic() - started
        if load is not None and load <= threshold:
            return True, load, elapsed
        if elapsed >= wait_limit:
            return False, load, elapsed
        before = after


def memory_used_mb() -> float | None:
    values: dict[str, int] = {}
    with Path("/proc/meminfo").open(encoding="ascii") as file:
        for line in file:
            if ":" in line:
                key, raw = line.split(":", 1)
                match = re.search(r"\d+", raw)
                if match:
                    values[key] = int(match.group())
    if "MemTotal" not in values or "MemAvailable" not in values:
        return None
    return (values["MemTotal"] - values["MemAvailable"]) / 1024.0


def average_frequency_mhz() -> float | None:
    frequency, _ = observed_frequency_mhz()
    return frequency


def observed_frequency_mhz() -> tuple[float | None, str]:
    root = Path("/sys/devices/system/cpu")
    frequencies: list[int] = []
    sources: set[str] = set()
    cpu_dirs = sorted(root.glob("cpu[0-9]*"))
    for cpu_dir in cpu_dirs:
        if not re.fullmatch(r"cpu[0-9]+", cpu_dir.name):
            continue
        cpufreq = cpu_dir / "cpufreq"
        frequency = None
        for filename in ("cpuinfo_cur_freq", "scaling_cur_freq"):
            try:
                value = int((cpufreq / filename).read_text(encoding="ascii").strip())
            except (OSError, ValueError):
                continue
            if value > 0:
                frequency = value
                sources.add(filename)
                break
        if frequency is not None:
            frequencies.append(frequency)
    if not frequencies:
        return None, ""
    return statistics.mean(frequencies) / 1000.0, ",".join(sorted(sources))


def cpu_experiment_metadata() -> dict[str, str]:
    root = Path("/sys/devices/system/cpu")
    policies: set[Path] = set()
    for cpu_dir in root.glob("cpu[0-9]*"):
        if not re.fullmatch(r"cpu[0-9]+", cpu_dir.name):
            continue
        policy = cpu_dir / "cpufreq"
        if policy.is_dir():
            try:
                policies.add(policy.resolve(strict=True))
            except OSError:
                continue
    drivers: set[str] = set()
    governors: set[str] = set()
    maximums: set[str] = set()
    for policy in policies:
        for filename, destination in (
            ("scaling_driver", drivers),
            ("scaling_governor", governors),
            ("scaling_max_freq", maximums),
        ):
            try:
                value = (policy / filename).read_text(encoding="ascii").strip()
            except OSError:
                continue
            if value:
                destination.add(value)

    turbo_states: list[bool] = []
    interfaces = (
        (root / "intel_pstate" / "no_turbo", "no_turbo"),
        (root / "cpufreq" / "boost", "boost"),
    )
    for path, name in interfaces:
        try:
            value = path.read_text(encoding="ascii").strip()
        except OSError:
            continue
        if value in ("0", "1"):
            turbo_states.append(value == "0" if name == "no_turbo" else value == "1")
    if turbo_states and len(set(turbo_states)) == 1:
        turbo_enabled = str(turbo_states[0]).lower()
    elif turbo_states:
        turbo_enabled = "conflict"
    else:
        turbo_enabled = "unknown"
    return {
        "cpu_turbo_enabled": turbo_enabled,
        "cpu_driver": ",".join(sorted(drivers)),
        "cpu_governor": ",".join(sorted(governors)),
        "cpu_max_freq_khz": ",".join(sorted(maximums, key=lambda value: int(value))),
    }


def process_status(pid: int) -> tuple[float | None, float | None, str]:
    rss = hwm = None
    allowed = ""
    try:
        for line in Path(f"/proc/{pid}/status").read_text(encoding="ascii").splitlines():
            if line.startswith("VmRSS:"):
                rss = int(line.split()[1]) / 1024.0
            elif line.startswith("VmHWM:"):
                hwm = int(line.split()[1]) / 1024.0
            elif line.startswith("Cpus_allowed_list:"):
                allowed = line.split(":", 1)[1].strip()
    except (OSError, ValueError, IndexError):
        pass
    return rss, hwm, allowed


def parse_cpu_list(raw: str) -> set[int]:
    cpus: set[int] = set()
    for component in raw.split(","):
        if not component:
            continue
        if "-" in component:
            start, end = (int(value) for value in component.split("-", 1))
            cpus.update(range(start, end + 1))
        else:
            cpus.add(int(component))
    return cpus


def sample_worker_affinities(pid: int, seen: dict[int, tuple[int, ...]]) -> None:
    task_dir = Path(f"/proc/{pid}/task")
    try:
        tids = list(task_dir.iterdir())
    except OSError:
        return
    for task in tids:
        try:
            status = (task / "status").read_text(encoding="ascii")
            for line in status.splitlines():
                if line.startswith("Cpus_allowed_list:"):
                    seen[int(task.name)] = tuple(sorted(parse_cpu_list(line.split(":", 1)[1].strip())))
                    break
        except (OSError, ValueError):
            continue


def core_sibling_sets() -> set[tuple[int, ...]]:
    result: set[tuple[int, ...]] = set()
    for path in Path("/sys/devices/system/cpu").glob("cpu[0-9]*/topology/thread_siblings_list"):
        try:
            result.add(tuple(sorted(parse_cpu_list(path.read_text(encoding="ascii").strip()))))
        except (OSError, ValueError):
            continue
    return result


def affinity_result(masks: dict[int, tuple[int, ...]], proc_bind: str,
                    places: str) -> tuple[str, str]:
    encoded = json.dumps(sorted(set(masks.values())))
    if proc_bind.lower() in ("false", "off", "0", ""):
        return "not_requested", encoded
    if not masks:
        return "not_observed", encoded
    valid_places = core_sibling_sets() if places == "cores" else set()
    verified = bool(valid_places) and all(mask in valid_places for mask in masks.values())
    return ("true" if verified else "false"), encoded


def parse_metrics(output: str) -> dict[str, str]:
    for line in output.splitlines():
        if line.startswith("BENCHMARK_METRICS "):
            return dict(METRICS_PATTERN.findall(line))
    return {}


def valid_metrics(metrics: dict[str, str],
                  dataset: dict[str, object]) -> bool:
    required = (
        "load_time", "preparation_time", "processing_time", "execution_time",
        "hausdorff_distance", "width", "height", "depth",
    )
    if not all(key in metrics for key in required):
        return False
    try:
        times = [float(metrics[key]) for key in
                 ("load_time", "preparation_time", "processing_time", "execution_time")]
        distance = int(metrics["hausdorff_distance"])
        dimensions = tuple(int(metrics[key]) for key in ("width", "height", "depth"))
    except ValueError:
        return False
    expected = tuple(int(dataset[key]) for key in ("width", "height", "depth"))
    return (
        all(math.isfinite(value) and value >= 0 for value in times)
        and distance >= 0
        and all(value > 0 for value in dimensions)
        and dimensions == expected
    )


def compiler_info(compiler: str) -> tuple[str, str]:
    path = shutil.which(compiler)
    if not path:
        raise RuntimeError(f"Compiler not found: {compiler}")
    result = subprocess.run([path, "--version"], cwd=ROOT, capture_output=True,
                            text=True, check=True)
    version = next((line.strip() for line in (result.stdout + result.stderr).splitlines()
                    if line.strip()), "")
    return path, version


def git_commit() -> str:
    result = subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                            cwd=ROOT, capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else ""


def build_tasks(dataset: dict[str, object], compiler: str, mode: str,
                repetitions: int, warmups: int, experiment_id: str) -> list[dict[str, object]]:
    dimension = str(dataset["dimension"])
    executables: dict[str, str] = {
        "sequential": f"hausdorff_{dimension.lower()}_sequential",
        "static": f"hausdorff_{dimension.lower()}_static",
        "static1": f"hausdorff_{dimension.lower()}_static1",
        "dynamic": f"hausdorff_{dimension.lower()}_dynamic",
    }
    if mode == "smoke":
        configurations = [("static", 1), ("static", 2),
                          ("static1", 1), ("static1", 2),
                          ("dynamic", 1), ("dynamic", 2)]
        runs_per_kind = (0, 1)
    else:
        configurations = [(schedule, threads)
                          for schedule in SCHEDULES for threads in THREAD_COUNTS]
        runs_per_kind = (warmups, repetitions)

    tasks: list[dict[str, object]] = []
    for kind, count in (("warmup", runs_per_kind[0]), ("measurement", runs_per_kind[1])):
        for index in range(1, count + 1):
            tasks.append({
                "executable": executables["sequential"], "schedule": "sequential",
                "threads": 1, "run_kind": kind,
                "repetition": index if kind == "measurement" else 0,
                "warmup_index": index if kind == "warmup" else 0,
            })
    ordered = list(configurations)
    if mode == "full":
        baseline = [item for item in ordered if item[1] == 1]
        rest = [item for item in ordered if item[1] != 1]
        seed = int.from_bytes(hashlib.sha256(
            f"{experiment_id}:{compiler}:{dataset['dataset']}".encode()).digest()[:8], "big")
        random.Random(seed).shuffle(rest)
        ordered = baseline + rest
    for schedule, threads in ordered:
        for kind, count in (("warmup", runs_per_kind[0]), ("measurement", runs_per_kind[1])):
            for index in range(1, count + 1):
                tasks.append({
                    "executable": executables[schedule], "schedule": schedule,
                    "threads": threads, "run_kind": kind,
                    "repetition": index if kind == "measurement" else 0,
                    "warmup_index": index if kind == "warmup" else 0,
                })
    return tasks


def task_case_id(compiler: str, dataset: dict[str, object],
                 task: dict[str, object]) -> str:
    raw = "|".join(str(task[key]) for key in
                   ("executable", "schedule", "threads", "run_kind", "repetition", "warmup_index"))
    return hashlib.sha256(
        f"{compiler}|{dataset['dimension']}|{dataset['dataset']}|{raw}".encode()
    ).hexdigest()[:20]


def run_one(task: dict[str, object], dataset: dict[str, object],
            executable_path: Path, env: dict[str, str],
            cpu_csv: Path, experiment_id: str, case_id: str) -> dict[str, object]:
    allowed_to_run, server_cpu_before, idle_wait = wait_for_server_idle(env)
    if not allowed_to_run:
        threshold = env.get("BENCHMARK_MAX_SERVER_CPU_PERCENT", "")
        return {
            "run_status": "failed",
            "error": (f"Server CPU remained at "
                      f"{server_cpu_before if server_cpu_before is not None else 'unavailable'}% "
                      f"above {threshold}% after {idle_wait:.1f}s; execution was not started"),
            "return_code": "",
            "metrics": {},
            "execution_time": "",
            "process_cpu_time": "",
            "cpu_usage_percent": "",
            "current_ram_mb": "",
            "peak_ram_mb": "",
            "server_cpu_usage_percent": "",
            "server_cpu_before_percent": (
                f"{server_cpu_before:.6f}" if server_cpu_before is not None else ""
            ),
            "server_idle_wait_seconds": f"{idle_wait:.3f}",
            "server_memory_used_mb": "",
            "cpu_frequency_mhz": "",
            "cpu_frequency_source": "",
            "affinity_verified": "not_started",
            "worker_affinity_masks": "[]",
        }
    dimension = str(dataset["dimension"])
    args = [str(executable_path), f"--benchmark-{dimension.lower()}"]
    args.extend(str(path) for path in dataset["inputs"])
    started = time.monotonic()
    cpu_before = cpu_snapshot()
    server_cpu_samples: list[float] = []
    frequency_samples: list[float] = []
    frequency_sources: set[str] = set()
    server_memory_samples: list[float] = []
    worker_masks: dict[int, tuple[int, ...]] = {}
    current_rss = peak_rss = None
    timeout_raw = env.get("BENCHMARK_TIMEOUT_SECONDS", "").strip()
    timeout = float(timeout_raw) if timeout_raw else None
    output_file = tempfile.TemporaryFile()
    error_file = tempfile.TemporaryFile()
    process = subprocess.Popen(args, cwd=ROOT, env=env, stdout=output_file,
                               stderr=error_file, close_fds=True)
    return_code = None
    usage = None
    terminated_for_timeout = False

    while return_code is None:
        now = time.monotonic()
        if timeout and now - started > timeout and not terminated_for_timeout:
            terminated_for_timeout = True
            os.kill(process.pid, signal.SIGTERM)
            terminate_at = now
        elif terminated_for_timeout and now - terminate_at > 2.0:
            try:
                os.kill(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

        waited_pid, status, usage = os.wait4(process.pid, os.WNOHANG)
        if waited_pid:
            process.returncode = os.waitstatus_to_exitcode(status)
            return_code = process.returncode
            break

        time.sleep(0.05)
        now = time.monotonic()
        current_cpu = cpu_snapshot()
        for cpu_id, current in current_cpu.items():
            if cpu_id == "all" or cpu_id not in cpu_before:
                continue
            percentage = cpu_percent(cpu_before[cpu_id], current)
            if percentage is not None:
                append_csv(cpu_csv, CPU_COLUMNS, {
                    "experiment_id": experiment_id, "case_id": case_id,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "logical_cpu_id": cpu_id, "cpu_usage_percent": f"{percentage:.6f}",
                })
        if "all" in cpu_before and "all" in current_cpu:
            usage_percent = cpu_percent(cpu_before["all"], current_cpu["all"])
            if usage_percent is not None:
                server_cpu_samples.append(usage_percent)
        freq, freq_source = observed_frequency_mhz()
        if freq is not None:
            frequency_samples.append(freq)
        if freq_source:
            frequency_sources.update(freq_source.split(","))
        used = memory_used_mb()
        if used is not None:
            server_memory_samples.append(used)
        rss, hwm, _ = process_status(process.pid)
        if rss is not None:
            current_rss = rss
        if hwm is not None:
            peak_rss = max(peak_rss or 0.0, hwm)
        sample_worker_affinities(process.pid, worker_masks)
        cpu_before = current_cpu

    elapsed = time.monotonic() - started
    output_file.seek(0)
    stdout = output_file.read().decode("utf-8", errors="replace")
    error_file.seek(0)
    stderr = error_file.read().decode("utf-8", errors="replace")
    output_file.close()
    error_file.close()
    metrics = parse_metrics(stdout)
    metrics_valid = valid_metrics(metrics, dataset)
    if usage is not None:
        process_cpu_time = usage.ru_utime + usage.ru_stime
        peak_rss = max(peak_rss or 0.0, usage.ru_maxrss / 1024.0)
        process_cpu_percent = 100.0 * process_cpu_time / elapsed if elapsed > 0 else None
    else:
        process_cpu_time = process_cpu_percent = None
    if terminated_for_timeout:
        run_status = "failed"
        error_text = "Timed out"
    elif return_code != 0:
        run_status = "failed"
        error_text = f"Process exited with status {return_code}"
    elif not metrics_valid:
        run_status = "failed"
        error_text = "Missing or malformed BENCHMARK_METRICS output"
    else:
        run_status = "ok"
        error_text = ""
    if stderr.strip():
        error_text = f"{error_text}; stderr: {stderr.strip()[-2000:]}" if error_text else ""
    affinity_verified, worker_affinities = affinity_result(
        worker_masks, env.get("OMP_PROC_BIND", ""),
        env.get("OMP_PLACES", ""),
    )
    return {
        "run_status": run_status, "error": error_text, "return_code": return_code,
        "stdout": stdout, "metrics": metrics if metrics_valid else {},
        "execution_time": metrics.get("execution_time") if metrics_valid else f"{elapsed:.9f}",
        "process_cpu_time": f"{process_cpu_time:.9f}" if process_cpu_time is not None else "",
        "cpu_usage_percent": f"{process_cpu_percent:.6f}" if process_cpu_percent is not None else "",
        "current_ram_mb": f"{current_rss:.3f}" if current_rss is not None else "",
        "peak_ram_mb": f"{peak_rss:.3f}" if peak_rss is not None else "",
        "server_cpu_usage_percent": f"{statistics.mean(server_cpu_samples):.6f}" if server_cpu_samples else "",
        "server_memory_used_mb": f"{statistics.mean(server_memory_samples):.3f}" if server_memory_samples else "",
        "cpu_frequency_mhz": f"{statistics.mean(frequency_samples):.3f}" if frequency_samples else "",
        "cpu_frequency_source": ",".join(sorted(frequency_sources)),
        "server_cpu_before_percent": (
            f"{server_cpu_before:.6f}" if server_cpu_before is not None else ""
        ),
        "server_idle_wait_seconds": f"{idle_wait:.3f}",
        "affinity_verified": affinity_verified,
        "worker_affinity_masks": worker_affinities,
    }


def median_time(rows: list[dict[str, str]], compiler: str, dataset: str,
                schedule: str, threads: int | None = None) -> float | None:
    values = [
        float(row["processing_time"]) for row in rows
        if row.get("compiler") == compiler and row.get("dataset") == dataset
        and row.get("schedule") == schedule and row.get("processing_time", "")
        and (threads is None or int(row.get("threads", "0")) == threads)
    ]
    return statistics.median(values) if values else None


def count_full_executions(dataset_count: int, repetitions: int, warmups: int) -> int:
    per_dataset = (repetitions + warmups) * (1 + len(SCHEDULES) * len(THREAD_COUNTS))
    return dataset_count * per_dataset


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("smoke", "full"), default="smoke",
                        help="smoke is the default; full runs the complete configured matrix")
    parser.add_argument("--compiler", choices=("gcc", "icpx"), default=None)
    parser.add_argument("--experiment-id", default=None,
                        help="Reuse an ID to resume that experiment without duplicating completed cases")
    parser.add_argument("--smoke-dataset", choices=SMOKE_DATASETS_2D, default="64",
                        help="2D dataset used by smoke mode")
    parser.add_argument("--timeout-seconds", type=float, default=None,
                        help="Optional per-execution timeout, useful for bounded pilots")
    parser.add_argument("--plan-only", action="store_true",
                        help="Show the selected datasets and execution count without running anything")
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()

    if not sys.platform.startswith("linux") or not Path("/proc/stat").is_file():
        parser.error("Linux /proc is required for resource measurements")
    env_values = read_env(ROOT / ".env")
    compiler_choice = args.compiler or (
        "icpx" if Path(env_values.get("CXX_DEFAULT", "")).name == "icpx" else "gcc"
    )
    compiler_setting = env_values.get("CXX_ICPX" if compiler_choice == "icpx" else "CXX_GCC",
                                      compiler_choice)
    compiler = shlex.split(compiler_setting)[0] if compiler_setting else compiler_choice
    _, compiler_version = compiler_info(compiler)
    repetitions = int(env_values.get("BENCHMARK_REPETITIONS", "10"))
    warmups = int(env_values.get("BENCHMARK_WARMUP", "2"))
    if repetitions < 1 or warmups < 0:
        parser.error("BENCHMARK_REPETITIONS must be positive and BENCHMARK_WARMUP non-negative")
    proc_bind = env_values.get("OMP_PROC_BIND", "close")
    places = env_values.get("OMP_PLACES", "cores")
    if "BENCHMARK_MAX_SERVER_CPU_PERCENT" in env_values:
        try:
            load_limit = float(env_values["BENCHMARK_MAX_SERVER_CPU_PERCENT"])
            idle_wait = float(env_values.get("BENCHMARK_SERVER_IDLE_WAIT_SECONDS", "0"))
        except ValueError:
            parser.error("Server-load gate settings must be numeric")
        if not 0 <= load_limit <= 100 or idle_wait < 0:
            parser.error("Server-load threshold must be 0..100 and wait seconds non-negative")
    if "BENCHMARK_TIMEOUT_SECONDS" in env_values:
        try:
            configured_timeout = float(env_values["BENCHMARK_TIMEOUT_SECONDS"])
        except ValueError:
            parser.error("BENCHMARK_TIMEOUT_SECONDS must be numeric")
        if configured_timeout <= 0:
            parser.error("BENCHMARK_TIMEOUT_SECONDS must be positive")
    experiment_id = args.experiment_id or (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    )
    if not re.fullmatch(r"[A-Za-z0-9._-]+", experiment_id):
        parser.error("experiment ID may contain only letters, digits, dot, underscore, and hyphen")
    results_dir = args.results_dir.resolve()
    experiment_csv = results_dir / "experiments.csv"
    cpu_csv = results_dir / "cpu_usage.csv"
    error_csv = results_dir / "errors.csv"
    if args.timeout_seconds is not None and args.timeout_seconds <= 0:
        parser.error("--timeout-seconds must be positive")
    datasets = selected_datasets(args.mode, args.smoke_dataset)
    if args.plan_only:
        if args.mode == "full":
            executions = count_full_executions(len(datasets), repetitions, warmups)
            print(f"Planned executions including warmups: {executions} per compiler")
            print(f"Measurements: {len(datasets) * (1 + len(SCHEDULES) * len(THREAD_COUNTS)) * repetitions}")
            print(f"Warmups: {len(datasets) * (1 + len(SCHEDULES) * len(THREAD_COUNTS)) * warmups}")
        else:
            print(f"Smoke plan: dataset {args.smoke_dataset}, 7 executions, no warmups")
        print(f"Selected datasets: {len(datasets)}")
        return 0
    build_dir = ROOT / ("build-icpx" if compiler_choice == "icpx" else "build-gcc")
    bin_dir = build_dir / "bin"
    required_targets = {"hausdorff_2d_sequential", "hausdorff_2d_static",
                        "hausdorff_2d_static1", "hausdorff_2d_dynamic"}
    if args.mode == "full":
        required_targets |= {"hausdorff_3d_sequential", "hausdorff_3d_static",
                             "hausdorff_3d_static1", "hausdorff_3d_dynamic"}
    missing = sorted(name for name in required_targets if not (bin_dir / name).is_file())
    if missing:
        parser.error(f"Missing executables in {bin_dir}: {', '.join(missing)}")
    cpu_check = subprocess.run(
        [
            sys.executable, str(ROOT / "scripts" / "cpu_frequency.py"),
            "--check", "--experiment-id", experiment_id,
            "--csv", str(results_dir / "cpu_frequency.csv"),
        ],
        cwd=ROOT, capture_output=True, text=True,
    )
    if cpu_check.stdout:
        print(cpu_check.stdout.strip())
    if cpu_check.returncode != 0:
        if cpu_check.stderr:
            print(cpu_check.stderr.strip(), file=sys.stderr)
        print("CPUFreq preflight failed; no benchmark was started.", file=sys.stderr)
        return 2
    if args.mode == "full":
        print(f"Planned executions including warmups: "
              f"{count_full_executions(len(datasets), repetitions, warmups)}")
    print(f"Mode={args.mode}; compiler={compiler_choice}; dataset_count={len(datasets)}")
    print(f"Experiment ID: {experiment_id}")
    completed = existing_cases(experiment_csv, experiment_id)
    measurements = prior_measurements(experiment_csv, experiment_id)
    commit = git_commit()
    order_index = last_order_index(experiment_csv, experiment_id)

    for dataset in datasets:
        input_bytes = input_size_bytes(dataset)
        tasks = build_tasks(dataset, compiler_choice, args.mode, repetitions, warmups, experiment_id)
        for task in tasks:
            case_id = task_case_id(compiler_choice, dataset, task)
            if case_id in completed:
                continue
            order_index += 1
            executable_path = bin_dir / str(task["executable"])
            run_env = os.environ.copy()
            run_env.update({
                "OMP_NUM_THREADS": str(task["threads"]),
                "OMP_PROC_BIND": proc_bind,
                "OMP_PLACES": places,
                "OMP_DYNAMIC": "FALSE",
                "OMP_DISPLAY_ENV": "FALSE",
            })
            for key in ("BENCHMARK_MAX_SERVER_CPU_PERCENT",
                        "BENCHMARK_SERVER_IDLE_WAIT_SECONDS",
                        "BENCHMARK_TIMEOUT_SECONDS"):
                if key in env_values:
                    run_env[key] = env_values[key]
            if args.timeout_seconds is not None:
                run_env["BENCHMARK_TIMEOUT_SECONDS"] = str(args.timeout_seconds)
            cpu_metadata = cpu_experiment_metadata()
            outcome = run_one(task, dataset, executable_path, run_env,
                              cpu_csv, experiment_id, case_id)
            metrics = outcome["metrics"]
            now = datetime.now(timezone.utc).isoformat()
            row: dict[str, object] = {
                "experiment_id": experiment_id, "case_id": case_id,
                "timestamp": now, "git_commit": commit,
                "compiler": compiler_choice, "compiler_version": compiler_version,
                "dimension": dataset["dimension"], "dataset": dataset["dataset"],
                "width": metrics.get("width", dataset["width"]),
                "height": metrics.get("height", dataset["height"]),
                "depth": metrics.get("depth", dataset["depth"]),
                "total_elements": int(dataset["width"]) * int(dataset["height"]) * int(dataset["depth"]),
                "input_size_bytes": input_bytes, "input_size_mb": f"{input_bytes / (1024 * 1024):.6f}",
                "schedule": task["schedule"], "threads": task["threads"],
                "thread_class": "physical_cores" if int(task["threads"]) <= 18 else "logical_threads",
                "repetition": task["repetition"],
                "warmup_index": task["warmup_index"],
                "run_kind": task["run_kind"], "run_status": outcome["run_status"],
                "load_time": metrics.get("load_time", ""),
                "preparation_time": metrics.get("preparation_time", ""),
                "processing_time": metrics.get("processing_time", ""),
                "execution_time": outcome["execution_time"],
                "hausdorff_distance": metrics.get("hausdorff_distance", ""),
                "process_cpu_time": outcome["process_cpu_time"],
                "cpu_usage_percent": outcome["cpu_usage_percent"],
                "current_ram_mb": outcome["current_ram_mb"],
                "peak_ram_mb": outcome["peak_ram_mb"],
                "server_cpu_usage_percent": outcome["server_cpu_usage_percent"],
                "server_memory_used_mb": outcome["server_memory_used_mb"],
                "cpu_frequency_mhz": outcome["cpu_frequency_mhz"],
                "cpu_frequency_source": outcome["cpu_frequency_source"],
                "speedup": "", "efficiency": "", "openmp_speedup": "",
                "omp_num_threads": task["threads"], "omp_proc_bind": proc_bind,
                "omp_places": places, "affinity_verified": outcome["affinity_verified"],
                "worker_affinity_masks": outcome["worker_affinity_masks"],
                "order_index": order_index,
                **cpu_metadata,
            }
            if task["run_kind"] == "measurement" and outcome["run_status"] == "ok":
                baseline = median_time(measurements, compiler_choice,
                                       str(dataset["dataset"]), "sequential")
                processing = float(str(metrics["processing_time"]))
                if baseline and processing > 0 and task["schedule"] != "sequential":
                    speedup = baseline / processing
                    row["speedup"] = f"{speedup:.9f}"
                    row["efficiency"] = f"{speedup / int(task['threads']):.9f}"
                omp_baseline = median_time(
                    measurements, compiler_choice, str(dataset["dataset"]),
                    str(task["schedule"]), 1,
                )
                if task["schedule"] != "sequential":
                    if int(task["threads"]) == 1:
                        row["openmp_speedup"] = "1.000000000"
                    elif omp_baseline and processing > 0:
                        row["openmp_speedup"] = f"{omp_baseline / processing:.9f}"
            append_csv(experiment_csv, EXPERIMENT_COLUMNS, row)
            if task["run_kind"] == "measurement" and outcome["run_status"] == "ok":
                measurements.append({key: str(value) for key, value in row.items()})
            completed.add(case_id)
            if outcome["run_status"] != "ok":
                append_csv(error_csv, ERROR_COLUMNS, {
                    "experiment_id": experiment_id, "case_id": case_id,
                    "timestamp": now, "compiler": compiler_choice,
                    "dataset": dataset["dataset"], "executable": task["executable"],
                    "return_code": outcome["return_code"], "error": outcome["error"],
                })
                print(f"FAILED {dataset['dataset']} {task['executable']}: {outcome['error']}",
                      file=sys.stderr)
            else:
                print(f"OK {dataset['dataset']} {task['schedule']} "
                      f"threads={task['threads']} {task['run_kind']} "
                      f"processing={metrics['processing_time']}s")

    print(f"Experiment rows: {experiment_csv}")
    print(f"CPU samples: {cpu_csv}")
    print(f"Errors: {error_csv}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(2)
