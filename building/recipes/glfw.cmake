# B035: see building/MAINTAINERS.md#b035 (the replacement GUI does not use Qt).

set(_glfw_platform_args "")
if(NOT APPLE)
    set(_glfw_platform_args -DGLFW_BUILD_X11=ON -DGLFW_BUILD_WAYLAND=OFF)
endif()

moonray_cmake_dep(
    glfw
    GIT_REPOSITORY https://github.com/glfw/glfw.git
    GIT_TAG ${GLFW_VERSION}
    CMAKE_ARGS -DBUILD_SHARED_LIBS=ON -DGLFW_INSTALL=ON -DGLFW_BUILD_DOCS=OFF -DGLFW_BUILD_TESTS=OFF
               -DGLFW_BUILD_EXAMPLES=OFF ${_glfw_platform_args}
    ARTIFACTS lib/libglfw.* include/GLFW/glfw3.h lib/cmake/glfw3/glfw3Config.cmake
)
