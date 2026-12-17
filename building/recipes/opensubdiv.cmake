# B017: see building/MAINTAINERS.md#b017 (version-dependent Metal shader header).
# B014: see building/MAINTAINERS.md#b014 (minimal backends and build products).

string(REPLACE "." "_" _osd_tag ${OPENSUBDIV_VERSION})

# CPU-only build: every NO_* option below disables an optional feature, GPU backend, test or doc.
set(_osd_gpu -DNO_METAL=1)
if(APPLE)
    # USD's hdSt needs mtlPatchShaderSource.h. 3.7 can install it on its own;
    # 3.6 installs it only together with the Metal backend.
    if(OPENSUBDIV_VERSION VERSION_LESS 3.7)
        set(_osd_gpu -DNO_METAL=0)
    else()
        list(APPEND _osd_gpu -DOSD_PATCH_SHADER_SOURCE_MSL=ON)
    endif()
endif()

moonray_cmake_dep(
    opensubdiv
    GIT_REPOSITORY https://github.com/PixarAnimationStudios/OpenSubdiv.git
    GIT_TAG v${_osd_tag}
    CMAKE_ARGS
        -DNO_PTEX=1
        -DNO_OMP=1
        -DNO_TBB=1
        -DNO_CUDA=1
        -DNO_OPENCL=1
        -DNO_CLEW=1
        -DNO_REGRESSION=1
        -DNO_EXAMPLES=1
        -DNO_TUTORIALS=1
        -DNO_DOC=1
        -DNO_TESTS=1
        -DNO_GLTESTS=1
        -DNO_GLFW_X11=1
        ${_osd_gpu}
    ARTIFACTS lib*/cmake/OpenSubdiv/OpenSubdivConfig.cmake lib*/libosdCPU.*
)
