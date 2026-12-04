# Host checks. Fail at configure time, with a message that says how to fix it,
# instead of failing hours into a build. Included after the profile is loaded.

if(APPLE)
    # B004: see building/MAINTAINERS.md#b004 (supported macOS host and GPU backend).
    if(NOT CMAKE_HOST_SYSTEM_PROCESSOR STREQUAL "arm64")
        message(
            FATAL_ERROR "Apple silicon (arm64) is required; found ${CMAKE_HOST_SYSTEM_PROCESSOR}"
        )
    endif()
    if(MOONRAY_USE_OPTIX)
        message(FATAL_ERROR "XPU (OptiX) is Linux only; macOS renders on the GPU with Metal")
    endif()

    # Direct Xcode compiler paths need an explicit SDK, unlike /usr/bin's shims.
    if(NOT IS_ABSOLUTE "${CMAKE_OSX_SYSROOT}")
        set(_moonray_sdk "${CMAKE_OSX_SYSROOT}")
        if(NOT _moonray_sdk)
            set(_moonray_sdk macosx)
        endif()
        # Preserve xcrun's versioned SDK bundle path rather than resolving its symlink.
        execute_process(
            COMMAND xcrun --sdk "${_moonray_sdk}" --show-sdk-path OUTPUT_VARIABLE CMAKE_OSX_SYSROOT
            OUTPUT_STRIP_TRAILING_WHITESPACE COMMAND_ERROR_IS_FATAL ANY
        )
    endif()
    if(NOT IS_DIRECTORY "${CMAKE_OSX_SYSROOT}/usr/include")
        message(
            FATAL_ERROR
                "macOS SDK headers not found in '${CMAKE_OSX_SYSROOT}'. "
                "Select a complete Xcode installation or set CMAKE_OSX_SYSROOT to a macOS SDK."
        )
    endif()

elseif(UNIX)
    # B033: see building/MAINTAINERS.md#b033 (profile compiler minimum).
    # The compiler must be GCC at least as new as the profile asks for.
    if(NOT CMAKE_CXX_COMPILER_ID STREQUAL "GNU" OR CMAKE_CXX_COMPILER_VERSION VERSION_LESS
                                                   ${MOONRAY_MIN_GCC}
    )
        message(
            FATAL_ERROR
                "GCC >= ${MOONRAY_MIN_GCC} is required; found ${CMAKE_CXX_COMPILER_ID} ${CMAKE_CXX_COMPILER_VERSION}.\n"
                "On Rocky 9: sudo dnf install gcc-toolset-${MOONRAY_MIN_GCC}-gcc-c++ && "
                "source /opt/rh/gcc-toolset-${MOONRAY_MIN_GCC}/enable"
        )
    endif()

    # The old system TBB headers make OpenUSD pick the wrong TBB API.
    # B005: see building/MAINTAINERS.md#b005.
    if(EXISTS /usr/include/tbb/tbb_stddef.h)
        message(
            FATAL_ERROR "Legacy system TBB headers found (/usr/include/tbb/tbb_stddef.h).\n"
                        "Remove them first: sudo dnf remove tbb-devel"
        )
    endif()

    if(MOONRAY_USE_OPTIX)
        # B008: see building/MAINTAINERS.md#b008 (fail early for missing external SDKs).
        if(NOT EXISTS "${CUDAToolkit_ROOT}/bin/nvcc")
            string(REPLACE . - _cuda_package ${MOONRAY_CUDA_VERSION})
            message(
                FATAL_ERROR
                    "XPU needs CUDA ${MOONRAY_CUDA_VERSION}, but '${CUDAToolkit_ROOT}/bin/nvcc' was not found.\n"
                    "Install it (sudo dnf install cuda-toolkit-${_cuda_package}) or pass -DCUDAToolkit_ROOT=<dir>"
            )
        endif()
        if(NOT OPTIX_ROOT OR NOT EXISTS "${OPTIX_ROOT}/include/optix.h")
            message(
                FATAL_ERROR
                    "XPU needs the OptiX SDK headers, but OPTIX_ROOT='${OPTIX_ROOT}' has no include/optix.h.\n"
                    "Download OptiX 7.6 from NVIDIA and pass -DOPTIX_ROOT=<SDK dir>"
            )
        endif()
    endif()

else()
    message(FATAL_ERROR "Unsupported host OS: ${CMAKE_HOST_SYSTEM_NAME}")
endif()
