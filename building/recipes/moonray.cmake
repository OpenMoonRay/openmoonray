# Builds this repository against the dependency prefix, installs it to MOONRAY_INSTALL_PREFIX,
# then runs the unit-labelled tests. Include last so every dependency target exists.

set(MOONRAY_INSTALL_PREFIX ${MOONRAY_WORK_ROOT}/install/${MOONRAY_PROFILE}-moonray-release)
get_filename_component(_moonray_source ${MOONRAY_BUILDING_DIR}/.. ABSOLUTE)

set(_moonray_deps
    python
    boost
    onetbb
    imath
    openexr
    opencolorio
    opensubdiv
    blosc
    openvdb
    openimageio
    ispc
    embree
    oidn
    openusd
    cppunit
    jsoncpp
    lua
    random123
    openssl
    curl
    libmicrohttpd
    log4cplus
    freetype
    vulkan-loader
    glfw
)
if(MOONRAY_USE_HOUDINI_USD)
    # B002: see building/MAINTAINERS.md#b002 (use Houdini's USD instead).
    list(REMOVE_ITEM _moonray_deps openusd)
endif()
if(APPLE)
    list(APPEND _moonray_deps libuuid)
endif()

set(_moonray_generator "")
set(_moonray_build_env ${MOONRAY_ENV})
set(_moonray_extra_args "")
set(_moonray_install_rpath "${MOONRAY_INSTALL_PREFIX}/lib$<SEMICOLON>${MOONRAY_PREFIX}/lib")
if(APPLE)
    # CMake's METAL language needs the Xcode generator.
    # B004: see building/MAINTAINERS.md#b004.
    set(_moonray_generator CMAKE_GENERATOR Xcode)
    set(_moonray_build_env ${MOONRAY_XCODE_ENV})
else()
    # MoonRay's Linux RPATH ($ORIGIN/../lib64) expects libraries in lib64.
    # B009: see building/MAINTAINERS.md#b009.
    list(APPEND _moonray_extra_args -DCMAKE_INSTALL_LIBDIR=lib64)
    # XPU is opt-in; its CUDA and OptiX locations come from the generated context.
    # B008: see building/MAINTAINERS.md#b008.
    if(MOONRAY_USE_OPTIX)
        list(APPEND _moonray_extra_args -DMOONRAY_USE_OPTIX=ON)
    else()
        list(APPEND _moonray_extra_args -DMOONRAY_USE_OPTIX=OFF)
    endif()
endif()
if(MOONRAY_USE_HOUDINI_USD)
    string(APPEND _moonray_install_rpath "$<SEMICOLON>${MOONRAY_HOUDINI_LIBRARY_DIR}")
endif()

ExternalProject_Add(
    moonray
    DOWNLOAD_COMMAND ""
    SOURCE_DIR ${_moonray_source}
    BINARY_DIR ${MOONRAY_WORK_ROOT}/build-moonray/${MOONRAY_PROFILE}-release
    STAMP_DIR ${CMAKE_BINARY_DIR}/stamp/moonray
    LOG_DIR ${MOONRAY_WORK_ROOT}/logs/${MOONRAY_PROFILE}
    LOG_CONFIGURE ON
    LOG_BUILD ON
    LOG_INSTALL ON
    LOG_TEST ON
    LOG_OUTPUT_ON_FAILURE ON
    ${_moonray_generator}
    DEPENDS ${_moonray_deps}
    CMAKE_ARGS
        ${_moonray_common_args}
        -DCMAKE_INSTALL_PREFIX=${MOONRAY_INSTALL_PREFIX}
        -DCMAKE_INSTALL_RPATH=${_moonray_install_rpath}
        # B006: see building/MAINTAINERS.md#b006 (application language standard).
        -DCMAKE_CXX_STANDARD=${MOONRAY_MOONRAY_CXX_STANDARD}
        -DMOONRAY_DEPENDENCY_CONTEXT=${MOONRAY_CONTEXT_FILE}
        # Must stay unset with the Xcode generator; clears a value cached by an earlier build.
        # B004: see building/MAINTAINERS.md#b004.
        -UCMAKE_ISPC_COMPILER
        # B035: see building/MAINTAINERS.md#b035 (renderer build without Qt).
        -DBUILD_QT_APPS=OFF
        ${_moonray_extra_args}
    # MoonRay's own sources change between runs; its build is incremental, so always run it.
    # B010: see building/MAINTAINERS.md#b010.
    BUILD_ALWAYS ON
    BUILD_COMMAND ${_moonray_build_env} ${CMAKE_COMMAND} --build <BINARY_DIR> --config Release
                  --parallel ${MOONRAY_JOBS}
    INSTALL_COMMAND ${CMAKE_COMMAND} --install <BINARY_DIR> --config Release
    # B011: see building/MAINTAINERS.md#b011 (fail if the unit-test set is empty).
    TEST_COMMAND
        ${MOONRAY_ENV} ${CMAKE_COMMAND} -E env ISPC=${MOONRAY_PREFIX}/bin/ispc
        PATH=${MOONRAY_PREFIX}/bin:$ENV{PATH} ${CMAKE_CTEST_COMMAND} --test-dir <BINARY_DIR> -C
        Release -L unit -j ${MOONRAY_JOBS} --output-on-failure --no-tests=error --timeout 600
    TEST_AFTER_INSTALL ON
    STEP_TARGETS test
)

# B010: see building/MAINTAINERS.md#b010 (generated SDK inputs invalidate configure).
ExternalProject_Add_StepDependencies(moonray configure "${MOONRAY_CONTEXT_FILE}")
if(MOONRAY_USE_HOUDINI_USD)
    ExternalProject_Add_StepDependencies(
        moonray configure "${MOONRAY_HOUDINI_PXR_CONFIG_DIR}/pxrConfig.cmake"
    )
    if(APPLE)
        ExternalProject_Add_StepDependencies(
            moonray configure "${MOONRAY_TBB_ROOT}/lib/cmake/TBB/TBBConfig.cmake"
        )
    endif()
endif()
