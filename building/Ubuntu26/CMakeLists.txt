# Copyright 2023-2024 DreamWorks Animation LLC
# SPDX-License-Identifier: Apache-2.0

# These ExternalProject targets can be used to download, build and
# install many of the Moonray dependencies.
# The targets are chained using dependencies so that they run
# serially.

cmake_minimum_required (VERSION 3.23.1)
project(openmoonray_third_party)

include(ExternalProject)

set(InstallRoot /opt/MoonRay/installs CACHE FILEPATH "Install root for dependencies")

# Ubuntu 26.04 ships CMake 4, which rejects projects declaring a minimum
# CMake version older than 3.5.
set(CMAKE4_COMPAT -DCMAKE_POLICY_VERSION_MINIMUM=3.5)

cmake_host_system_information(RESULT NPROC QUERY NUMBER_OF_LOGICAL_CORES)

# Ubuntu 26.04 ships Python 3.14 and Boost 1.90, which are too new for
# USD 23.08 and the Boost.Python bindings used by MoonRay. Build the same
# Python 3.12 / Boost 1.83 combination used on Ubuntu 24.04 instead.
ExternalProject_Add(Python
    URL https://www.python.org/ftp/python/3.12.16/Python-3.12.16.tgz
    BUILD_IN_SOURCE 1
    CONFIGURE_COMMAND ./configure
        --prefix=${InstallRoot}
        --enable-shared
        --with-ensurepip=install
        "LDFLAGS=-Wl,-rpath,${InstallRoot}/lib"
    BUILD_COMMAND make -j${NPROC}
    INSTALL_COMMAND make install
            COMMAND ${InstallRoot}/bin/python3.12 -m pip install "numpy<2" jinja2 PySide6 PyOpenGL
)
set(CHAIN Python)

# Use the same gcc-13 as the rest of the build; the default gcc-15
# libstdc++ symbols are not available when linking with gcc-13.
file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/boost-user-config.jam [=[using gcc : 13 : g++-13 ;
]=])

ExternalProject_Add(Boost
    URL https://archives.boost.io/release/1.83.0/source/boost_1_83_0.tar.gz
    BUILD_IN_SOURCE 1
    CONFIGURE_COMMAND ./bootstrap.sh
        --prefix=${InstallRoot}
        --with-python=${InstallRoot}/bin/python3.12
        --with-libraries=atomic,chrono,date_time,filesystem,iostreams,program_options,python,regex,system,thread
    BUILD_COMMAND ""
    INSTALL_COMMAND ./b2 -j${NPROC} install
        --user-config=${CMAKE_CURRENT_BINARY_DIR}/boost-user-config.jam
        toolset=gcc-13 variant=release link=shared threading=multi cxxflags=-std=c++17
    DEPENDS ${CHAIN}
)
set(CHAIN Boost)

ExternalProject_Add(JsonCpp
    GIT_REPOSITORY https://github.com/open-source-parsers/jsoncpp.git
    GIT_TAG 5defb4ed1a4293b8e2bf641e16b156fb9de498cc # 1.9.5
    INSTALL_DIR ${InstallRoot}
    CMAKE_ARGS
        ${CMAKE4_COMPAT}
        -DCMAKE_INSTALL_PREFIX:PATH=<INSTALL_DIR>
        -DBUILD_SHARED_LIBS=1
        -DPYTHON_EXECUTABLE=${InstallRoot}/bin/python3.12
        -DJSONCPP_LIB_BUILD_SHARED:BOOL=ON
        -DJSONCPP_WITH_PKGCONFIG_SUPPORT=OFF
    DEPENDS ${CHAIN}
)
set(CHAIN JsonCpp)

ExternalProject_Add(OpenSubdiv
    GIT_REPOSITORY https://github.com/PixarAnimationStudios/OpenSubdiv
    GIT_TAG 8ffa2b6566be10209529d7a0d1db02a0796b160c # v3_5_0
    INSTALL_DIR ${InstallRoot}
    CMAKE_ARGS
        ${CMAKE4_COMPAT}
      -DCMAKE_INSTALL_PREFIX:PATH=<INSTALL_DIR>
      -DCMAKE_BUILD_TYPE=Release
      -DPYTHON_EXECUTABLE=${InstallRoot}/bin/python3.12
      -DNO_PTEX=1 -DNO_OMP=1 -DNO_TBB=1 -DNO_CUDA=1 -DNO_GLFW_X11=1 -DNO_DOC=1
      -DNO_OPENCL=1 -DNO_CLEW=1 -DNO_REGRESSION=1 -DNO_EXAMPLES=1 -DNO_TUTORIALS=1 -DNO_GLTESTS=1
      -DNO_MACOS_FRAMEWORK=1 -DNO_METAL=1 -DNO_TESTS=1
    DEPENDS ${CHAIN}
)
set(CHAIN OpenSubdiv)

