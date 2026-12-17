# B014: see building/MAINTAINERS.md#b014 (no unused Python binding or tests).

moonray_cmake_dep(
    imath GIT_REPOSITORY https://github.com/AcademySoftwareFoundation/Imath.git
    GIT_TAG v${IMATH_VERSION} CMAKE_ARGS -DBUILD_TESTING=OFF -DPYTHON=OFF
    ARTIFACTS lib*/cmake/Imath/ImathConfig.cmake
)
