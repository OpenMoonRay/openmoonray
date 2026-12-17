# B021: see building/MAINTAINERS.md#b021 (manual PIC static-library install).
# Lua has no install-prefix support in "make generic"; copy the pieces MoonRay needs.

moonray_make_dep(
    lua
    URL https://www.lua.org/ftp/lua-${LUA_VERSION}.tar.gz
    SHA256 ${LUA_SHA256}
    NO_CONFIGURE
    BUILD_COMMAND make -j${MOONRAY_JOBS} generic "CC=${CMAKE_C_COMPILER} -std=gnu99" MYCFLAGS=-fPIC
                  MYLIBS=-ldl
    INSTALL_COMMAND ${CMAKE_COMMAND} "-DSOURCE_DIR=<SOURCE_DIR>" "-DPREFIX=${MOONRAY_PREFIX}" -P
                    "${MOONRAY_BUILDING_DIR}/cmake/install_lua.cmake"
    ARTIFACTS bin/lua lib/liblua.a include/lua.h
)
