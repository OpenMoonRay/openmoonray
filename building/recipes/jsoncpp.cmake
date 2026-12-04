# B014: see building/MAINTAINERS.md#b014 (shared library, no extra builds/tests).

moonray_cmake_dep(
    jsoncpp
    GIT_REPOSITORY https://github.com/open-source-parsers/jsoncpp.git
    GIT_TAG ${JSONCPP_VERSION}
    CMAKE_ARGS -DJSONCPP_WITH_TESTS=OFF -DJSONCPP_WITH_POST_BUILD_UNITTEST=OFF
               -DBUILD_SHARED_LIBS=ON -DBUILD_STATIC_LIBS=OFF -DBUILD_OBJECT_LIBS=OFF
    ARTIFACTS lib/libjsoncpp.*
)
