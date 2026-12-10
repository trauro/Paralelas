#!/usr/bin/env python3
"""Inspect, configure, log, and restore Linux CPUFreq settings for experiments."""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import signal
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SYSFS_ROOT = Path("/sys/devices/system/cpu")
EXPECTED_CPUS = 36
EXPECTED_DRIVER = "intel_cpufreq"
TARGET_MAX_KHZ = 2_300_000
CSV_COLUMNS = (
    "experiment_id", "timestamp", "event", "logical_cpu_id", "policy",
    "driver", "turbo_enabled", "turbo_interface", "governor",
    "available_governors", "scaling_min_freq_khz", "scaling_max_freq_khz",
    "cpuinfo_max_freq_khz", "observed_frequency_khz", "frequency_source",
    "configuration_ok", "details",
)


def parse_cpu_list(raw: str) -> set[int]:
    result: set[int] = set()
    for item in raw.split(","):
        if not item:
            continue
        if "-" in item:
            start, end = (int(value) for value in item.split("-", 1))
            if end < start:
                raise ValueError(f"Invalid CPU range: {item}")
            result.update(range(start, end + 1))
        else:
            result.add(int(item))
    return result


def read_text(path: Path) -> str:
    return path.read_text(encoding="ascii").strip()


def read_optional(path: Path) -> str:
    try:
        return read_text(path)
    except (OSError, UnicodeError):
        return ""


def cpu_ids(sysfs_root: Path) -> list[int]:
    online_file = sysfs_root / "online"
    if online_file.is_file():
        ids = parse_cpu_list(read_text(online_file))
    else:
        ids = {
            int(match.group(1))
            for path in sysfs_root.glob("cpu[0-9]*")
            if (match := re.fullmatch(r"cpu([0-9]+)", path.name))
        }
    return sorted(ids)


def policy_for_cpu(sysfs_root: Path, cpu_id: int) -> Path:
    cpu_frequency = sysfs_root / f"cpu{cpu_id}" / "cpufreq"
    if cpu_frequency.is_dir():
        return cpu_frequency.resolve(strict=True)

    for policy in sorted((sysfs_root / "cpufreq").glob("policy[0-9]*")):
        affected = read_optional(policy / "affected_cpus")
        related = read_optional(policy / "related_cpus")
        members = parse_cpu_list(affected or related)
        if cpu_id in members:
            return policy.resolve(strict=True)
    raise RuntimeError(f"No CPUFreq policy found for logical CPU {cpu_id}")


def discover_policies(sysfs_root: Path, expected_cpus: int) -> tuple[list[int], dict[int, Path]]:
    ids = cpu_ids(sysfs_root)
    expected_ids = list(range(expected_cpus))
    if ids != expected_ids:
        raise RuntimeError(
            f"Expected online logical CPUs 0-{expected_cpus - 1}; found {ids}"
        )
    mappings = {cpu_id: policy_for_cpu(sysfs_root, cpu_id) for cpu_id in ids}
    policies = {path for path in mappings.values()}
    if not policies:
        raise RuntimeError("No CPUFreq policies are available")
    return ids, mappings


def turbo_interfaces(sysfs_root: Path) -> list[tuple[str, Path, str]]:
    interfaces: list[tuple[str, Path, str]] = []
    no_turbo = sysfs_root / "intel_pstate" / "no_turbo"
    boost = sysfs_root / "cpufreq" / "boost"
    if no_turbo.is_file():
        interfaces.append(("intel_pstate.no_turbo", no_turbo, "1"))
    if boost.is_file():
        interfaces.append(("cpufreq.boost", boost, "0"))
    if not interfaces:
        raise RuntimeError(
            "Turbo state is not exposed by intel_pstate/no_turbo or cpufreq/boost"
        )
    return interfaces


