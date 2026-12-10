#!/bin/bash
# ETAPA 4: Validación de Implementaciones OpenMP (versión Bash)
# Verifica que las 6 implementaciones paralelas calculan correctamente
# la distancia de Hausdorff comparándolas con las versiones secuenciales.

set -e

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILD_DIR="${BUILD_DIR:-build-gcc}"
if [[ "$BUILD_DIR" != /* ]]; then
    BUILD_DIR="$PROJECT_ROOT/$BUILD_DIR"
fi
BUILD_BIN_DIR="$BUILD_DIR/bin"
RESULTS_DIR="$PROJECT_ROOT/build/results"
RUN_ID="$(date +%Y%m%dT%H%M%S)_$$"
RUN_WORK_DIR="$RESULTS_DIR/validation_runs/$RUN_ID"
CSV_FILE="$RESULTS_DIR/validation_${RUN_ID}.csv"
COMPILER_LABEL="${VALIDATION_COMPILER:-unknown}"
case "${BUILD_DIR##*/}" in
    *icpx*) COMPILER_LABEL="${VALIDATION_COMPILER:-icpx}" ;;
    *gcc*) COMPILER_LABEL="${VALIDATION_COMPILER:-gcc}" ;;
esac

# Tolerancias numéricas
ABSOLUTE_TOL="0.0000000001"
RELATIVE_TOL="0.000000001"

# Colores
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Función: Extraer distancia Hausdorff de la salida
extract_distance() {
    local output="$1"
    printf '%s\n' "$output" |
        grep -ioE 'Hausdorff[[:space:]]+Dist:[[:space:]]*-?[0-9]+([.][0-9]+)?' |
        grep -oE -- '-?[0-9]+([.][0-9]+)?' |
        head -n 1 || true
}

# Función: Comparar dos números con tolerancia
compare_results() {
    local seq_result="$1"
    local par_result="$2"
    
    # Calcular error absoluto
    local abs_error=$(echo "$seq_result - $par_result" | bc -l | sed 's/^-//')
    
    # Calcular error relativo
    local rel_error="0"
    if (( $(echo "$seq_result != 0" | bc -l) )); then
        rel_error=$(echo "$abs_error / $seq_result" | bc -l)
    fi
    
    # Comparar con tolerancias
    if (( $(echo "$abs_error <= $ABSOLUTE_TOL" | bc -l) )); then
        echo "PASS|$abs_error|$rel_error"
    elif (( $(echo "$rel_error <= $RELATIVE_TOL" | bc -l) )); then
        echo "PASS|$abs_error|$rel_error"
    else
        echo "FAIL|$abs_error|$rel_error"
    fi
}

# Función: Ejecutar un ejecutable
run_executable() {
    local exe_path="$1"
    local num_threads="$2"
    
    if [ ! -x "$exe_path" ]; then
        printf 'ERROR||Executable not found or not executable\n'
        return 0
    fi
    
    local output=""
    if output=$(cd "$RUN_WORK_DIR" && timeout 60 env OMP_NUM_THREADS="$num_threads" "$exe_path" 2>&1); then
        local distance=$(extract_distance "$output")
        if [ -z "$distance" ]; then
            printf 'ERROR||Hausdorff Dist result not found in output\n'
        else
            printf 'SUCCESS|%s|\n' "$distance"
        fi
    else
        printf 'ERROR||Timeout or execution error\n'
    fi
}

record_failure() {
    local experiment_id="$1"
    local dimension="$2"
    local schedule="$3"
    local threads="$4"
    local sequential_result="$5"
    local error_message="$6"

    printf '%s,%s,%s,default,%s,%s,%s,,,,FAIL,"%s"\n' \
        "$experiment_id" "$COMPILER_LABEL" "$dimension" \
        "$(csv_schedule "$schedule")" "$threads" \
        "$sequential_result" "$error_message" >> "$CSV_FILE"
}

sequential_executable() {
    printf '%s/hausdorff_%sd_sequential\n' "$BUILD_BIN_DIR" "$1"
}

parallel_executable() {
    printf '%s/hausdorff_%sd_%s\n' "$BUILD_BIN_DIR" "$1" "$2"
}

csv_schedule() {
    if [ "$1" = "static1" ]; then
        printf '"static,1"'
    else
        printf '%s' "$1"
    fi
}

