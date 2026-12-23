# Copyright Contributors to the MoonRay project.
# SPDX-License-Identifier: Apache-2.0
# https://github.com/OpenMoonRay

cmake_minimum_required (VERSION 3.23.1)

project(openmoonray)

list(APPEND CMAKE_MESSAGE_CONTEXT ${PROJECT_NAME})
if(MOONRAY_DEPENDENCY_CONTEXT)
    # B009: see building/MAINTAINERS.md#b009 (generated profile context).
    if(NOT EXISTS "${MOONRAY_DEPENDENCY_CONTEXT}")
        message(FATAL_ERROR
            "MOONRAY_DEPENDENCY_CONTEXT does not exist: ${MOONRAY_DEPENDENCY_CONTEXT}")
    endif()
    include("${MOONRAY_DEPENDENCY_CONTEXT}")
endif()
if(NOT DEFINED CMAKE_INSTALL_PREFIX OR ${CMAKE_INSTALL_PREFIX} STREQUAL "/usr/local")
    set(CMAKE_INSTALL_PREFIX ${CMAKE_SOURCE_DIR}/release)
endif()
list(APPEND CMAKE_MODULE_PATH ${CMAKE_CURRENT_SOURCE_DIR}/cmake_modules/cmake)
list(APPEND CMAKE_MODULE_PATH ${CMAKE_CURRENT_SOURCE_DIR}/rats/cmake)

# Make sure Cuda's bin directory is in ${PATH} so that check_language can find it.
# B008: see building/MAINTAINERS.md#b008 (explicit selected toolkit).
if(NOT "${CUDAToolkit_ROOT}" STREQUAL "")
    set(ENV{PATH} "${CUDAToolkit_ROOT}/bin:$ENV{PATH}")
endif()


include(CheckLanguage)
check_language(CUDA)
if(CMAKE_CUDA_COMPILER)
    enable_language(CUDA)
else()
    message(STATUS "No CUDA support")
endif()

include(CTest)
include(GNUInstallDirs)
include(OMR_Platform)

# ================================================
# Options
# ================================================
if(PROJECT_IS_TOP_LEVEL)
    include(OMR_QtApps)
    omr_configure_qt_apps(Core Gui OpenGL Widgets Script)
endif()

option(ABI_SET_VERSION    "Enable the abi-version option" OFF)
if(ABI_SET_VERSION)
    set(ABI_VERSION "6" CACHE STRING "If ABI_SET_VERSION is on, which version to set")
endif()

option(BUILD_MATERIALX_SHADERS "Whether or not to build MaterialX map shaders" OFF)

# ================================================
# Build Type
# ================================================
# if OPT_LEVEL is set use its value to override the CMAKE_BUILD_TYPE because the
# rez cmake plugin does not have an easy way to set the build_target.
set(opt_level $ENV{OPT_LEVEL})
if(opt_level STREQUAL opt-debug)
    set(CMAKE_BUILD_TYPE RelWithDebInfo)
elseif(opt_level STREQUAL debug)
    set(CMAKE_BUILD_TYPE Debug)
elseif(opt_level STREQUAL opt)
    set(CMAKE_BUILD_TYPE Release)
endif()

# default to Release if no build type specified
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()

# Make sure we disable CMake from implicitly adding -pthread to all targets, this
# is problematic because ISPC targets will inherit this flag incorrectly and will
# error and not compile. Targets which do need this flag eg. GCC are explicitly set.
# B036: see building/MAINTAINERS.md#b036 (ISPC must not inherit -pthread).
set(THREADS_HAVE_PTHREAD_ARG FALSE)

# Find TBB first, so MKL can use it. MKL's package config tries to find it too, but
# it doesn't seem to work for certain versions of TBB.
# B037: see building/MAINTAINERS.md#b037.
find_package(TBB REQUIRED)

# ================================================
# Subdirectories
# ================================================
add_subdirectory(arras)
add_subdirectory(moonray)
add_subdirectory(profiling)
add_subdirectory(rats)
add_subdirectory(scripts)

if(GLD STREQUAL "$ENV{STUDIO}")
    install(FILES ${CMAKE_CURRENT_SOURCE_DIR}/SDKScript
        DESTINATION .
        PERMISSIONS
          OWNER_READ OWNER_WRITE
          GROUP_READ GROUP_WRITE
          WORLD_READ)
endif()