def turbo_status(sysfs_root: Path) -> tuple[str, str]:
    states: list[bool] = []
    names: list[str] = []
    for name, path, _ in turbo_interfaces(sysfs_root):
        raw = read_text(path)
        if name.endswith("no_turbo") and raw in {"0", "1"}:
            states.append(raw == "0")
        elif name.endswith("boost") and raw in {"0", "1"}:
            states.append(raw == "1")
        else:
            raise RuntimeError(f"Unrecognized Turbo Boost state in {path}: {raw!r}")
        names.append(name)
    if len(set(states)) != 1:
        raise RuntimeError("Turbo interfaces report conflicting states")
    return ("true" if states[0] else "false", ",".join(names))


def observed_frequency(policy: Path) -> tuple[str, str]:
    for filename in ("cpuinfo_cur_freq", "scaling_cur_freq"):
        raw = read_optional(policy / filename)
        if raw.isdigit() and int(raw) > 0:
            return raw, filename
    return "", ""


def snapshot(
    sysfs_root: Path, expected_cpus: int, expected_driver: str = EXPECTED_DRIVER
) -> tuple[list[dict[str, str]], bool]:
    ids, mappings = discover_policies(sysfs_root, expected_cpus)
    turbo_enabled, turbo_names = turbo_status(sysfs_root)
    rows: list[dict[str, str]] = []
    all_ok = turbo_enabled == "false"
    for cpu_id in ids:
        policy = mappings[cpu_id]
        driver = read_optional(policy / "scaling_driver")
        governor = read_optional(policy / "scaling_governor")
        available = read_optional(policy / "scaling_available_governors")
        min_freq = read_optional(policy / "scaling_min_freq")
        max_freq = read_optional(policy / "scaling_max_freq")
        cpuinfo_max = read_optional(policy / "cpuinfo_max_freq")
        observed, source = observed_frequency(policy)
        performance_available = "performance" in available.split()
        cpu_ok = (
            driver == expected_driver
            and min_freq.isdigit()
            and max_freq.isdigit()
            and int(min_freq) <= int(max_freq)
            and int(max_freq) == TARGET_MAX_KHZ
            and (not performance_available or governor == "performance")
        )
        all_ok = all_ok and cpu_ok
        rows.append({
            "logical_cpu_id": str(cpu_id),
            "policy": policy.name,
            "driver": driver,
            "turbo_enabled": turbo_enabled,
            "turbo_interface": turbo_names,
            "governor": governor,
            "available_governors": available,
            "scaling_min_freq_khz": min_freq,
            "scaling_max_freq_khz": max_freq,
            "cpuinfo_max_freq_khz": cpuinfo_max,
            "observed_frequency_khz": observed,
            "frequency_source": source,
            "configuration_ok": str(cpu_ok).lower(),
            "details": "",
        })
    return rows, all_ok


def append_snapshot(
    csv_path: Path, experiment_id: str, event: str,
    rows: list[dict[str, str]], details: str = "",
) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    exists = csv_path.is_file() and csv_path.stat().st_size > 0
    if exists:
        with csv_path.open(newline="", encoding="utf-8") as file:
            header = tuple(next(csv.reader(file), []))
        if header != CSV_COLUMNS:
            raise RuntimeError(f"CPU-frequency CSV has an incompatible header: {csv_path}")
    timestamp = datetime.now(timezone.utc).isoformat()
    with csv_path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        if not exists:
            writer.writeheader()
        for row in rows:
            writer.writerow({
                "experiment_id": experiment_id,
                "timestamp": timestamp,
                "event": event,
                **row,
                "details": details or row.get("details", ""),
            })
        file.flush()
        os.fsync(file.fileno())


def write_sysfs(path: Path, value: str) -> None:
    try:
        with path.open("w", encoding="ascii") as file:
            file.write(value + "\n")
        return
    except PermissionError:
        sudo = shutil.which("sudo")
        if not sudo:
            raise RuntimeError(
                f"Permission denied writing {path}; sudo is required for CPUFreq control"
            )
        subprocess.run(
            [sudo, "-A", "tee", str(path)],
            input=value + "\n",
            text=True,
            stdout=subprocess.DEVNULL,
            check=True,
        )


