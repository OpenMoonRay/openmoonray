# Profile-based superbuild for MoonRay and its third-party dependencies.
#
# From the repository root:
#   cmake -S building --preset <profile> -B <build dir> -DMOONRAY_WORK_ROOT=<work dir>
#   cmake --build <build dir> --target moonray
#
# The moonray target builds and installs dependencies and MoonRay, then runs unit tests.
# Use --target dependencies to build and install only the dependencies.
# See building/README.md for profiles, directory layout, and rebuild guidance.

cmake_minimum_required(VERSION 3.24)
project(MoonRayDependencies C CXX)

if(NOT MOONRAY_WORK_ROOT AND (DEFINED MOONRAY_ROOT OR DEFINED ENV{MOONRAY_ROOT}))
    message(
        FATAL_ERROR
            "MOONRAY_ROOT has been renamed to MOONRAY_WORK_ROOT. Configure with "
            "-DMOONRAY_WORK_ROOT=<new work directory> and a fresh -B directory; "
            "the dependency and MoonRay installation layout has changed."
    )
endif()

# B009: see building/MAINTAINERS.md#b009 (separate profile trees and context).
foreach(var MOONRAY_WORK_ROOT MOONRAY_PROFILE MOONRAY_PROFILE_FILE)
    if(NOT ${var})
        message(
            FATAL_ERROR
                "${var} is not set. Use a preset: cmake --preset <profile> -B <build dir> -DMOONRAY_WORK_ROOT=<work dir>"
        )
    endif()
endforeach()

cmake_path(ABSOLUTE_PATH MOONRAY_WORK_ROOT NORMALIZE OUTPUT_VARIABLE MOONRAY_WORK_ROOT)

set(MOONRAY_BUILDING_DIR ${CMAKE_CURRENT_SOURCE_DIR})
set(MOONRAY_PREFIX ${MOONRAY_WORK_ROOT}/install/${MOONRAY_PROFILE}-deps)
set(MOONRAY_CONTEXT_FILE ${MOONRAY_WORK_ROOT}/context/${MOONRAY_PROFILE}/moonray-context.cmake)
file(MAKE_DIRECTORY "${MOONRAY_WORK_ROOT}/context/${MOONRAY_PROFILE}")

cmake_host_system_information(RESULT cpus QUERY NUMBER_OF_PHYSICAL_CORES)
set(MOONRAY_JOBS ${cpus} CACHE STRING "Parallel jobs for each dependency build")

# XPU (GPU) rendering, Linux only. Off by default: it needs the NVIDIA CUDA toolkit and the
# OptiX SDK headers, which are not redistributable. Use an *-xpu preset, which turns it on.
option(MOONRAY_USE_OPTIX "Build MoonRay with XPU (CUDA/OptiX) support" OFF)
# B008: see building/MAINTAINERS.md#b008 (external SDK locations).
set(OPTIX_ROOT "" CACHE PATH "OptiX SDK directory (contains include/optix.h); required for XPU")

option(MOONRAY_USE_HOUDINI_USD "Build against USD bundled with Houdini 21" OFF)
# B002: see building/MAINTAINERS.md#b002 (Houdini SDK adapter).
set(HOUDINI_INSTALL_DIR "" CACHE PATH "Houdini 21 installation directory")

include(${MOONRAY_BUILDING_DIR}/profiles/${MOONRAY_PROFILE_FILE})
set(CUDAToolkit_ROOT /usr/local/cuda-${MOONRAY_CUDA_VERSION}
    CACHE PATH "CUDA toolkit directory; required for XPU"
)

# Resolve the selected SDK before fingerprinting its metadata.
include(${MOONRAY_BUILDING_DIR}/cmake/checks.cmake)
include(${MOONRAY_BUILDING_DIR}/cmake/BuildState.cmake)
moonray_check_build_state(_moonray_build_fingerprint)

set(MOONRAY_TBB_ROOT "${MOONRAY_PREFIX}")
include(${MOONRAY_BUILDING_DIR}/cmake/Houdini.cmake)
moonray_configure_houdini_usd()

configure_file(${MOONRAY_BUILDING_DIR}/cmake/moonray-context.cmake.in ${MOONRAY_CONTEXT_FILE} @ONLY)
include(${MOONRAY_BUILDING_DIR}/cmake/MoonrayDep.cmake)

# Order is only a convenience; real dependencies are the DEPENDS in each recipe.
set(_moonray_recipes
    openssl
    python
    boost
    onetbb
    imath
    openexr
    expat
    opencolorio
    opensubdiv
    ptex
    blosc
    openvdb
    jpeg
    libtiff
    fmt
    openjpeg
    libpng
    freetype
    openimageio
    ispc
    embree
    oidn
    openusd
    cppunit
    jsoncpp
    lua
    random123
    libuuid
    curl
    libmicrohttpd
    log4cplus
    vulkan
    glfw
)

if(MOONRAY_USE_HOUDINI_USD)
    list(REMOVE_ITEM _moonray_recipes openusd)
endif()

foreach(recipe IN LISTS _moonray_recipes)
    include(${MOONRAY_BUILDING_DIR}/recipes/${recipe}.cmake)
endforeach()

# "dependencies" builds everything above but not MoonRay itself.
get_property(_dependency_targets DIRECTORY PROPERTY BUILDSYSTEM_TARGETS)
add_custom_target(dependencies DEPENDS ${_dependency_targets})

include(${MOONRAY_BUILDING_DIR}/recipes/moonray.cmake)

# Record reusable state only after the entire configuration succeeds.
file(
    WRITE "${MOONRAY_WORK_ROOT}/context/${MOONRAY_PROFILE}/build-state.sha256"
    "${_moonray_build_fingerprint}\n"
)
