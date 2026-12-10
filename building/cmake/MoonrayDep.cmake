# Helpers that build one dependency into MOONRAY_PREFIX.
#
#   moonray_cmake_dep(<name> <source> [DEPENDS <target>...] [CMAKE_ARGS <arg>...] [common options])
#   moonray_make_dep(<name> <source>  [DEPENDS <target>...] [common options]
#                    [NO_CONFIGURE] [NO_BUILD]
#                    [CONFIGURE_ARGS <arg>...]     extra arguments for ./configure
#                    [CONFIGURE_COMMAND <cmd>...]  replaces "./configure --prefix=<prefix> ..."
#                    [BUILD_COMMAND <cmd>...]      replaces "make -j<jobs>"
#                    [INSTALL_COMMAND <cmd>...]    replaces "make install"
#                    [POST_INSTALL <cmd>...])      runs after install, before the artifact check
#
# <source> is either  GIT_REPOSITORY <url> GIT_TAG <tag>  or  URL <url> SHA256 <hash>.
# Common options:
#   PATCH_SCRIPT <file.cmake>   run with -DSOURCE_DIR=<source tree>; must be idempotent
#   PATCH_FILE <file.patch>     applied with patch -p1; skipped if already applied
#   SOURCE_SUBDIR <dir>         cmake_dep only: directory holding CMakeLists.txt inside the source tree
#   ARTIFACTS <glob>...         relative to the prefix; the build fails if one is missing after install
#
# Make-style builds run in the source tree. Sources are patched in place, which is why
# each profile gets its own tree under MOONRAY_WORK_ROOT/src/<profile>.

include(ExternalProject)

# ---------------------------------------------------------------------------
# 1. Arguments passed to every CMake-based dependency
# ---------------------------------------------------------------------------
# Libraries are always installed to lib/ (never lib64) so recipes can predict paths.
# B009: see building/MAINTAINERS.md#b009.
# B006: see building/MAINTAINERS.md#b006 (dependency vs application C++ standard).
# B032: see building/MAINTAINERS.md#b032 (upstream CMake policy floor).
# The install RPATH lets installed libraries find each other without LD_LIBRARY_PATH.
set(_moonray_common_args
    -DCMAKE_BUILD_TYPE=Release
    -DCMAKE_C_COMPILER=${CMAKE_C_COMPILER}
    -DCMAKE_CXX_COMPILER=${CMAKE_CXX_COMPILER}
    -DCMAKE_INSTALL_PREFIX=${MOONRAY_PREFIX}
    -DCMAKE_INSTALL_LIBDIR=lib
    -DCMAKE_INSTALL_RPATH=${MOONRAY_PREFIX}/lib
    -DCMAKE_PREFIX_PATH=${MOONRAY_PREFIX}
    -DCMAKE_CXX_STANDARD=${MOONRAY_CXX_STANDARD}
    -DCMAKE_POLICY_VERSION_MINIMUM=3.5
)
if(APPLE AND MOONRAY_USE_HOUDINI_USD)
    list(
        APPEND _moonray_common_args -DTBB_ROOT=${MOONRAY_TBB_ROOT}
        -DTBB_DIR=${MOONRAY_TBB_ROOT}/lib/cmake/TBB
        "-DCMAKE_INSTALL_RPATH=${MOONRAY_PREFIX}/lib$<SEMICOLON>${MOONRAY_HOUDINI_LIBRARY_DIR}"
    )
endif()

# ---------------------------------------------------------------------------
# 2. MOONRAY_ENV: the isolated environment every build command runs in
# ---------------------------------------------------------------------------
# Usage: ${MOONRAY_ENV} <command...>
# B003: see building/MAINTAINERS.md#b003 (host search isolation and loader paths).
# B015: see building/MAINTAINERS.md#b015 (Python hints for nested builds).
# It keeps host libraries out of the build so the prefix is self-contained:
#   - pkg-config only looks inside the prefix
#   - compiler search-path variables set by the user are cleared
#   - on macOS, MacPorts/Homebrew/usr/local are removed from PATH
#   - CMake's FindPython looks in our prefix first. Some dependencies run nested CMake builds
#     (OpenImageIO's bundled pybind11) that inherit only the environment, not our -D flags,
#     and would otherwise find the host's Python, which may lack its development files.
# Do NOT set LD_LIBRARY_PATH on Linux: host tools inherit it (pkg-config -> rpm loaded
# our older libcrypto). Installed libraries find each other through RPATH instead.
set(_moonray_path "$ENV{PATH}")
if(APPLE)
    string(REPLACE ":" ";" _moonray_path_entries "${_moonray_path}")
    list(FILTER _moonray_path_entries EXCLUDE REGEX "^/(opt/local|opt/homebrew|usr/local)(/|$)")
    string(REPLACE ";" ":" _moonray_path "${_moonray_path_entries}")
