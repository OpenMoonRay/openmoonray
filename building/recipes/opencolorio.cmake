# B016: see building/MAINTAINERS.md#b016 (profile-owned expat).
# B014: see building/MAINTAINERS.md#b014 (minimal shared-library feature set).

moonray_cmake_dep(
    opencolorio
    GIT_REPOSITORY https://github.com/AcademySoftwareFoundation/OpenColorIO.git
    GIT_TAG v${OPENCOLORIO_VERSION}
    DEPENDS imath openexr expat
    CMAKE_ARGS
        -DOCIO_BUILD_APPS=OFF -DOCIO_BUILD_TESTS=OFF -DOCIO_BUILD_GPU_TESTS=OFF
        -DOCIO_BUILD_PYTHON=OFF -DOCIO_BUILD_OPENFX=OFF -DBUILD_SHARED_LIBS=ON
        -Dexpat_ROOT=${MOONRAY_PREFIX}
    ARTIFACTS lib*/cmake/OpenColorIO/OpenColorIOConfig.cmake
)
