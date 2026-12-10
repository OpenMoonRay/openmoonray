# Avoid nested shell quoting in ExternalProject's generated install-log script.

file(COPY "${SOURCE_DIR}/src/lua" "${SOURCE_DIR}/src/luac" DESTINATION "${PREFIX}/bin")

file(
    COPY "${SOURCE_DIR}/src/lua.h" "${SOURCE_DIR}/src/luaconf.h" "${SOURCE_DIR}/src/lualib.h"
         "${SOURCE_DIR}/src/lauxlib.h" "${SOURCE_DIR}/src/lua.hpp" DESTINATION "${PREFIX}/include"
)

file(COPY "${SOURCE_DIR}/src/liblua.a" DESTINATION "${PREFIX}/lib")