def relative_sysfs_path(sysfs_root: Path, path: Path) -> str:
    resolved_root = sysfs_root.resolve()
    resolved_path = path.resolve(strict=True)
    try:
        relative = resolved_path.relative_to(resolved_root)
    except ValueError as error:
        raise RuntimeError(f"Refusing CPUFreq path outside sysfs root: {path}") from error
    return relative.as_posix()


def save_state(path: Path, state: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def capture_original_state(
    sysfs_root: Path, expected_cpus: int,
) -> dict[str, object]:
    ids, mappings = discover_policies(sysfs_root, expected_cpus)
    turbo = [
        {"path": relative_sysfs_path(sysfs_root, path), "value": read_text(path)}
        for _, path, _ in turbo_interfaces(sysfs_root)
    ]
    policies: dict[str, dict[str, str]] = {}
    for cpu_id in ids:
        policy = mappings[cpu_id]
        relative = relative_sysfs_path(sysfs_root, policy)
        if relative in policies:
            continue
        values = {
            name: read_optional(policy / name)
            for name in ("scaling_min_freq", "scaling_max_freq", "scaling_governor")
        }
        if not all(values.values()):
            raise RuntimeError(f"Cannot capture complete original policy state: {policy}")
        policies[relative] = values
    return {
        "version": 1,
        "experiment_id": "",
        "expected_cpus": expected_cpus,
        "restored": False,
        "turbo": turbo,
        "policies": policies,
    }


def validate_restore_path(sysfs_root: Path, relative: str, allowed: re.Pattern[str]) -> Path:
    if not allowed.fullmatch(relative):
        raise RuntimeError(f"Refusing unexpected path in CPU state file: {relative}")
    path = sysfs_root / relative
    relative_sysfs_path(sysfs_root, path)
    return path


def restore_state(
    state_file: Path, sysfs_root: Path, csv_path: Path, experiment_id: str,
) -> None:
    state = json.loads(state_file.read_text(encoding="utf-8"))
    if state.get("version") != 1 or state.get("restored"):
        raise RuntimeError(f"Invalid or already-restored CPU state: {state_file}")
    if state.get("sysfs_root") != str(sysfs_root.resolve()):
        raise RuntimeError("CPU state file belongs to a different sysfs root")
    policy_path = re.compile(
        r"cpufreq/policy[0-9]+/(scaling_min_freq|scaling_max_freq|scaling_governor)"
    )
    turbo_path = re.compile(r"(intel_pstate/no_turbo|cpufreq/boost)")
    errors: list[str] = []
    turbo_enabled_before = []

    for item in state["turbo"]:
        relative = str(item["path"])
        value = str(item["value"])
        if relative == "intel_pstate/no_turbo" and value in {"0", "1"}:
            turbo_enabled_before.append(value == "0")
        elif relative == "cpufreq/boost" and value in {"0", "1"}:
            turbo_enabled_before.append(value == "1")
    if not turbo_enabled_before or len(set(turbo_enabled_before)) != 1:
        raise RuntimeError("CPU state file has missing or conflicting original Turbo states")
    original_turbo_enabled = turbo_enabled_before[0]

    for item in state["turbo"]:
        try:
            path = validate_restore_path(sysfs_root, str(item["path"]), turbo_path)
            write_sysfs(path, str(item["value"]))
        except (OSError, RuntimeError, subprocess.SubprocessError) as error:
            errors.append(str(error))

    turbo_enabled_for_restore = False
    try:
        current_turbo, _ = turbo_status(sysfs_root)
        turbo_enabled_for_restore = current_turbo == "true"
        if turbo_enabled_for_restore != original_turbo_enabled:
            errors.append("Original Turbo state was not restored")
    except (OSError, RuntimeError, ValueError) as error:
        errors.append(str(error))

    restored_limits: dict[str, tuple[str, str]] = {}
    for relative, values in state["policies"].items():
        try:
            base = sysfs_root / relative
            relative_sysfs_path(sysfs_root, base)
            if not (base / "scaling_max_freq").is_file():
                raise RuntimeError(f"CPUFreq policy disappeared: {relative}")
            original_max = int(values["scaling_max_freq"])
            original_min = int(values["scaling_min_freq"])
            restored_max = (
                original_max if turbo_enabled_for_restore
                else min(original_max, TARGET_MAX_KHZ)
            )
            restored_min = min(original_min, restored_max)
            restored_limits[relative] = (str(restored_min), str(restored_max))

            for name, value in (
                ("scaling_max_freq", restored_max),
                ("scaling_min_freq", restored_min),
                ("scaling_governor", values["scaling_governor"]),
            ):
                path = validate_restore_path(sysfs_root, f"{relative}/{name}", policy_path)
                write_sysfs(path, str(value))
        except (OSError, RuntimeError, subprocess.SubprocessError) as error:
            errors.append(str(error))

    expected_cpus = int(state["expected_cpus"])
    try:
        for relative, values in state["policies"].items():
            base = sysfs_root / relative
            if relative not in restored_limits:
                continue
            restored_min, restored_max = restored_limits[relative]
            expected_values = {
                "scaling_min_freq": restored_min,
                "scaling_max_freq": restored_max,
                "scaling_governor": str(values["scaling_governor"]),
            }
            for name, expected in expected_values.items():
                if read_optional(base / name) != expected:
                    errors.append(f"Could not restore {relative}/{name}")
        for item in state["turbo"]:
            path = sysfs_root / str(item["path"])
            if read_optional(path) != str(item["value"]):
                errors.append(f"Could not restore {item['path']}")
    except (OSError, RuntimeError, ValueError) as error:
        errors.append(str(error))

    try:
        rows, _ = snapshot(sysfs_root, expected_cpus)
        details = ""
        if not turbo_enabled_for_restore and any(
            int(values["scaling_max_freq"]) > TARGET_MAX_KHZ
            for values in state["policies"].values()
        ):
            details = (
                "Original maximum above 2300000 kHz was capped because "
                "Turbo Boost remains disabled."
            )
        append_snapshot(
            csv_path, experiment_id, "restored" if not errors else "restore_failed",
            rows, "; ".join(filter(None, (details, "; ".join(errors)))),
        )
    except (OSError, RuntimeError, ValueError) as error:
        errors.append(str(error))

    if errors:
        raise RuntimeError("CPU-frequency restore failed: " + "; ".join(errors))
    state["restored"] = True
    state["restored_at"] = datetime.now(timezone.utc).isoformat()
    save_state(state_file, state)


def configure(
    experiment_id: str, state_file: Path, csv_path: Path,
    sysfs_root: Path, expected_cpus: int,
) -> None:
    if state_file.exists():
        raise RuntimeError(f"Refusing to overwrite CPU state file: {state_file}")
    rows, _ = snapshot(sysfs_root, expected_cpus)
    drivers = {row["driver"] for row in rows}
    if drivers != {EXPECTED_DRIVER}:
        raise RuntimeError(
            f"Unsupported CPUFreq driver(s) {sorted(drivers)}; "
            f"expected {EXPECTED_DRIVER}. No settings were changed."
        )
    state = capture_original_state(sysfs_root, expected_cpus)
    state["experiment_id"] = experiment_id
    state["sysfs_root"] = str(sysfs_root.resolve())
    append_snapshot(csv_path, experiment_id, "before", rows)
    save_state(state_file, state)

    try:
        for _, path, target in turbo_interfaces(sysfs_root):
            if read_text(path) != target:
                write_sysfs(path, target)

        _, mappings = discover_policies(sysfs_root, expected_cpus)
        for policy in sorted(set(mappings.values())):
            minimum = int(read_text(policy / "scaling_min_freq"))
            if minimum > TARGET_MAX_KHZ:
                write_sysfs(policy / "scaling_min_freq", str(TARGET_MAX_KHZ))
            if read_text(policy / "scaling_max_freq") != str(TARGET_MAX_KHZ):
                write_sysfs(policy / "scaling_max_freq", str(TARGET_MAX_KHZ))
            available = read_optional(policy / "scaling_available_governors").split()
            if "performance" in available and read_text(policy / "scaling_governor") != "performance":
                write_sysfs(policy / "scaling_governor", "performance")

        rows, ok = snapshot(sysfs_root, expected_cpus)
        append_snapshot(csv_path, experiment_id, "configured", rows)
        if not ok:
            raise RuntimeError(
                "CPUFreq verification failed: expected turbo disabled, driver "
                f"{EXPECTED_DRIVER}, governor performance when available, and "
                f"maximum {TARGET_MAX_KHZ} kHz for all {expected_cpus} logical CPUs"
            )
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        log_error = ""
        try:
            rows, _ = snapshot(sysfs_root, expected_cpus)
            append_snapshot(
                csv_path, experiment_id, "configuration_failed", rows, str(error),
            )
        except (OSError, ValueError, RuntimeError) as logging_error:
            log_error = f"; failed to log configuration error: {logging_error}"
        try:
            restore_state(state_file, sysfs_root, csv_path, experiment_id)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as restore_error:
            raise RuntimeError(
                f"CPUFreq configuration failed ({error}); automatic restoration "
                f"also failed ({restore_error}){log_error}. State preserved at {state_file}"
            ) from error
        raise RuntimeError(
            f"CPUFreq configuration failed and original settings were restored: {error}{log_error}"
        ) from error


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="read and validate current settings")
    mode.add_argument("--configure", action="store_true", help="apply the experiment CPU profile")
    mode.add_argument("--restore", action="store_true", help="restore a saved original profile")
    parser.add_argument("--experiment-id", default=None)
    parser.add_argument("--state-file", type=Path)
    parser.add_argument("--csv", type=Path, default=ROOT / "results" / "cpu_frequency.csv")
    parser.add_argument("--sysfs-root", type=Path, default=SYSFS_ROOT,
                        help=argparse.SUPPRESS)
    parser.add_argument("--expected-cpus", type=int, default=EXPECTED_CPUS,
                        help=argparse.SUPPRESS)
    parser.add_argument("--expected-driver", default=EXPECTED_DRIVER,
                        help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.configure:
        def abort_configuration(signum, _frame):
            raise RuntimeError(f"received signal {signum} during CPUFreq configuration")

        signal.signal(signal.SIGINT, abort_configuration)
        signal.signal(signal.SIGTERM, abort_configuration)
    experiment_id = args.experiment_id or datetime.now(timezone.utc).strftime(
        "cpu-check-%Y%m%dT%H%M%SZ"
    )
    if not re.fullmatch(r"[A-Za-z0-9._-]+", experiment_id):
        parser.error("experiment ID may contain only letters, digits, dot, underscore, and hyphen")
    try:
        if args.check:
            rows, ok = snapshot(args.sysfs_root, args.expected_cpus, args.expected_driver)
            append_snapshot(args.csv, experiment_id, "check", rows)
            print(
                f"CPUFreq check: {'PASS' if ok else 'FAIL'}; "
                f"logical CPUs={len(rows)}; CSV={args.csv}"
            )
            if not ok:
                return 1
        elif args.configure:
            if not args.state_file:
                parser.error("--configure requires --state-file")
            configure(
                experiment_id, args.state_file, args.csv,
                args.sysfs_root, args.expected_cpus,
            )
            print(f"CPUFreq configured and verified; original state: {args.state_file}")
        else:
            if not args.state_file:
                parser.error("--restore requires --state-file")
            restore_state(args.state_file, args.sysfs_root, args.csv, experiment_id)
            print(f"Original CPUFreq settings restored from {args.state_file}")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
