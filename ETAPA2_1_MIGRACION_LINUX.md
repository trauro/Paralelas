# ETAPA 2.1: Migración al Servidor Linux

**Fecha**: 2026-12-10  
**Estado**: Completado  
**Objetivo**: Configurar compilación y ejecución en servidor Linux remoto

═══════════════════════════════════════════════════════════════════

## RESUMEN DE CAMBIOS

### Archivos Creados

1. **build.sh** - Script de compilación compatible con Linux
   - Reemplaza build.ps1 (PowerShell)
   - Compilación con CMake en Unix Makefiles
   - Soporte para GCC e Intel ICPX
   - Opciones: --clean, --test, --gcc, --icpx, --verbose, --jobs

2. **.env.example** - Plantilla de configuración
   - Variables SSH (SSH_IP, SSH_USER, REMOTE_PROJECT_PATH)
   - Configuración de compiladores
   - Parámetros OpenMP (para futuro)
   - Configuración de benchmark

3. **remote.sh** - Helper para gestión SSH
   - setup: Inicializar .env
   - status: Verificar conexión
   - build: Compilar remotamente
   - test: Ejecutar pruebas
   - pull-results: Descargar resultados
   - push-code: Subir código

4. **.gitignore** - Actualizado
   - .env (configuración local)
   - Archivos compilados
   - Directorios de build

### Archivos Eliminados

- **build.ps1** - Reemplazado por build.sh

### Archivos Modificados

- **CMakeLists.txt** - Verificado compatible con Linux
  - Ya tiene configuración para Unix Makefiles
  - Compatible con GCC e ICPX
  - Flags -O3 ya configurados para Linux

═══════════════════════════════════════════════════════════════════

## CONFIGURACIÓN RÁPIDA

### Paso 1: Crear .env desde plantilla

```bash
cp .env.example .env
# Editar .env con credenciales SSH
```

### Paso 2: Verificar conexión

```bash
bash remote.sh setup
bash remote.sh status
```

### Paso 3: Compilar en servidor

```bash
# Opción 1: Compilar remotamente
bash remote.sh build

# Opción 2: Usar SSH interactivo
bash remote.sh ssh
# Una vez conectado:
cd /Datos_2TB/Proyecto/Paralelas\ final/Paralelas
bash build.sh
```

═══════════════════════════════════════════════════════════════════

## DESCRIPCIÓN TÉCNICA

### build.sh (Linux)

**Características:**
- Compilación secuencial (sin OpenMP)
- Compatible con GCC e Intel ICPX
- Validación de dependencias (CMake, compilador)
- Creación automática de directorios
- Salida formateada con colores
- Compilación paralela (configurable)

**Opciones:**
```bash
-c, --clean      Limpiar directorio de compilación
-t, --test       Ejecutar pruebas después de compilar
-g, --gcc        Usar compilador GCC (default)
-i, --icpx       Usar compilador Intel ICPX
-v, --verbose    Salida detallada
-j, --jobs N     Número de jobs paralelos
-h, --help       Mostrar ayuda
```

**Uso:**
```bash
bash build.sh                    # Compilación estándar con GCC
bash build.sh --clean --test     # Limpiar y ejecutar pruebas
bash build.sh --icpx -j 36       # Compilar con Intel ICPX, 36 jobs
bash build.sh --verbose          # Compilación detallada
```

### remote.sh (Gestión SSH)

**Funciones:**
- Cargar configuración desde .env
- Validar conexión SSH
- Ejecutar comandos remotos
- Transferir archivos
- Descargar resultados

**Requisitos:**
- SSH configurado (claves públicas/privadas)
- Acceso SSH al servidor
- Mismo proyecto en servidor remoto

**Workflow:**
```bash
# Inicial
bash remote.sh setup              # Crear .env
bash remote.sh status             # Verificar conexión

# Desarrollo
bash remote.sh push-code          # Sincronizar código
bash remote.sh build --clean      # Compilar remotamente
bash remote.sh test               # Ejecutar pruebas
bash remote.sh pull-results       # Descargar datos

# Interactivo
bash remote.sh ssh                # Shell remoto
```

═══════════════════════════════════════════════════════════════════

## CONFIGURACIÓN DEL SERVIDOR

### Variables de Configuración (.env)

