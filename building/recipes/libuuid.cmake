# B020: see building/MAINTAINERS.md#b020 (platform selection and header adapter).
# macOS only; Rocky Linux uses the host libuuid development package.

if(NOT APPLE)
    return()
endif()

# MoonRay's FindLibuuid expects <uuid.h> without the uuid/ prefix.
moonray_make_dep(
    libuuid
    URL https://downloads.sourceforge.net/project/libuuid/libuuid-${LIBUUID_VERSION}.tar.gz
    SHA256 ${LIBUUID_SHA256}
    # Moves include/uuid/ to include/_uuid/ and links include/uuid.h to its header.
    POST_INSTALL
        /bin/sh
        -c
        "rm -rf \"${MOONRAY_PREFIX}/include/_uuid\" && mv \"${MOONRAY_PREFIX}/include/uuid\" \"${MOONRAY_PREFIX}/include/_uuid\" && ln -sf \"${MOONRAY_PREFIX}/include/_uuid/uuid.h\" \"${MOONRAY_PREFIX}/include/uuid.h\""
    ARTIFACTS lib/libuuid.* include/uuid.h
)