ExternalProject_Add(OpenEXR
    GIT_REPOSITORY https://github.com/AcademySoftwareFoundation/openexr
    GIT_TAG 68d9e1e17620cef00e59b43fa42c97fbcf90e72b # v3.1.8
    INSTALL_DIR ${InstallRoot}
    CMAKE_ARGS
        ${CMAKE4_COMPAT}
        -DCMAKE_INSTALL_PREFIX:PATH=<INSTALL_DIR>
        -DBUILD_SHARED_LIBS=OFF
    DEPENDS ${CHAIN}
)
set(CHAIN OpenEXR)

ExternalProject_Add(Random123
    GIT_REPOSITORY https://github.com/DEShawResearch/random123
    GIT_TAG 726a093cd9a73f3ec3c8d7a70ff10ed8efec8d13 # v1.14.0 (internally we use 1.08.3)
    BUILD_IN_SOURCE 1
    CONFIGURE_COMMAND ""
    BUILD_COMMAND ""
    INSTALL_COMMAND make install-include prefix=${InstallRoot}
    DEPENDS ${CHAIN}
)
set(CHAIN Random123)

ExternalProject_Add(ISPC
    URL https://github.com/ispc/ispc/releases/download/v1.21.0/ispc-v1.21.0-linux.tar.gz
    BUILD_IN_SOURCE 1
    CONFIGURE_COMMAND ""
    BUILD_COMMAND ""
    INSTALL_COMMAND cp bin/ispc ${InstallRoot}/bin
    DEPENDS ${CHAIN}
)
set(CHAIN ISPC)

ExternalProject_Add(embree
    GIT_REPOSITORY https://github.com/embree/embree
    GIT_TAG 341ef8c45d1ae072ead1ab65cd76e88b03d9302c # v4.2.0
    INSTALL_DIR ${InstallRoot}
    CMAKE_ARGS
        ${CMAKE4_COMPAT}
        -DCMAKE_INSTALL_PREFIX:PATH=<INSTALL_DIR>
        -DEMBREE_ISPC_EXECUTABLE=<INSTALL_DIR>/bin/ispc
        -DEMBREE_ISPC_SUPPORT=ON
        -DEMBREE_IGNORE_INVALID_RAYS=ON
        -DEMBREE_RAY_MASK=ON
        -DEMBREE_MAX_ISA=AVX512
        -DEMBREE_TUTORIALS=OFF
        -DBUILD_SHARED_LIBS=ON
    DEPENDS ${CHAIN}
)
set(CHAIN embree)

ExternalProject_Add(OpenColorIO
    GIT_REPOSITORY https://github.com/AcademySoftwareFoundation/OpenColorIO
    GIT_TAG d1ef24cbf8021f642e42f45f50c2cd4cc77141ce # v2.2.1
    INSTALL_DIR ${InstallRoot}
    CMAKE_ARGS
        ${CMAKE4_COMPAT}
        -DOCIO_BUILD_APPS=OFF
        -DOCIO_BUILD_TESTS=OFF
        -DOCIO_BUILD_GPU_TESTS=OFF
        -DOCIO_USE_SSE=OFF
        -DOCIO_BUILD_PYTHON=OFF
        -DCMAKE_INSTALL_PREFIX:PATH=<INSTALL_DIR>
        -DBUILD_SHARED_LIBS=ON
        -DOCIO_BUILD_STATIC=OFF
        -DCMAKE_CXX_STANDARD=17
    DEPENDS ${CHAIN}
)
set(CHAIN OpenColorIO)

ExternalProject_Add(OpenImageIO
    GIT_REPOSITORY https://github.com/OpenImageIO/oiio
    GIT_TAG f32bf6e6f8de38ab6d197a72fd72366b66fd30a3 # 2.5.19
    INSTALL_DIR ${InstallRoot}
    CMAKE_ARGS
        ${CMAKE4_COMPAT}
        -DOpenEXR_ROOT=<INSTALL_DIR>
        -DCMAKE_INSTALL_PREFIX:PATH=<INSTALL_DIR>
        -DUSE_QT=0
        -DOIIO_BUILD_TESTS=OFF
        # system libtbb needs a newer libstdc++ than gcc-13's
        -DCMAKE_EXE_LINKER_FLAGS=-Wl,--allow-shlib-undefined
        -DUSE_PYTHON=1
        -DPython3_EXECUTABLE=${InstallRoot}/bin/python3.12
        -DBoost_ROOT=${InstallRoot}
        -DCMAKE_CXX_STANDARD=17 # or the dicom build fails with C++17 issues
    DEPENDS ${CHAIN}
)
set(CHAIN OpenImageIO)