```bash
# SSH Connection
SSH_IP=10.66.66.1
SSH_USER=rodrigo
SSH_PASSWORD=              # Usar SSH keys, no contraseñas
REMOTE_PROJECT_PATH="/Datos_2TB/Proyecto/Paralelas final/Paralelas"

# C++ Compilers
CXX_GCC=g++
CXX_ICPX=icpx
CXX_DEFAULT=g++

# OpenMP (para futuro)
OMP_THREADS=36
OMP_PROC_BIND=close
OMP_PLACES=cores

# Benchmark
BENCHMARK_REPETITIONS=3
BENCHMARK_WARMUP=1

# Build
CMAKE_GENERATOR=Unix\ Makefiles
BUILD_TYPE=Release
PARALLEL_JOBS=18
```

### Hardware del Servidor

```
Procesador:   Intel Xeon E5-2697 v4
Núcleos:      18 físicos, 36 lógicos
Memoria:      32 GB DDR4
Sistema:      Linux
```

═══════════════════════════════════════════════════════════════════

## VERIFICACIÓN EN SERVIDOR LINUX

### Compiladores Disponibles

```bash
# Verificar GCC
g++ --version
# Esperado: g++ (GCC) 7.0+

# Verificar Intel ICPX
icpx --version
# Si no está disponible, instalar Intel oneAPI
```

### Compilación Secuencial

```bash
# Conectar al servidor
ssh rodrigo@10.66.66.1

# Navegar al proyecto
cd "/Datos_2TB/Proyecto/Paralelas final/Paralelas"

# Compilar con GCC
bash build.sh --gcc

# Compilar con Intel ICPX
bash build.sh --icpx
```

### Validar Mediciones (Etapa 2)

```bash
# Ejecutar versión 2D
./build/bin/hausdorff_2d_seq
# Verifica:
# - Tiempo de carga
# - Tiempo de procesamiento
# - Uso de CPU
# - Consumo de RAM
# - Archivo CSV generado

# Ejecutar versión 3D
./build/bin/hausdorff_3d_seq
```

### Verificar Archivos de Resultado

```bash
# Ver CSVs generados
ls -la build/results/
cat build/results/hausdorff_2d_sequential.csv
cat build/results/hausdorff_3d_sequential.csv
```

═══════════════════════════════════════════════════════════════════

## TROUBLESHOOTING

### SSH Connection Failed
```bash
# Verificar configuración
bash remote.sh status

# Debug SSH
ssh -vvv rodrigo@10.66.66.1

# Verificar claves SSH
ls ~/.ssh/id_rsa
ssh-add ~/.ssh/id_rsa
```

### Compiler Not Found
```bash
# Verificar disponibilidad
which g++
which icpx

# Verificar módulos Intel oneAPI
source /opt/intel/oneapi/setvars.sh
icpx --version
```

### CMake Not Found
```bash
# Instalar CMake en servidor
sudo apt-get install cmake  # Debian/Ubuntu
sudo yum install cmake      # RHEL/CentOS
```

### Permisos de Archivo
```bash
# Hacer scripts ejecutables
chmod +x build.sh
chmod +x remote.sh

# En servidor remoto
chmod +x /Datos_2TB/Proyecto/Paralelas\ final/Paralelas/build.sh
```

═══════════════════════════════════════════════════════════════════

## ESTRUCTURA DE DIRECTORIOS DESPUÉS DE COMPILAR

```
Paralelas/
├── src/
│   ├── hausdorff_2d_sequential.cpp
│   ├── hausdorff_3d_sequential.cpp
│   ├── Profiler.h
│   └── BoolVolume.h
│
├── build/
│   ├── bin/
│   │   ├── hausdorff_2d_seq
│   │   └── hausdorff_3d_seq
│   └── results/
│       ├── hausdorff_2d_sequential.csv
│       └── hausdorff_3d_sequential.csv
│
├── CMakeLists.txt
├── build.sh                    # NUEVO
├── remote.sh                   # NUEVO
├── .env                        # NO subir a git
├── .env.example               # NUEVO
└── .gitignore                 # ACTUALIZADO

[build.ps1 eliminado]
```

═══════════════════════════════════════════════════════════════════

## PRÓXIMOS PASOS

1. **Configurar .env** con credenciales SSH
2. **Verificar conexión** con `remote.sh status`
3. **Compilar remotamente** con `remote.sh build`
4. **Validar resultados** con `remote.sh pull-results`
5. **Prepararse para OpenMP** (ETAPA 3)

═══════════════════════════════════════════════════════════════════

## NOTAS IMPORTANTES

- ✓ No se elimina ningún código
- ✓ Mediciones de ETAPA 2 se conservan
- ✓ Compilación idéntica lógica (GCC vs ICPX)
- ✓ Rutas con espacios soportadas
- ✓ SSH keys como método preferido
- ✓ Proyecto listo para paralelización OpenMP

═══════════════════════════════════════════════════════════════════