# Función: Validar una dimensión
validate_dimension() {
    local dim="$1"
    local dimension="${dim}D"
    local par_versions=("static" "static1" "dynamic")
    local thread_counts=(1 2 4 8 18 36)
    
    echo ""
    echo "🔍 Validando dimensión $dimension..."
    echo ""
    
    local seq_exe
    seq_exe=$(sequential_executable "$dim")
    local seq_result=""
    local seq_error=""
    local seq_status=""
    local result
    result=$(run_executable "$seq_exe" 1)
    IFS='|' read -r seq_status seq_result seq_error <<< "$result"

    if [ "$seq_status" = "SUCCESS" ]; then
        echo -e "${GREEN}✅ Sequential $dimension result: $seq_result${NC}"
    else
        echo -e "${RED}❌ Failed to run sequential $dimension: $seq_error${NC}"
    fi
    
    for version in "${par_versions[@]}"; do
        local par_exe
        par_exe=$(parallel_executable "$dim" "$version")

        for threads in "${thread_counts[@]}"; do
            local exp_id="${RUN_ID}_${dimension}_${version}_t${threads}"

            if [ "$seq_status" != "SUCCESS" ]; then
                record_failure "$exp_id" "$dim" "$version" "$threads" "" \
                    "Sequential reference failed: $seq_error"
                continue
            fi

            local run_result
            run_result=$(run_executable "$par_exe" "$threads")
            local status par_result error_message
            IFS='|' read -r status par_result error_message <<< "$run_result"

            if [ "$status" != "SUCCESS" ]; then
                record_failure "$exp_id" "$dim" "$version" "$threads" \
                    "$seq_result" "$error_message"
                echo -e "${RED}❌ $exp_id: $error_message${NC}"
                continue
            fi

            local comp_result
            comp_result=$(compare_results "$seq_result" "$par_result")
            IFS='|' read -r validation abs_err rel_err <<< "$comp_result"

            printf '%s,%s,%s,default,%s,%s,%s,%s,%s,%s,%s,\n' \
                "$exp_id" "$COMPILER_LABEL" "$dim" \
                "$(csv_schedule "$version")" "$threads" \
                "$seq_result" "$par_result" "$abs_err" "$rel_err" "$validation" \
                >> "$CSV_FILE"

            if [ "$validation" = "PASS" ]; then
                echo -e "${GREEN}✅ $exp_id: PASS${NC} (err=$abs_err)"
            else
                echo -e "${RED}❌ $exp_id: FAIL${NC} (err=$abs_err)"
            fi
        done
    done
}

if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    return 0
fi

set -o noclobber
mkdir -p "$RESULTS_DIR/validation_runs"
mkdir "$RUN_WORK_DIR"
mkdir "$RUN_WORK_DIR/results"
printf '%s\n' \
    'experiment_id,compiler,dimension,dataset,schedule,threads,sequential_result,parallel_result,absolute_error,relative_error,validation_status,error_message' \
    > "$CSV_FILE"

# Main
echo "╔════════════════════════════════════════════════════════════════╗"
echo "║          ETAPA 4: Validación de Implementaciones OpenMP       ║"
echo "╚════════════════════════════════════════════════════════════════╝"
echo ""

# Contar ejecutables
exe_count=0
if [ -d "$BUILD_BIN_DIR" ]; then
    exe_count=$(find "$BUILD_BIN_DIR" -maxdepth 1 -type f -name "hausdorff_*" | wc -l)
fi
echo "✅ Encontrados $exe_count ejecutables en $BUILD_BIN_DIR"
echo ""

# Validar 2D
validate_dimension "2"

# Validar 3D
validate_dimension "3"

# Resumen
echo ""
echo "════════════════════════════════════════════════════════════════"
echo "✅ Validación completada"
echo "📊 Resultados guardados en: $CSV_FILE"
echo "════════════════════════════════════════════════════════════════"
echo ""

# Mostrar resumen
passed=$(awk -F, 'NR > 1 && $11 == "PASS" { count++ } END { print count + 0 }' "$CSV_FILE")
total=$(awk 'END { print NR - 1 }' "$CSV_FILE")
failed=$((total - passed))
success_rate=$(awk -v passed="$passed" -v total="$total" \
    'BEGIN { if (total) printf "%.1f", 100 * passed / total; else print "0.0" }')

echo "Resumen:"
echo "  Total pruebas: $total"
echo "  Pasadas: $passed"
echo "  Fallidas: $failed"
echo "  Éxito: ${success_rate}%"
echo ""

if [ "$total" -gt 0 ] && [ "$passed" -eq "$total" ]; then
    echo -e "${GREEN}✅ TODAS LAS VALIDACIONES PASARON${NC}"
    exit 0
else
    echo -e "${RED}❌ ALGUNAS VALIDACIONES FALLARON${NC}"
    exit 1
fi
