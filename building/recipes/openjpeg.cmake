# B016: see building/MAINTAINERS.md#b016.
# OIIO must link against a profile-owned OpenJPEG; the runner may have an incompatible copy.

moonray_cmake_dep(
    openjpeg
    GIT_REPOSITORY https://github.com/uclouvain/openjpeg.git
    GIT_TAG v${OPENJPEG_VERSION}
    CMAKE_ARGS -DBUILD_CODEC=OFF -DBUILD_JPIP=OFF -DBUILD_TESTING=OFF -DBUILD_SHARED_LIBS=ON
               -DBUILD_STATIC_LIBS=OFF
    ARTIFACTS lib/libopenjp2.* lib/cmake/OPENJPEG-2.5/OpenJPEGConfig.cmake
)
