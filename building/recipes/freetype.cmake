# B016: see building/MAINTAINERS.md#b016 (profile-owned OIIO dependency).
# B014: see building/MAINTAINERS.md#b014 (PIC and optional codec exclusions).

string(REPLACE "." "-" _freetype_tag ${FREETYPE_VERSION})

# The FT_DISABLE_* options keep FreeType from linking optional host libraries.
moonray_cmake_dep(
    freetype
    GIT_REPOSITORY https://github.com/freetype/freetype.git
    GIT_TAG VER-${_freetype_tag}
    CMAKE_ARGS -DFT_DISABLE_ZLIB=ON -DFT_DISABLE_BZIP2=ON -DFT_DISABLE_PNG=ON
               -DFT_DISABLE_HARFBUZZ=ON -DFT_DISABLE_BROTLI=ON -DCMAKE_POSITION_INDEPENDENT_CODE=ON
    ARTIFACTS lib/libfreetype.*
)
