# B016: see building/MAINTAINERS.md#b016 (profile-owned OIIO codec).
# B014: see building/MAINTAINERS.md#b014 (plain shared library, not a framework).
# Built so OpenImageIO links a profile-owned libpng instead of whatever the host provides.

moonray_cmake_dep(
    libpng
    GIT_REPOSITORY https://github.com/pnggroup/libpng.git
    GIT_TAG v${LIBPNG_VERSION}
    CMAKE_ARGS -DPNG_SHARED=ON -DPNG_STATIC=OFF -DPNG_TESTS=OFF -DPNG_TOOLS=OFF
               -DPNG_FRAMEWORK=OFF # macOS: plain lib/libpng16.dylib, not png.framework
    ARTIFACTS lib/libpng16.* include/png.h
)
