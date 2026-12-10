# B010: see building/MAINTAINERS.md#b010 (conservative dependency invalidation).

function(moonray_check_build_state out_fingerprint)
    file(
        GLOB_RECURSE definitions CONFIGURE_DEPENDS "${MOONRAY_BUILDING_DIR}/cmake/*"
        "${MOONRAY_BUILDING_DIR}/recipes/*" "${MOONRAY_BUILDING_DIR}/patches/*"
    )
    list(
        APPEND definitions "${MOONRAY_BUILDING_DIR}/CMakeLists.txt"
        "${MOONRAY_BUILDING_DIR}/profiles/${MOONRAY_PROFILE_FILE}"
    )
    list(SORT definitions)
    set(inputs "")
    foreach(path IN LISTS definitions)
        set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${path}")
        file(SHA256 "${path}" digest)
        file(RELATIVE_PATH name "${MOONRAY_BUILDING_DIR}" "${path}")
        string(APPEND inputs "${name}=${digest}\n")
    endforeach()

    foreach(
        variable
        MOONRAY_PROFILE
        MOONRAY_PROFILE_FILE
        MOONRAY_WORK_ROOT
        MOONRAY_BUILDING_DIR
        CMAKE_BINARY_DIR
        CMAKE_GENERATOR
        CMAKE_MAKE_PROGRAM
        CMAKE_C_COMPILER
        CMAKE_C_COMPILER_ID
        CMAKE_C_COMPILER_VERSION
        CMAKE_CXX_COMPILER
        CMAKE_CXX_COMPILER_ID
        CMAKE_CXX_COMPILER_VERSION
        CMAKE_OSX_SYSROOT
        CMAKE_C_FLAGS
        CMAKE_CXX_FLAGS
        CMAKE_EXE_LINKER_FLAGS
        CMAKE_SHARED_LINKER_FLAGS
        MOONRAY_USE_OPTIX
        MOONRAY_USE_HOUDINI_USD
    )
        string(APPEND inputs "${variable}=${${variable}}\n")
    endforeach()

    set(sdk_files "")
    if(MOONRAY_USE_HOUDINI_USD)
        file(REAL_PATH "${HOUDINI_INSTALL_DIR}" sdk_root)
        string(APPEND inputs "HOUDINI_INSTALL_DIR=${sdk_root}\n")
        file(
            GLOB
            sdk_files
            CONFIGURE_DEPENDS
            "${sdk_root}/toolkit/cmake/HoudiniConfig.cmake"
            "${sdk_root}/toolkit/include/pxr/pxr.h"
            "${sdk_root}/toolkit/include/python*/patchlevel.h"
            "${sdk_root}/toolkit/include/oneapi/tbb/version.h"
            "${sdk_root}/Frameworks/Houdini.framework/Resources/toolkit/include/pxr/pxr.h"
            "${sdk_root}/Frameworks/Houdini.framework/Resources/toolkit/include/oneapi/tbb/version.h"
            "${sdk_root}/Frameworks/Houdini.framework/Resources/toolkit/cmake/HoudiniConfig.cmake"
            "${sdk_root}/Frameworks/Houdini.framework/Resources/Info.plist"
            "${sdk_root}/Frameworks/Houdini.framework/Versions/Current/Resources/toolkit/include/pxr/pxr.h"
            "${sdk_root}/Frameworks/Houdini.framework/Versions/Current/Resources/toolkit/include/oneapi/tbb/version.h"
            "${sdk_root}/Frameworks/Houdini.framework/Versions/Current/Resources/toolkit/cmake/HoudiniConfig.cmake"
            "${sdk_root}/Frameworks/Houdini.framework/Versions/Current/Resources/Info.plist"
            "${sdk_root}/Frameworks/Python.framework/Versions/3.11/include/python3.11/patchlevel.h"
        )
    endif()

    if(MOONRAY_USE_OPTIX)
        foreach(variable OPTIX_ROOT CUDAToolkit_ROOT)
            file(REAL_PATH "${${variable}}" sdk_root)
            string(APPEND inputs "${variable}=${sdk_root}\n")
        endforeach()
        list(APPEND sdk_files "${OPTIX_ROOT}/include/optix.h" "${CUDAToolkit_ROOT}/version.json")
    endif()

    if(APPLE)
        list(APPEND sdk_files "${CMAKE_OSX_SYSROOT}/SDKSettings.json")
    endif()

    list(SORT sdk_files)
    foreach(path IN LISTS sdk_files)
        if(EXISTS "${path}")
            set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${path}")
            file(SHA256 "${path}" digest)
            string(APPEND inputs "${path}=${digest}\n")
        endif()
    endforeach()

    string(SHA256 fingerprint "${inputs}")
    set(marker "${MOONRAY_WORK_ROOT}/context/${MOONRAY_PROFILE}/build-state.sha256")
    if(EXISTS "${marker}")
        file(READ "${marker}" previous)
        string(STRIP "${previous}" previous)
        if(previous STREQUAL fingerprint)
            set(${out_fingerprint} "${fingerprint}" PARENT_SCOPE)
            return()
        endif()

        set(reason "Build definitions or selected toolchain/SDK metadata changed")
    elseif(IS_DIRECTORY "${MOONRAY_PREFIX}" OR IS_DIRECTORY "${CMAKE_BINARY_DIR}/stamp")
        set(reason "Existing dependencies have no build-state fingerprint")
    else()
        set(${out_fingerprint} "${fingerprint}" PARENT_SCOPE)
        return()
    endif()

    message(
        FATAL_ERROR
            "${reason} for ${MOONRAY_PROFILE}.\n"
            "Refusing to reuse potentially stale dependencies. Remove this profile's "
            "saved state, then reconfigure:\n"
            "  rm -rf ${MOONRAY_WORK_ROOT}/build/${MOONRAY_PROFILE} "
            "${MOONRAY_WORK_ROOT}/build-moonray/${MOONRAY_PROFILE}-release "
            "${MOONRAY_WORK_ROOT}/install/${MOONRAY_PROFILE}-deps "
            "${MOONRAY_WORK_ROOT}/install/${MOONRAY_PROFILE}-moonray-release "
            "${MOONRAY_WORK_ROOT}/install/${MOONRAY_PROFILE}-moonray-debug "
            "${MOONRAY_WORK_ROOT}/context/${MOONRAY_PROFILE} "
            "${MOONRAY_WORK_ROOT}/src/${MOONRAY_PROFILE}\n"
            "This keeps downloads/ and other profiles untouched. See "
            "building/README.md#rebuilding for details.\n"
            "Do not delete only the fingerprint file under context/${MOONRAY_PROFILE}/; "
            "that leaves the stale dependencies it describes in place."
    )
endfunction()
