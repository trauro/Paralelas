cmake_minimum_required(VERSION 3.10)
project(HausdorffDistanceParallel)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Find OpenMP
find_package(OpenMP REQUIRED)
find_package(OpenCV REQUIRED COMPONENTS core imgcodecs)

# Platform-specific settings
if(MSVC)
    set(CMAKE_CXX_FLAGS_RELEASE "${CMAKE_CXX_FLAGS_RELEASE} /O2 /W4")
else()
    set(CMAKE_CXX_FLAGS_RELEASE "${CMAKE_CXX_FLAGS_RELEASE} -O3 -Wall -Wextra")
endif()

# Include directories
include_directories(${CMAKE_CURRENT_SOURCE_DIR}/src)
include_directories(${OpenCV_INCLUDE_DIRS})

# Output directories
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/bin)

# 2D Sequential executable
add_executable(hausdorff_2d_sequential
    src/hausdorff_2d_sequential.cpp
)

# 3D Sequential executable
add_executable(hausdorff_3d_sequential
    src/hausdorff_3d_sequential.cpp
)

# 2D Parallel executables (OpenMP)
add_executable(hausdorff_2d_static
    src/hausdorff_2d_static.cpp
)
target_link_libraries(hausdorff_2d_static PUBLIC OpenMP::OpenMP_CXX)

add_executable(hausdorff_2d_static1
    src/hausdorff_2d_static1.cpp
)
target_link_libraries(hausdorff_2d_static1 PUBLIC OpenMP::OpenMP_CXX)

add_executable(hausdorff_2d_dynamic
    src/hausdorff_2d_dynamic.cpp
)
target_link_libraries(hausdorff_2d_dynamic PUBLIC OpenMP::OpenMP_CXX)

# 3D Parallel executables (OpenMP)
add_executable(hausdorff_3d_static
    src/hausdorff_3d_static.cpp
)
target_link_libraries(hausdorff_3d_static PUBLIC OpenMP::OpenMP_CXX)

add_executable(hausdorff_3d_static1
    src/hausdorff_3d_static1.cpp
)
target_link_libraries(hausdorff_3d_static1 PUBLIC OpenMP::OpenMP_CXX)

add_executable(hausdorff_3d_dynamic
    src/hausdorff_3d_dynamic.cpp
)
target_link_libraries(hausdorff_3d_dynamic PUBLIC OpenMP::OpenMP_CXX)

set(BENCHMARK_TARGETS
    hausdorff_2d_sequential
    hausdorff_2d_static
    hausdorff_2d_static1
    hausdorff_2d_dynamic
    hausdorff_3d_sequential
    hausdorff_3d_static
    hausdorff_3d_static1
    hausdorff_3d_dynamic
)
foreach(target IN LISTS BENCHMARK_TARGETS)
    target_link_libraries(${target} PRIVATE ${OpenCV_LIBS})
endforeach()

# Results directory
file(MAKE_DIRECTORY ${CMAKE_BINARY_DIR}/results)

# Print configuration info
message(STATUS "================================")
message(STATUS "ETAPA 3: PARALELIZACIÓN OpenMP")
message(STATUS "================================")
message(STATUS "Build type: ${CMAKE_BUILD_TYPE}")
message(STATUS "C++ Standard: ${CMAKE_CXX_STANDARD}")
message(STATUS "OpenMP version: ${OpenMP_CXX_VERSION}")
message(STATUS "")
message(STATUS "Sequential Targets:")
message(STATUS "  - hausdorff_2d_sequential: Versión 2D secuencial (512x512 pixels)")
message(STATUS "  - hausdorff_3d_sequential: Versión 3D secuencial (128x128x32 voxels)")
message(STATUS "")
message(STATUS "Parallel Targets (2D):")
message(STATUS "  - hausdorff_2d_static: OpenMP schedule(static)")
message(STATUS "  - hausdorff_2d_static1: OpenMP schedule(static,1)")
message(STATUS "  - hausdorff_2d_dynamic: OpenMP schedule(dynamic)")
message(STATUS "")
message(STATUS "Parallel Targets (3D):")
message(STATUS "  - hausdorff_3d_static: OpenMP schedule(static)")
message(STATUS "  - hausdorff_3d_static1: OpenMP schedule(static,1)")
message(STATUS "  - hausdorff_3d_dynamic: OpenMP schedule(dynamic)")
message(STATUS "")
message(STATUS "Output directory: ${CMAKE_RUNTIME_OUTPUT_DIRECTORY}")
message(STATUS "Results directory: ${CMAKE_BINARY_DIR}/results")
message(STATUS "================================")