ExternalProject_Add(TBB
    URL https://github.com/oneapi-src/oneTBB/archive/refs/tags/v2020.3.3.tar.gz
    BUILD_IN_SOURCE 1
    CONFIGURE_COMMAND ""
    BUILD_COMMAND make ${JOBS_ARG} arch=amd64
    INSTALL_COMMAND bash -c "cp build/*_release/libtbb*.* ${InstallRoot}/lib"
            COMMAND bash -c "cp -r include/tbb ${InstallRoot}/include"
    DEPENDS ${CHAIN}
)
set(CHAIN TBB)

ExternalProject_Add(OpenImageDenoise
    URL https://github.com/OpenImageDenoise/oidn/releases/download/v2.3.3/oidn-2.3.3.src.tar.gz
    INSTALL_DIR ${InstallRoot}
    CMAKE_ARGS
        ${CMAKE4_COMPAT}
        -DCMAKE_INSTALL_PREFIX:PATH=<INSTALL_DIR>
        -DISPC_EXECUTABLE=<INSTALL_DIR>/bin/ispc
        -DTBB_ROOT=<INSTALL_DIR>
        -DOIDN_APPS=OFF
    DEPENDS ${CHAIN}
)
set(CHAIN OpenImageDenoise)

if(NOT NO_USD)
    ExternalProject_Add(USD
        GIT_REPOSITORY https://github.com/PixarAnimationStudios/USD
        GIT_TAG 10b62439e9242a55101cf8b200f2c7e02420e1b0 # v23.08
        INSTALL_DIR ${InstallRoot}
        # distutils was removed in Python 3.12; usdview imports it via toolPaths.py
        PATCH_COMMAND sed -i "s/from distutils.spawn import find_executable/from shutil import which as find_executable/" pxr/usd/usdUtils/toolPaths.py
        CMAKE_ARGS
            ${CMAKE4_COMPAT}
            -DCMAKE_INSTALL_PREFIX:PATH=<INSTALL_DIR>
            -DCMAKE_PREFIX_PATH=<INSTALL_DIR>
            -DPXR_ENABLE_PYTHON_SUPPORT=ON
            -DPXR_USE_PYTHON_3=ON
            -DPYTHON_EXECUTABLE=${InstallRoot}/bin/python3.12
            -DPYTHON_INCLUDE_DIR=${InstallRoot}/include/python3.12
            -DBoost_ROOT=${InstallRoot}
            -DBoost_INCLUDE_DIR=${InstallRoot}/include
            -DTBB_USE_DEBUG_BUILD=OFF
            -DTBB_ROOT_DIR=/usr
            -DTBB_LIBRARIES=/usr/lib/x86_64-linux-gnu
            -DTBB_INCLUDE_DIRS=${InstallRoot}/include ..
            -DPXR_BUILD_TESTS=OFF
            -DPXR_BUILD_EXAMPLES=OFF
            -DPXR_BUILD_TUTORIALS=OFF
            -DPXR_BUILD_USD_TOOLS=OFF
            -DPXR_ENABLE_PTEX_SUPPORT=OFF
            -DPXR_ENABLE_OPENVDB_SUPPORT=OFF
            -DPXR_BUILD_USDVIEW=ON
            -DBoost_NO_BOOST_CMAKE=ON
            -DBoost_NO_SYSTEM_PATHS=ON
            -DTBB_SUPPRESS_DEPRECATED_MESSAGES=1
        DEPENDS ${CHAIN}
    )
    set(CHAIN USD)
endif()

ExternalProject_Add(GLFW
    GIT_REPOSITORY https://github.com/glfw/glfw
    GIT_TAG 3.4
    BUILD_COMMAND make ${JOBS_ARG}
    CMAKE_ARGS
        ${CMAKE4_COMPAT}
        -DCMAKE_PREFIX_PATH:PATH=${InstallRoot}
        -DCMAKE_INSTALL_PREFIX:PATH=${InstallRoot}
        -DGLFW_BUILD_EXAMPLES=OFF
        -DGLFW_BUILD_TESTS=OFF
        -DGLFW_BUILD_DOCS=OFF
        -DGLFW_INSTALL=ON
        -DBUILD_SHARED_LIBS=ON
    DEPENDS ${CHAIN}
)
set(CHAIN GLFW)

ExternalProject_Add(OptiXHeaders
    GIT_REPOSITORY https://github.com/NVIDIA/optix-dev
    GIT_TAG v7.6.0
    INSTALL_DIR ${InstallRoot}
    CONFIGURE_COMMAND ""
    BUILD_COMMAND ""
    INSTALL_COMMAND ${CMAKE_COMMAND} -E copy_directory
        <SOURCE_DIR>/include
        <INSTALL_DIR>/include
    DEPENDS ${CHAIN}
)
set(CHAIN OptiXHeaders)