endif()
set(MOONRAY_ENV
    ${CMAKE_COMMAND}
    -E
    env
    --unset=CPATH
    --unset=C_INCLUDE_PATH
    --unset=CPLUS_INCLUDE_PATH
    --unset=LIBRARY_PATH
    "PATH=${_moonray_path}"
    "CC=${CMAKE_C_COMPILER}"
    "CXX=${CMAKE_CXX_COMPILER}"
    "PKG_CONFIG_LIBDIR=${MOONRAY_PREFIX}/lib/pkgconfig:${MOONRAY_PREFIX}/share/pkgconfig"
    "Python_ROOT=${MOONRAY_PREFIX}"
    "Python3_ROOT=${MOONRAY_PREFIX}"
    --unset=PKG_CONFIG_PATH
)

# ---------------------------------------------------------------------------
# 3. macOS-only settings (environment and CMake arguments)
# ---------------------------------------------------------------------------
if(APPLE)
    # B004: see building/MAINTAINERS.md#b004 (arm64 and deployment target).
    # B002: see building/MAINTAINERS.md#b002 (Houdini SDK library search).
    # Lets programs built into the prefix find its shared libraries while later
    # dependencies are being built.
    list(
        APPEND MOONRAY_ENV "SDKROOT=${CMAKE_OSX_SYSROOT}"
        MACOSX_DEPLOYMENT_TARGET=${MOONRAY_OSX_DEPLOYMENT_TARGET}
        DYLD_LIBRARY_PATH=${MOONRAY_PREFIX}/lib
    )
    if(MOONRAY_USE_HOUDINI_USD)
        list(REMOVE_ITEM MOONRAY_ENV "DYLD_LIBRARY_PATH=${MOONRAY_PREFIX}/lib")
        list(
            APPEND MOONRAY_ENV
            "DYLD_LIBRARY_PATH=${MOONRAY_PREFIX}/lib:${MOONRAY_HOUDINI_LIBRARY_DIR}"
        )
    endif()
    list(
        APPEND
        _moonray_common_args
        "-DCMAKE_OSX_SYSROOT=${CMAKE_OSX_SYSROOT}"
        -DCMAKE_OSX_ARCHITECTURES=arm64
        -DCMAKE_OSX_DEPLOYMENT_TARGET=${MOONRAY_OSX_DEPLOYMENT_TARGET}
        # Keep Homebrew, MacPorts and /usr/local out of dependency searches.
        "-DCMAKE_IGNORE_PREFIX_PATH=/opt/homebrew$<SEMICOLON>/opt/local$<SEMICOLON>/usr/local"
    )

    # CC/CXX process overrides make Xcode expose conflicting deployment targets to script phases.
    set(MOONRAY_XCODE_ENV ${MOONRAY_ENV})
    list(FILTER MOONRAY_XCODE_ENV EXCLUDE REGEX "^(CC|CXX)=")
    list(APPEND MOONRAY_XCODE_ENV --unset=CC --unset=CXX)
endif()

# ---------------------------------------------------------------------------
# 4. The two helpers
# ---------------------------------------------------------------------------
# _moonray_parse: parses the arguments shared by both helpers. It is a macro so that it
# can hand its results to the calling function through these variables:
#   DEP_*    every parsed option (DEP_DEPENDS, DEP_ARTIFACTS, ...)
#   _common  the ExternalProject_Add arguments both helpers use: source, patch, directories,
#            logging and DEPENDS
macro(_moonray_parse name)
    # B011: see building/MAINTAINERS.md#b011 (source locking and dependency edges).
    # B012: see building/MAINTAINERS.md#b012 (retry-safe patching).
    cmake_parse_arguments(
        DEP
        "NO_CONFIGURE;NO_BUILD"
        "GIT_REPOSITORY;GIT_TAG;URL;SHA256;PATCH_SCRIPT;PATCH_FILE;SOURCE_SUBDIR"
        "DEPENDS;CMAKE_ARGS;CONFIGURE_ARGS;CONFIGURE_COMMAND;BUILD_COMMAND;INSTALL_COMMAND;POST_INSTALL;ARTIFACTS"
        ${ARGN}
    )

    if(DEP_GIT_REPOSITORY)
        set(_source
            GIT_REPOSITORY ${DEP_GIT_REPOSITORY}
            GIT_TAG ${DEP_GIT_TAG}
            GIT_SHALLOW ON
            GIT_PROGRESS ON
            UPDATE_DISCONNECTED ON
        )
    elseif(DEP_URL AND DEP_SHA256)
        set(_source
            URL ${DEP_URL}
            URL_HASH SHA256=${DEP_SHA256}
            DOWNLOAD_DIR ${MOONRAY_WORK_ROOT}/downloads
            DOWNLOAD_EXTRACT_TIMESTAMP ON
        )
    else()
        message(FATAL_ERROR "${name}: give GIT_REPOSITORY and GIT_TAG, or URL and SHA256")
    endif()

    set(_patch "")
    if(DEP_PATCH_SCRIPT)
        set(_patch PATCH_COMMAND ${CMAKE_COMMAND} -DSOURCE_DIR=<SOURCE_DIR> -P ${DEP_PATCH_SCRIPT})
    elseif(DEP_PATCH_FILE)
        set(_patch
            PATCH_COMMAND ${CMAKE_COMMAND} -DSOURCE_DIR=<SOURCE_DIR> -DPATCH_FILE=${DEP_PATCH_FILE}
            -P ${MOONRAY_BUILDING_DIR}/cmake/apply_patch.cmake
        )
    endif()

    set(_common
        ${_source}
        ${_patch}
        SOURCE_DIR ${MOONRAY_WORK_ROOT}/src/${MOONRAY_PROFILE}/${name}
        STAMP_DIR ${CMAKE_BINARY_DIR}/stamp/${name}
        LOG_DIR ${MOONRAY_WORK_ROOT}/logs/${MOONRAY_PROFILE}
        LOG_DOWNLOAD ON
        LOG_CONFIGURE ON
        LOG_BUILD ON
        LOG_INSTALL ON
        LOG_OUTPUT_ON_FAILURE ON
        DEPENDS ${DEP_DEPENDS}
    )
