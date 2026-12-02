# B005: see building/MAINTAINERS.md#b005 (profile-owned oneTBB, not legacy headers).
# B014: see building/MAINTAINERS.md#b014 (no tests or strict upstream warnings).

if(APPLE AND MOONRAY_USE_HOUDINI_USD)
    # Keep existing dependency edges, but use the SDK instead of building another TBB.
    add_custom_target(onetbb)
    return()
endif()
moonray_cmake_dep(
    onetbb GIT_REPOSITORY https://github.com/oneapi-src/oneTBB.git GIT_TAG v${ONETBB_VERSION}
    CMAKE_ARGS -DTBB_TEST=OFF -DTBB_STRICT=OFF ARTIFACTS lib*/cmake/TBB/TBBConfig.cmake
                                                         lib*/libtbb.*
)
