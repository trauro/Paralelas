#!/usr/bin/env bash

set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

usage() {
    cat <<'EOF'
Usage: bash scripts/run_all.sh MODE [options]

Modes (choose one):
  --check         Read and validate CPUFreq state; does not change it.
  --test          Run Python tests and a short 2D smoke experiment.
  --full          Run the full benchmark matrix for one compiler.
  --resume [ID]   Resume the latest full experiment, or the specified ID.
  --plots-only    Generate plots from existing CSV files.

Options:
  --compiler gcc|icpx
  --experiment-id ID
  --force         Replace existing plot outputs (only with --plots-only).
EOF
}

mode=""
compiler=""
experiment_id=""
force_plots=false

while (($#)); do
    case "$1" in
        --check|--test|--full|--resume|--plots-only)
            if [[ -n "$mode" ]]; then
                echo "ERROR: choose exactly one mode." >&2
                usage >&2
                exit 2
            fi
            mode="$1"
            shift
            if [[ "$mode" == "--resume" && $# -gt 0 && "$1" != -* ]]; then
                experiment_id="$1"
                shift
            fi
            ;;
        --compiler)
            (($# >= 2)) || { echo "ERROR: --compiler requires gcc or icpx." >&2; exit 2; }
            compiler="$2"
            shift 2
            ;;
        --experiment-id)
            (($# >= 2)) || { echo "ERROR: --experiment-id requires a value." >&2; exit 2; }
            experiment_id="$2"
            shift 2
            ;;
        --force)
            force_plots=true
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "ERROR: unknown option: $1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

if [[ -z "$mode" ]]; then
    usage >&2
    exit 2
fi
if [[ -n "$compiler" && "$compiler" != "gcc" && "$compiler" != "icpx" ]]; then
    echo "ERROR: compiler must be gcc or icpx." >&2
    exit 2
fi
if [[ "$force_plots" == true && "$mode" != "--plots-only" ]]; then
    echo "ERROR: --force is only valid with --plots-only." >&2
    exit 2
fi
if [[ "$mode" == "--plots-only" ]]; then
    plot_args=()
    [[ "$force_plots" == true ]] && plot_args+=(--force)
    exec python3 scripts/plot_stage8.py "${plot_args[@]}"
fi

if [[ "$mode" == "--check" ]]; then
    check_id="cpu-check-$(date -u +%Y%m%dT%H%M%SZ)-$$"
    exec python3 scripts/cpu_frequency.py --check \
        --experiment-id "$check_id" \
        --csv "$ROOT/results/cpu_frequency.csv"
fi

if [[ "$mode" == "--test" ]]; then
    python3 -m unittest discover -s scripts -p 'test_*.py'
fi

if [[ "$mode" == "--resume" && -z "$experiment_id" ]]; then
    latest_id="$ROOT/results/latest_full_experiment_id"
    if [[ ! -s "$latest_id" ]]; then
        echo "ERROR: no saved full experiment ID; pass --resume ID." >&2
        exit 2
    fi
    IFS= read -r experiment_id < "$latest_id"
fi

if [[ -z "$experiment_id" ]]; then
    experiment_id="$(python3 -c 'from datetime import datetime, timezone; import uuid; print(datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8])')"
fi
if [[ ! "$experiment_id" =~ ^[A-Za-z0-9._-]+$ ]]; then
    echo "ERROR: invalid experiment ID." >&2
    exit 2
fi

benchmark_mode="full"
if [[ "$mode" == "--test" ]]; then
    benchmark_mode="smoke"
fi
plan_args=(--mode "$benchmark_mode" --plan-only)
run_args=(--mode "$benchmark_mode" --experiment-id "$experiment_id")
if [[ -n "$compiler" ]]; then
    plan_args+=(--compiler "$compiler")
    run_args+=(--compiler "$compiler")
fi
python3 scripts/run_benchmarks.py "${plan_args[@]}"

mkdir -p "$ROOT/results"
if [[ "$mode" == "--full" ]]; then
    printf '%s\n' "$experiment_id" > "$ROOT/results/latest_full_experiment_id"
fi
state_token="$(date -u +%Y%m%dT%H%M%SZ)-$$"
state_file="$ROOT/results/cpu_frequency_state_${experiment_id}_${state_token}.json"

restore_cpu() {
    exit_status=$?
    trap - EXIT INT TERM
    if [[ -s "$state_file" ]]; then
        if restore_needed="$(python3 -c 'import json, sys; print(str(not json.load(open(sys.argv[1], encoding="utf-8"))["restored"]).lower())' "$state_file")"; then
            if [[ "$restore_needed" == true ]]; then
                echo "Restoring original CPUFreq settings..."
                if ! python3 scripts/cpu_frequency.py --restore \
                    --experiment-id "$experiment_id" \
                    --state-file "$state_file" \
                    --csv "$ROOT/results/cpu_frequency.csv"; then
                    echo "ERROR: automatic CPUFreq restoration failed; preserve $state_file and restore manually." >&2
                    if [[ "$exit_status" -eq 0 ]]; then
                        exit_status=1
                    fi
                fi
            elif [[ "$restore_needed" != false ]]; then
                echo "ERROR: cannot determine whether CPUFreq needs restoration; preserve $state_file." >&2
                if [[ "$exit_status" -eq 0 ]]; then
                    exit_status=1
                fi
            fi
        else
            echo "ERROR: cannot read CPUFreq state; preserve $state_file and restore manually." >&2
            if [[ "$exit_status" -eq 0 ]]; then
                exit_status=1
            fi
        fi
    fi
    exit "$exit_status"
}

trap restore_cpu EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

python3 scripts/cpu_frequency.py --configure \
    --experiment-id "$experiment_id" \
    --state-file "$state_file" \
    --csv "$ROOT/results/cpu_frequency.csv"

python3 scripts/run_benchmarks.py "${run_args[@]}"
