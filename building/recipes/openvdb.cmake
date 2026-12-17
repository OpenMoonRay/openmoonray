# B014: see building/MAINTAINERS.md#b014 (no extra binaries, Python, tests, NanoVDB).

moonray_cmake_dep(
    openvdb
    GIT_REPOSITORY https://github.com/AcademySoftwareFoundation/openvdb.git
    GIT_TAG v${OPENVDB_VERSION}
    DEPENDS boost onetbb blosc imath openexr
    CMAKE_ARGS
        -DBoost_ROOT=${MOONRAY_PREFIX} -DTBB_ROOT=${MOONRAY_TBB_ROOT} -DBlosc_ROOT=${MOONRAY_PREFIX}
        -DOPENVDB_BUILD_BINARIES=OFF -DOPENVDB_BUILD_PYTHON_MODULE=OFF -DOPENVDB_BUILD_UNITTESTS=OFF
        -DUSE_NANOVDB=OFF
    ARTIFACTS lib/libopenvdb.*
)
