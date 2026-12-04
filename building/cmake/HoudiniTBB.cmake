# B026: see building/MAINTAINERS.md#b026 (one TBB runtime in Houdini).

function(moonray_configure_houdini_tbb include_dir library_dir)
    foreach(path tbb/tbb.h oneapi/tbb/version.h)
        _moonray_houdini_require_sdk_file("${include_dir}/${path}")
    endforeach()
    file(READ "${include_dir}/oneapi/tbb/version.h" header)
    foreach(component MAJOR MINOR PATCH)
        if(NOT header MATCHES "#define[ \t]+TBB_VERSION_${component}[ \t]+([0-9]+)")
            message(FATAL_ERROR "Missing TBB_VERSION_${component} in Houdini SDK")
        endif()
        set(${component} "${CMAKE_MATCH_1}")
    endforeach()
    set(MOONRAY_HOUDINI_TBB_VERSION "${MAJOR}.${MINOR}.${PATCH}")
    if(NOT header MATCHES "#define[ \t]+TBB_INTERFACE_VERSION[ \t]+([0-9]+)")
        message(FATAL_ERROR "Missing TBB_INTERFACE_VERSION in Houdini SDK")
    endif()
    set(MOONRAY_HOUDINI_TBB_INTERFACE "${CMAKE_MATCH_1}")

    file(GLOB stale_tbb "${MOONRAY_PREFIX}/lib/libtbb*.dylib")
    if(stale_tbb)
        message(
            FATAL_ERROR
                "This Houdini prefix contains a separately built TBB. Use a fresh MOONRAY_WORK_ROOT "
                "or run the sandbox with clean=true; do not reuse this dependency tree."
        )
    endif()

    set(root "${MOONRAY_WORK_ROOT}/context/${MOONRAY_PROFILE}/houdini-tbb")
    file(MAKE_DIRECTORY "${root}/include" "${root}/lib/cmake/TBB")
    foreach(path tbb oneapi)
        file(CREATE_LINK "${include_dir}/${path}" "${root}/include/${path}" SYMBOLIC)
    endforeach()
    foreach(component tbb tbbmalloc tbbmalloc_proxy)
        set(library "${library_dir}/lib${component}.dylib")
        _moonray_houdini_require_sdk_file("${library}")
        file(CREATE_LINK "${library}" "${root}/lib/lib${component}.dylib" SYMBOLIC)
    endforeach()
    set(MOONRAY_HOUDINI_TBB_INCLUDE_DIR "${include_dir}")
    set(MOONRAY_HOUDINI_TBB_LIBRARY_DIR "${library_dir}")
    configure_file(
        "${MOONRAY_BUILDING_DIR}/cmake/houdini-TBBConfig.cmake.in"
        "${root}/lib/cmake/TBB/TBBConfig.cmake" @ONLY
    )
    include(CMakePackageConfigHelpers)
    write_basic_package_version_file(
        "${root}/lib/cmake/TBB/TBBConfigVersion.cmake" VERSION "${MOONRAY_HOUDINI_TBB_VERSION}"
        COMPATIBILITY SameMajorVersion
    )
    set(MOONRAY_TBB_ROOT "${root}" PARENT_SCOPE)
    message(STATUS "Using Houdini TBB ${MOONRAY_HOUDINI_TBB_VERSION} (${library_dir})")
endfunction()
