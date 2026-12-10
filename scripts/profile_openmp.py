#!/usr/bin/env python3
"""Generate one isolated Extrae/Paraver trace for an OpenMP executable."""

from __future__ import annotations

import argparse
import ctypes.util
import html
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCHEDULES = ("static", "static1", "dynamic")
DATASET_3D_PAIRS = {"A0-A1", "C0-C1", "E0-E1"}
EXTRAE_OMP_LIBS = (
    "libomptrace.so", "libompitrace.so", "libompitrace2.so", "libomptrace2.so",
)


def read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        raise RuntimeError(f".env not found: {path}")
    for line_number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, raw_value = stripped.split("=", 1)
        key = key.strip()
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            raise RuntimeError(f"Invalid .env key on line {line_number}")
        try:
            values[key] = " ".join(shlex.split(raw_value, comments=True, posix=True))
        except ValueError as error:
            raise RuntimeError(f"Invalid .env syntax on line {line_number}") from error
    return values


def find_executable(name: str, home: Path | None = None) -> Path | None:
    if home:
        candidate = home / "bin" / name
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return candidate.resolve()
    found = shutil.which(name)
    return Path(found).resolve() if found else None


def run_version(command: Path | None) -> str:
    if command is None:
        return "not installed"
    try:
        result = subprocess.run([str(command), "--version"], capture_output=True,
                                text=True, timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return "installed; version unavailable"
    output = (result.stdout + result.stderr).strip().splitlines()
    return output[0].strip() if output else "installed; version unavailable"


def package_version_for(path: Path | None) -> str:
    if path is None:
        return "not installed"
    result = subprocess.run(["dpkg-query", "-S", str(path)], capture_output=True,
                            text=True, check=False)
    package_line = next((line for line in result.stdout.splitlines() if ":" in line), "")
    package = package_line.split(":", 1)[0].strip()
    if not package:
        return "installed; package version unavailable"
    version = subprocess.run(
        ["dpkg-query", "-W", "-f=${Version}", package],
        capture_output=True, text=True, check=False,
    )
    return version.stdout.strip() or "installed; package version unavailable"


def find_extrae_home(env_values: dict[str, str]) -> Path | None:
    configured = env_values.get("EXTRAE_HOME") or os.environ.get("EXTRAE_HOME")
    if configured:
        candidate = Path(configured).expanduser().resolve()
        if candidate.is_dir():
            return candidate
    extrae = find_executable("extrae")
    return extrae.parent.parent if extrae else None


def locate_openmp_library(extrae_home: Path | None) -> Path | None:
    if extrae_home is None:
        return None
    library_dir = extrae_home / "lib"
    return next((library_dir / name for name in EXTRAE_OMP_LIBS
                 if (library_dir / name).is_file()), None)


def runtime_libraries(binary: Path | None) -> list[str]:
    if binary is None:
        return []
    result = subprocess.run(["ldd", str(binary)], capture_output=True,
                            text=True, check=False)
    names = []
    for line in result.stdout.splitlines():
        match = re.search(r"\b(lib(?:gomp|iomp5|omp)\.so[^\s]*)\s+=>", line)
        if match:
            names.append(match.group(1))
    return sorted(set(names))


def tool_report(env_values: dict[str, str]) -> tuple[dict[str, object], bool]:
    extrae_home = find_extrae_home(env_values)
    extrae = find_executable("extrae", extrae_home)
    merger = find_executable("mpi2prv", extrae_home)
    paraver = find_executable("wxparaver") or find_executable("paraver")
    omp_library = locate_openmp_library(extrae_home)
    report: dict[str, object] = {
        "extrae_home": str(extrae_home) if extrae_home else "",
        "extrae": {"path": str(extrae) if extrae else "", "version": run_version(extrae)},
        "mpi2prv": {"path": str(merger) if merger else "",
                    "status": "available" if merger else "not installed"},
        "paraver": {"path": str(paraver) if paraver else "",
                    "version": package_version_for(paraver)},
        "openmp_trace_library": str(omp_library) if omp_library else "not installed",
        "dependencies": {
            name: ctypes.util.find_library(name) or "not found"
            for name in ("xml2", "unwind", "z", "mpi", "papi", "bfd")
        },
        "mpi_tools": {
            name: str(find_executable(name)) if find_executable(name) else "not installed"
            for name in ("mpicc", "mpicxx", "mpirun")
        },
        "application_openmp_runtimes": {
            compiler: runtime_libraries(
                ROOT / f"build-{compiler}" / "bin" / "hausdorff_2d_static"
            )
            for compiler in ("gcc", "icpx")
        },
        "compatibility_note": (
            "The installed application binaries link GNU libgomp and Intel libiomp5, "
            "respectively. Extrae must be built with --enable-openmp-gnu and "
            "--enable-openmp-intel; the package-specific instrumentation support "
            "cannot be verified until Extrae is installed. Extrae's installation "
            "guide also documents MPI and PAPI as required configure inputs."
        ),
    }
    ready = bool(extrae_home and extrae and merger and omp_library)
    return report, ready


def dataset_inputs(dimension: str, dataset: str) -> tuple[Path, ...]:
    if dimension == "2D":
        if not re.fullmatch(r"(?:64|128|256|512|1024)(?:s|d|w|dd)?", dataset):
            raise RuntimeError("2D dataset must be one of the selected directory names")
        directory = ROOT / "datasets" / "2D" / dataset
        inputs = (directory / "a.png", directory / "b.png")
    else:
        if dataset not in DATASET_3D_PAIRS:
            raise RuntimeError("3D dataset must be A0-A1, C0-C1, or E0-E1")
        first, second = dataset.split("-", 1)
        base = ROOT / "datasets" / "3D" / "Thresholded Hepatocyte Cells (BBBC026)"
        inputs = (base / first, base / second)
    if any(not path.exists() for path in inputs):
        raise RuntimeError(f"Dataset inputs are missing for {dimension} {dataset}")
    return inputs


def extrae_xml(template: Path, extrae_home: Path, trace_dir: Path) -> str:
    raw = template.read_text(encoding="utf-8")
    rendered = raw.replace("@EXTRAE_HOME@", html.escape(str(extrae_home), quote=True))
    rendered = rendered.replace("@TRACE_DIR@", html.escape(str(trace_dir), quote=True))
    if "@EXTRAE_" in rendered or "@TRACE_DIR@" in rendered:
        raise RuntimeError("Extrae XML template contains unresolved placeholders")
    return rendered


def make_trace_path(compiler: str, dimension: str, dataset: str, schedule: str,
                    threads: int, experiment_id: str) -> Path:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"{timestamp}-{uuid.uuid4().hex[:8]}"
    return (ROOT / "traces" / compiler / dimension.lower() / dataset / schedule
            / f"{threads}threads" / experiment_id / run_id)


def write_manifest(path: Path, manifest: dict[str, object]) -> None:
    temporary = path.with_suffix(".json.tmp")
    with temporary.open("x", encoding="utf-8") as file:
        json.dump(manifest, file, indent=2, sort_keys=True)
        file.write("\n")
        file.flush()
        os.fsync(file.fileno())
    temporary.replace(path)


def profile(args: argparse.Namespace, env_values: dict[str, str]) -> int:
    extrae_home = find_extrae_home(env_values)
    extrae = find_executable("extrae", extrae_home)
    merger = find_executable("mpi2prv", extrae_home)
    omp_library = locate_openmp_library(extrae_home)
    if not extrae_home or not extrae or not merger or not omp_library:
        raise RuntimeError(
            "Extrae is not ready: requires EXTRAE_HOME/bin/extrae, "
            "EXTRAE_HOME/bin/mpi2prv, and an OpenMP trace library in EXTRAE_HOME/lib"
        )

    dimension = args.dimension.upper()
    inputs = dataset_inputs(dimension, args.dataset)
    binary = ROOT / f"build-{args.compiler}" / "bin" / (
        f"hausdorff_{dimension.lower()}_{args.schedule}"
    )
    if not binary.is_file() or not os.access(binary, os.X_OK):
        raise RuntimeError(f"Instrumented executable not found: {binary}")
    if not runtime_libraries(binary):
        raise RuntimeError(f"Could not identify the executable OpenMP runtime: {binary}")

    thread_raw = str(args.threads or env_values.get("OMP_THREADS", "1"))
    if not thread_raw.isdigit() or int(thread_raw) < 1:
        raise RuntimeError("OMP_NUM_THREADS must be a positive integer")
    threads = int(thread_raw)
    experiment_id = args.experiment_id or (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        + "-" + uuid.uuid4().hex[:8]
    )
    if not re.fullmatch(r"[A-Za-z0-9._-]+", experiment_id):
        raise RuntimeError("Invalid experiment ID")

    trace_dir = make_trace_path(args.compiler, dimension, args.dataset,
                                args.schedule, threads, experiment_id)
    trace_dir.mkdir(parents=True, exist_ok=False)
    config_path = trace_dir / "extrae-openmp.xml"
    template = ROOT / "scripts" / "extrae_openmp.xml.in"
    config_path.write_text(extrae_xml(template, extrae_home, trace_dir), encoding="utf-8")

    command = [str(binary), f"--benchmark-{dimension.lower()}"]
    command.extend(str(path) for path in inputs)
    env = os.environ.copy()
    env.update({
        "EXTRAE_HOME": str(extrae_home),
        "EXTRAE_CONFIG_FILE": str(config_path),
        "EXTRAE_ON": "1",
        "EXTRAE_PROGRAM_NAME": "hausdorff",
        "EXTRAE_DIR": str(trace_dir),
        "EXTRAE_FINAL_DIR": str(trace_dir),
        "OMP_NUM_THREADS": str(threads),
        "OMP_PROC_BIND": env_values.get("OMP_PROC_BIND", "close"),
        "OMP_PLACES": env_values.get("OMP_PLACES", "cores"),
        "OMP_DYNAMIC": "FALSE",
    })
    ld_library_path = env.get("LD_LIBRARY_PATH", "")
    env["LD_LIBRARY_PATH"] = (
        f"{extrae_home / 'lib'}:{ld_library_path}" if ld_library_path
        else str(extrae_home / "lib")
    )
    existing_preload = env.get("LD_PRELOAD", "").strip()
    env["LD_PRELOAD"] = (
        f"{omp_library}:{existing_preload}" if existing_preload else str(omp_library)
    )

    started = time.monotonic()
    timeout = args.timeout_seconds
    try:
        result = subprocess.run(command, cwd=trace_dir, env=env, capture_output=True,
                                text=True, timeout=timeout, check=False)
        (trace_dir / "application.stdout").write_text(result.stdout, encoding="utf-8")
        (trace_dir / "application.stderr").write_text(result.stderr, encoding="utf-8")
        elapsed = time.monotonic() - started
        status = "application_failed" if result.returncode else "trace_merge_pending"
        merge_return_code: int | None = None
        merge_error = ""
        trace_files: list[str] = []
        if result.returncode == 0:
            mpits_files = sorted(trace_dir.rglob("*.mpits"))
            if len(mpits_files) != 1:
                status = "merge_input_missing_or_ambiguous"
                merge_error = f"Expected one .mpits file, found {len(mpits_files)}"
            else:
                prv_path = trace_dir / "hausdorff.prv"
                merged = subprocess.run(
                    [str(merger), "-f", str(mpits_files[0]), "-o", str(prv_path)],
                    cwd=trace_dir, capture_output=True, text=True,
                    timeout=timeout, check=False,
                )
                (trace_dir / "mpi2prv.stdout").write_text(merged.stdout, encoding="utf-8")
                (trace_dir / "mpi2prv.stderr").write_text(merged.stderr, encoding="utf-8")
                merge_return_code = merged.returncode
                status = "complete" if merged.returncode == 0 and prv_path.is_file() else "merge_failed"
                if status != "complete":
                    merge_error = f"mpi2prv exited with status {merged.returncode}"
        trace_files = sorted(
            str(path.relative_to(trace_dir)) for path in trace_dir.rglob("*")
            if path.is_file() and path.suffix in (".prv", ".pcf", ".row", ".mpit", ".mpits")
        )
        manifest = {
            "experiment_id": experiment_id,
            "status": status,
            "compiler": args.compiler,
            "compiler_version": run_version(Path(shutil.which(
                env_values.get("CXX_ICPX" if args.compiler == "icpx" else "CXX_GCC",
                               args.compiler)
            ) or "")),
            "dimension": dimension,
            "dataset": args.dataset,
            "schedule": args.schedule,
            "threads": threads,
            "omp_proc_bind": env["OMP_PROC_BIND"],
            "omp_places": env["OMP_PLACES"],
            "binary": str(binary),
            "application_openmp_runtimes": runtime_libraries(binary),
            "extrae_version": run_version(extrae),
            "extrae_openmp_library": str(omp_library),
            "instrumented_execution_seconds": round(elapsed, 9),
            "application_return_code": result.returncode,
            "merge_return_code": merge_return_code,
            "merge_error": merge_error,
            "trace_files": trace_files,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "instrumented_timing_is_not_for_primary_speedup": True,
        }
        write_manifest(trace_dir / "manifest.json", manifest)
    except subprocess.TimeoutExpired as error:
        (trace_dir / "application.stdout").write_text(
            error.stdout.decode(errors="replace") if isinstance(error.stdout, bytes)
            else error.stdout or "", encoding="utf-8",
        )
        (trace_dir / "application.stderr").write_text(
            error.stderr.decode(errors="replace") if isinstance(error.stderr, bytes)
            else error.stderr or "", encoding="utf-8",
        )
        write_manifest(trace_dir / "manifest.json", {
            "experiment_id": experiment_id, "status": "timeout",
            "compiler": args.compiler, "dimension": dimension,
            "dataset": args.dataset, "schedule": args.schedule,
            "threads": threads, "trace_files": [],
            "instrumented_timing_is_not_for_primary_speedup": True,
        })
        raise RuntimeError(f"Instrumented run timed out; preserved partial output at {trace_dir}") from error

    print(f"Trace run status: {status}")
    print(f"Trace directory: {trace_dir}")
    if status != "complete":
        raise RuntimeError(f"Trace generation did not complete: {merge_error or status}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="report tools, versions, dependencies, and OpenMP runtimes")
    parser.add_argument("--compiler", choices=("gcc", "icpx"), default=None)
    parser.add_argument("--dimension", choices=("2d", "3d"))
    parser.add_argument("--dataset")
    parser.add_argument("--schedule", choices=SCHEDULES)
    parser.add_argument("--threads", type=int, default=None)
    parser.add_argument("--experiment-id")
    parser.add_argument("--timeout-seconds", type=float, default=None)
    args = parser.parse_args()
    try:
        env_values = read_env(ROOT / ".env")
        report, ready = tool_report(env_values)
        if args.check:
            print(json.dumps(report, indent=2, sort_keys=True))
            return 0 if ready else 1
        if not all((args.compiler, args.dimension, args.dataset, args.schedule)):
            parser.error("--compiler, --dimension, --dataset, and --schedule are required")
        if args.threads is not None and args.threads < 1:
            parser.error("--threads must be positive")
        if args.timeout_seconds is not None and args.timeout_seconds <= 0:
            parser.error("--timeout-seconds must be positive")
        return profile(args, env_values)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
