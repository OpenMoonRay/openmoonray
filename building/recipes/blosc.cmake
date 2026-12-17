# B014: see building/MAINTAINERS.md#b014 (minimal features, external system zlib).

moonray_cmake_dep(
    blosc GIT_REPOSITORY https://github.com/Blosc/c-blosc.git GIT_TAG v${BLOSC_VERSION}
    CMAKE_ARGS -DBUILD_TESTS=OFF -DBUILD_BENCHMARKS=OFF -DBUILD_FUZZERS=OFF
               -DPREFER_EXTERNAL_ZLIB=ON ARTIFACTS lib*/libblosc.*
)