endmacro()

# _moonray_finish: adds the optional POST_INSTALL and ARTIFACTS check steps after install.
macro(_moonray_finish name)
    # B011: see building/MAINTAINERS.md#b011 (verify installed outputs).
    set(_last_step install)

    if(DEP_POST_INSTALL)
        ExternalProject_Add_Step(
            ${name} post_install COMMAND ${MOONRAY_ENV} ${DEP_POST_INSTALL} DEPENDEES install
        )
        set(_last_step post_install)
    endif()

    if(DEP_ARTIFACTS)
        ExternalProject_Add_Step(
            ${name} verify
            COMMAND
                ${CMAKE_COMMAND} -DPREFIX=${MOONRAY_PREFIX} -DNAME=${name}
                "-DARTIFACTS=${DEP_ARTIFACTS}" -P
                ${MOONRAY_BUILDING_DIR}/cmake/verify_artifacts.cmake
            DEPENDEES ${_last_step}
        )
    endif()
endmacro()

# CMake-based dependency: configure, build and install out of tree.
function(moonray_cmake_dep name)
    _moonray_parse(${name} ${ARGN})
    ExternalProject_Add(
        ${name}
        ${_common}
        BINARY_DIR ${CMAKE_BINARY_DIR}/work/${name}
        CONFIGURE_COMMAND
            ${MOONRAY_ENV} ${CMAKE_COMMAND} -S <SOURCE_DIR>/${DEP_SOURCE_SUBDIR} -B <BINARY_DIR> -G
            "${CMAKE_GENERATOR}" ${_moonray_common_args} ${DEP_CMAKE_ARGS}
        BUILD_COMMAND ${MOONRAY_ENV} ${CMAKE_COMMAND} --build <BINARY_DIR> --parallel
                      ${MOONRAY_JOBS}
        INSTALL_COMMAND ${CMAKE_COMMAND} --install <BINARY_DIR>
    )
    _moonray_finish(${name})
endfunction()

# Autotools/Makefile dependency: configure, build and install inside the source tree.
function(moonray_make_dep name)
    _moonray_parse(${name} ${ARGN})

    if(DEP_NO_CONFIGURE)
        # B013: see building/MAINTAINERS.md#b013 (skipped commands and autotools timestamps).
        # An empty value would vanish from the argument list and re-enable the default step.
        set(configure CONFIGURE_COMMAND ${CMAKE_COMMAND} -E true)
    else()
        if(NOT DEP_CONFIGURE_COMMAND)
            set(DEP_CONFIGURE_COMMAND ./configure --prefix=${MOONRAY_PREFIX} ${DEP_CONFIGURE_ARGS})
        endif()

        # Autotools files extracted from a tarball must not be regenerated (it needs automake).
        set(configure
            CONFIGURE_COMMAND ${CMAKE_COMMAND} -DSOURCE_DIR=<SOURCE_DIR>
                -P ${MOONRAY_BUILDING_DIR}/cmake/touch_autotools.cmake
            COMMAND ${MOONRAY_ENV} ${DEP_CONFIGURE_COMMAND}
        )
    endif()

    if(DEP_NO_BUILD)
        set(build BUILD_COMMAND ${CMAKE_COMMAND} -E true)
    else()
        if(NOT DEP_BUILD_COMMAND)
            set(DEP_BUILD_COMMAND make -j${MOONRAY_JOBS})
        endif()
        set(build BUILD_COMMAND ${MOONRAY_ENV} ${DEP_BUILD_COMMAND})
    endif()

    if(NOT DEP_INSTALL_COMMAND)
        set(DEP_INSTALL_COMMAND make install)
    endif()

    ExternalProject_Add(
        ${name} ${_common} BUILD_IN_SOURCE ON ${configure} ${build}
        INSTALL_COMMAND ${MOONRAY_ENV} ${DEP_INSTALL_COMMAND}
    )
    _moonray_finish(${name})
endfunction()
