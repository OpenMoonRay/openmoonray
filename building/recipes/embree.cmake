# B018: see building/MAINTAINERS.md#b018 (ISA selection and Clang source patch).
# B001: see building/MAINTAINERS.md#b001 (MoonRay-compatible ISPC).

if(APPLE)
    set(_embree_isa -DEMBREE_MAX_ISA=NEON -DEMBREE_ISA_NEON=ON)
else()
    set(_embree_isa -DEMBREE_MAX_ISA=AVX512)
endif()

moonray_cmake_dep(
    embree
    GIT_REPOSITORY https://github.com/RenderKit/embree.git
    GIT_TAG v${EMBREE_VERSION}
    DEPENDS onetbb ispc
    PATCH_SCRIPT ${MOONRAY_BUILDING_DIR}/patches/embree-4.2.0-debug-operators.cmake
    CMAKE_ARGS
        -DEMBREE_ISPC_SUPPORT=ON -DEMBREE_ISPC_EXECUTABLE=${MOONRAY_PREFIX}/bin/ispc
        -DEMBREE_TBB_ROOT=${MOONRAY_TBB_ROOT} -DEMBREE_IGNORE_INVALID_RAYS=ON -DEMBREE_RAY_MASK=ON
        -DEMBREE_TUTORIALS=OFF -DBUILD_SHARED_LIBS=ON ${_embree_isa}
    ARTIFACTS lib*/cmake/embree-*/embree-config.cmake
)
