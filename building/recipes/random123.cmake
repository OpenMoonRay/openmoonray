# B021: see building/MAINTAINERS.md#b021 (header-only install).
# Header-only.

moonray_make_dep(
    random123
    GIT_REPOSITORY https://github.com/DEShawResearch/random123.git
    GIT_TAG v${RANDOM123_VERSION}
    NO_CONFIGURE NO_BUILD
    INSTALL_COMMAND ${CMAKE_COMMAND} -E copy_directory <SOURCE_DIR>/include/Random123
                    ${MOONRAY_PREFIX}/include/Random123
    ARTIFACTS include/Random123/philox.h
)
