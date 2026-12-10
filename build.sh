#!/bin/bash

# ETAPA 2.1: Build script for Hausdorff Distance - Linux/Unix version
# ==================================================================
# This script replaces build.ps1 with bash-compatible version for Linux

set -e  # Exit on first error

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'  # No Color

# Script name
SCRIPT_NAME=$(basename "$0")

# Configuration
CMAKE_GENERATOR="Unix Makefiles"
BUILD_TYPE="Release"
PARALLEL_JOBS=18

# Parse command line arguments
CLEAN=false
TEST=false
CXX_COMPILER="g++"
VERBOSE=false

usage() {
    echo "Usage: $SCRIPT_NAME [options]"
    echo ""
    echo "Options:"
    echo "  -c, --clean              Clean build directory before compilation"
    echo "  -t, --test               Run tests after compilation"
    echo "  -g, --gcc                Use GCC compiler (default)"
    echo "  -i, --icpx               Use Intel ICPX compiler"
    echo "  -v, --verbose            Verbose output"
    echo "  -j, --jobs N             Number of parallel jobs (default: 18)"
    echo "  -h, --help               Display this help message"
    echo ""
    exit 0
}

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -c|--clean)
            CLEAN=true
            shift
            ;;
        -t|--test)
            TEST=true
            shift
            ;;
        -g|--gcc)
            CXX_COMPILER="g++"
            shift
            ;;
        -i|--icpx)
            CXX_COMPILER="icpx"
            shift
            ;;
        -v|--verbose)
            VERBOSE=true
            shift
            ;;
        -j|--jobs)
            PARALLEL_JOBS="$2"
            shift 2
            ;;
        -h|--help)
            usage
            ;;
        *)
            echo -e "${RED}Error: Unknown option $1${NC}"
            usage
            ;;
    esac
done

if [ "$CXX_COMPILER" = "icpx" ]; then
    BUILD_DIR="build-icpx"
else
    BUILD_DIR="build-gcc"
fi
RESULTS_DIR="${BUILD_DIR}/results"
BIN_DIR="${BUILD_DIR}/bin"

# Color output functions
print_header() {
    echo -e "\n${CYAN}════════════════════════════════════════════════════${NC}"
    echo -e "${CYAN}$1${NC}"
    echo -e "${CYAN}════════════════════════════════════════════════════${NC}\n"
}

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

print_info() {
    echo -e "${YELLOW}• $1${NC}"
}

# Main script starts here
print_header "ETAPA 2.1: COMPILACIÓN - LINUX"

# Validation
if [ ! -f "CMakeLists.txt" ]; then
    print_error "CMakeLists.txt no encontrado"
    exit 1
fi

if [ ! -f "src/Profiler.h" ]; then
    print_error "src/Profiler.h no encontrado"
    exit 1
fi

if [ ! -f "src/hausdorff_2d_sequential.cpp" ]; then
    print_error "src/hausdorff_2d_sequential.cpp no encontrado"
    exit 1
fi

if [ ! -f "src/hausdorff_3d_sequential.cpp" ]; then
    print_error "src/hausdorff_3d_sequential.cpp no encontrado"
    exit 1
fi

print_success "Archivos validados"

# Check compiler availability
print_info "Verificando compilador: $CXX_COMPILER"
if ! command -v "$CXX_COMPILER" &> /dev/null; then
    print_error "Compilador $CXX_COMPILER no encontrado"
    exit 1
fi

COMPILER_VERSION=$("$CXX_COMPILER" --version | head -n1)
print_success "Compilador disponible: $COMPILER_VERSION"

# Check CMake
if ! command -v cmake &> /dev/null; then
    print_error "CMake no encontrado"
    exit 1
fi

CMAKE_VERSION=$(cmake --version | head -n1)
print_success "CMake disponible: $CMAKE_VERSION"

# Clean if requested
if [ "$CLEAN" = true ]; then
    print_info "Limpiando directorio de compilación..."
    if [ -d "$BUILD_DIR" ]; then
        rm -rf "$BUILD_DIR"
        print_success "Directorio '$BUILD_DIR' eliminado"
    fi
fi

# Create directories
if [ ! -d "$BUILD_DIR" ]; then
    mkdir -p "$BUILD_DIR"
    print_success "Directorio de compilación creado: $BUILD_DIR"
fi

if [ ! -d "$RESULTS_DIR" ]; then
    mkdir -p "$RESULTS_DIR"
    print_success "Directorio de resultados creado: $RESULTS_DIR"
fi

if [ ! -d "$BIN_DIR" ]; then
    mkdir -p "$BIN_DIR"
    print_success "Directorio de binarios creado: $BIN_DIR"
fi

# Navigate to build directory
cd "$BUILD_DIR"

# Run CMake configuration
echo ""
print_info "Ejecutando CMake..."
if [ "$VERBOSE" = true ]; then
    if ! cmake -G "$CMAKE_GENERATOR" \
              -DCMAKE_CXX_COMPILER="$CXX_COMPILER" \
              -DCMAKE_BUILD_TYPE="$BUILD_TYPE" \
              -DCMAKE_RUNTIME_OUTPUT_DIRECTORY="$PWD/bin" \
              -DCMAKE_VERBOSE_MAKEFILE=ON \
              ..; then
        cd ..
        print_error "Error durante CMake"
        exit 1
    fi
else
    if ! cmake -G "$CMAKE_GENERATOR" \
              -DCMAKE_CXX_COMPILER="$CXX_COMPILER" \
              -DCMAKE_BUILD_TYPE="$BUILD_TYPE" \
              -DCMAKE_RUNTIME_OUTPUT_DIRECTORY="$PWD/bin" \
              .. > /dev/null 2>&1; then
        cd ..
        print_error "Error durante CMake"
        exit 1
    fi
fi

print_success "CMake completado exitosamente"

# Build solution
echo ""
print_info "Compilando solución con $PARALLEL_JOBS jobs paralelos..."
if [ "$VERBOSE" = true ]; then
    if ! cmake --build . --config "$BUILD_TYPE" --parallel "$PARALLEL_JOBS"; then
        cd ..
        print_error "Error durante compilación"
        exit 1
    fi
else
    if ! cmake --build . --config "$BUILD_TYPE" --parallel "$PARALLEL_JOBS" > /dev/null 2>&1; then
        cd ..
        print_error "Error durante compilación"
        exit 1
    fi
fi

print_success "Compilación completada exitosamente"

# List executables
echo ""
print_info "Ejecutables generados:"
EXE_COUNT=0
for exe in bin/*; do
    if [ -f "$exe" ] && [ -x "$exe" ]; then
        print_success "$(basename "$exe")"
        EXE_COUNT=$((EXE_COUNT + 1))
    fi
done

if [ $EXE_COUNT -eq 0 ]; then
    cd ..
    print_warning "No se encontraron ejecutables"
    exit 1
fi

# Run tests if requested
if [ "$TEST" = true ]; then
    echo ""
    print_info "Ejecutando pruebas..."
    for exe in bin/*; do
        if [ -f "$exe" ] && [ -x "$exe" ]; then
            echo ""
            print_info "Ejecutando: $(basename "$exe")"
            if ! "$exe"; then
                print_warning "Prueba finalizó con error (código: $?)"
            fi
        fi
    done
fi

# Return to project root
cd ..

echo ""
print_header "✓ Build completado exitosamente"

exit 0
