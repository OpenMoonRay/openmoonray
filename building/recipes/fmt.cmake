# B016: see building/MAINTAINERS.md#b016 (replace the failed OIIO bundled build).
# B014: see building/MAINTAINERS.md#b014 (shared PIC library, no docs/tests).

moonray_cmake_dep(
    fmt GIT_REPOSITORY https://github.com/fmtlib/fmt.git GIT_TAG ${FMT_VERSION}
    CMAKE_ARGS -DFMT_TEST=OFF -DFMT_DOC=OFF -DBUILD_SHARED_LIBS=ON
               -DCMAKE_POSITION_INDEPENDENT_CODE=ON ARTIFACTS lib*/cmake/fmt/fmt-config.cmake
)
