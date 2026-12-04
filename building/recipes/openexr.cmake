# B014: see building/MAINTAINERS.md#b014 (internal codecs, no extra tools/tests).

moonray_cmake_dep(
    openexr
    GIT_REPOSITORY https://github.com/AcademySoftwareFoundation/openexr.git
    GIT_TAG v${OPENEXR_VERSION}
    DEPENDS imath
    CMAKE_ARGS -DBUILD_TESTING=OFF -DOPENEXR_BUILD_TOOLS=OFF -DOPENEXR_INSTALL_EXAMPLES=OFF
               -DOPENEXR_FORCE_INTERNAL_DEFLATE=ON -DOPENEXR_FORCE_INTERNAL_OPENJPH=ON
    ARTIFACTS lib*/cmake/OpenEXR/OpenEXRConfig.cmake
)
