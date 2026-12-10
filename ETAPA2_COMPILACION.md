# ETAPA 2: INSTRUCCIONES DE COMPILACIÓN

## Compiladores Requeridos

1. **C++ 17 Compatible Compiler**
   - Visual Studio 2019+ (recommended)
   - GCC 7+
   - Clang 5+

2. **CMake 3.10+**
   - Descargar desde https://cmake.org/download/

## Compilación en Windows (Visual Studio)

### Opción 1: Usando CMake

`powershell
# Crear directorio de compilación
mkdir build
cd build

# Configurar con CMake
cmake -G "Visual Studio 17 2022" -A x64 -DCMAKE_BUILD_TYPE=Release ..

# Compilar
cmake --build . --config Release --parallel 4

# Los ejecutables estarán en:
# - bin/Release/hausdorff_2d_seq.exe
# - bin/Release/hausdorff_3d_seq.exe
`

### Opción 2: Compilación Manual con cl.exe

`ash
# Desde Visual Studio Developer Command Prompt

# 2D Version
cl /O2 /W4 /EHsc /std:c++17 src\hausdorff_2d_sequential.cpp /Fehausdorff_2d_seq.exe

# 3D Version
cl /O2 /W4 /EHsc /std:c++17 src\hausdorff_3d_sequential.cpp /Fehausdorff_3d_seq.exe
`

## Compilación en Linux/macOS (GCC/Clang)

`ash
# Crear directorio de compilación
mkdir -p build
cd build

# Configurar con CMake
cmake -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=Release ..

# Compilar
cmake --build . --parallel 4

# Los ejecutables estarán en:
# - bin/hausdorff_2d_seq
# - bin/hausdorff_3d_seq
`

## Compilación Manual (GCC)

`ash
# 2D Version
g++ -O3 -std=c++17 -Wall -Wextra src/hausdorff_2d_sequential.cpp -o hausdorff_2d_seq

# 3D Version
g++ -O3 -std=c++17 -Wall -Wextra src/hausdorff_3d_sequential.cpp -o hausdorff_3d_seq
`

## Ejecución

`ash
# 2D Version
./hausdorff_2d_seq
# Generará: build/results/hausdorff_2d_sequential.csv

# 3D Version
./hausdorff_3d_seq
# Generará: build/results/hausdorff_3d_sequential.csv
`

## Notas Importantes

- **Sin OpenMP**: Las versiones actuales son completamente secuenciales, sin paralelización
- **Datos Sintéticos**: Se generan esferas de prueba automáticamente
- **CSV Output**: Cada ejecución agrega una fila al archivo CSV
- **Mediciones Incluidas**:
  - Tiempo total de ejecución
  - Tiempo de CPU
  - Consumo de RAM (pico)
  - Tiempo de carga de datos
  - Tiempo de preparación
  - Tiempo de cálculo de Hausdorff
  - Distancia Hausdorff calculada

