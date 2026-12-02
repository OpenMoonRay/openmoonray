# B005: see building/MAINTAINERS.md#b005 (legacy TBB exclusion).
# B007: see building/MAINTAINERS.md#b007 (headless USD feature set).
# B015: see building/MAINTAINERS.md#b015 (Python selection).
# TBB_DIR is set explicitly and the legacy system TBB locations are ignored, otherwise
# USD may pick the wrong TBB API (cmake/checks.cmake also rejects a legacy system TBB).

moonray_cmake_dep(
    openusd
    GIT_REPOSITORY https://github.com/PixarAnimationStudios/OpenUSD.git
    GIT_TAG ${OPENUSD_GIT_TAG}
    DEPENDS python boost onetbb imath openexr opencolorio opensubdiv openimageio ptex
    CMAKE_ARGS
        -DPXR_ENABLE_PYTHON_SUPPORT=ON
        -DPython3_EXECUTABLE=${MOONRAY_PREFIX}/bin/python3
        -DPXR_BUILD_TESTS=OFF
        -DPXR_BUILD_EXAMPLES=OFF
        -DPXR_BUILD_TUTORIALS=OFF
        -DPXR_BUILD_USD_TOOLS=ON
        -DPXR_BUILD_USDVIEW=OFF
        -DPXR_ENABLE_PTEX_SUPPORT=ON
        -DPTEX_LOCATION=${MOONRAY_PREFIX}
        -DPXR_ENABLE_OPENVDB_SUPPORT=OFF
        -DPXR_ENABLE_METAL_SUPPORT=OFF
        -DPXR_BUILD_GPU_SUPPORT=OFF
        -DBoost_ROOT=${MOONRAY_PREFIX}
        -DTBB_DIR=${MOONRAY_PREFIX}/lib/cmake/TBB
        -DOpenImageIO_ROOT=${MOONRAY_PREFIX}
        -DOpenColorIO_ROOT=${MOONRAY_PREFIX}
        "-DCMAKE_IGNORE_PATH=/usr/include/tbb$<SEMICOLON>/usr/include/oneapi"
    ARTIFACTS pxrConfig.cmake lib/libusd_usd.*
)
