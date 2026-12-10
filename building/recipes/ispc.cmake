# B001: see building/MAINTAINERS.md#b001.
# Two prebuilt ISPC compilers: MoonRay's generated headers need ISPC_VERSION, while OIDN
# needs >= 1.21 and gets its own copy under tools/ispc-oidn.

if(APPLE)
    set(_ispc_os macOS.universal)
    set(_ispc_sha256 ${ISPC_SHA256_MACOS})
    set(_ispc_oidn_sha256 ${ISPC_OIDN_SHA256_MACOS})
else()
    set(_ispc_os linux)
    set(_ispc_sha256 ${ISPC_SHA256_LINUX})
    set(_ispc_oidn_sha256 ${ISPC_OIDN_SHA256_LINUX})
endif()

function(moonray_ispc name version sha256 destination)
    ExternalProject_Add(
        ${name}
        URL https://github.com/ispc/ispc/releases/download/v${version}/ispc-v${version}-${_ispc_os}.tar.gz
        URL_HASH SHA256=${sha256}
        DOWNLOAD_EXTRACT_TIMESTAMP ON
        DOWNLOAD_DIR ${MOONRAY_WORK_ROOT}/downloads
        SOURCE_DIR ${MOONRAY_WORK_ROOT}/src/${MOONRAY_PROFILE}/${name}
        STAMP_DIR ${CMAKE_BINARY_DIR}/stamp/${name}
        LOG_DIR ${MOONRAY_WORK_ROOT}/logs/${MOONRAY_PROFILE}
        LOG_DOWNLOAD ON
        LOG_INSTALL ON
        LOG_OUTPUT_ON_FAILURE ON
        CONFIGURE_COMMAND ""
        BUILD_COMMAND ""
        INSTALL_COMMAND ${CMAKE_COMMAND} -E make_directory ${MOONRAY_PREFIX}/${destination}
        COMMAND ${CMAKE_COMMAND} -E copy <SOURCE_DIR>/bin/ispc
                ${MOONRAY_PREFIX}/${destination}/ispc
    )
endfunction()

moonray_ispc(ispc ${ISPC_VERSION} ${_ispc_sha256} bin)
moonray_ispc(ispc-oidn ${ISPC_OIDN_VERSION} ${_ispc_oidn_sha256} tools/ispc-oidn)
