# B007: see building/MAINTAINERS.md#b007 (Ptex support and version boundary).

moonray_cmake_dep(
    ptex
    GIT_REPOSITORY https://github.com/wdas/ptex.git
    GIT_TAG v${PTEX_VERSION}
    CMAKE_ARGS -DPTEX_VER=v${PTEX_VERSION} -DPTEX_BUILD_SHARED_LIBS=ON -DPTEX_BUILD_STATIC_LIBS=OFF
               -DPTEX_BUILD_DOCS=OFF -DBUILD_TESTING=OFF
    ARTIFACTS include/Ptexture.h include/PtexVersion.h lib/libPtex.*
              lib/cmake/Ptex/ptex-config.cmake
)
