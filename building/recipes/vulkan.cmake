# B023: see building/MAINTAINERS.md#b023 (discovery without window-system backends).
# hdMoonray only needs find_package(Vulkan); the headers plus the loader satisfy it.

moonray_cmake_dep(
    vulkan-headers GIT_REPOSITORY https://github.com/KhronosGroup/Vulkan-Headers.git
    GIT_TAG v${VULKAN_VERSION} ARTIFACTS include/vulkan/vulkan.h
)

# The WSI (window system) options are off: nothing here needs them, and with them on the
# loader would link the host's X11/Wayland libraries.
moonray_cmake_dep(
    vulkan-loader
    GIT_REPOSITORY https://github.com/KhronosGroup/Vulkan-Loader.git
    GIT_TAG v${VULKAN_VERSION}
    DEPENDS vulkan-headers
    CMAKE_ARGS -DBUILD_TESTS=OFF -DBUILD_WSI_XCB_SUPPORT=OFF -DBUILD_WSI_XLIB_SUPPORT=OFF
               -DBUILD_WSI_WAYLAND_SUPPORT=OFF -DVULKAN_HEADERS_INSTALL_DIR=${MOONRAY_PREFIX}
    ARTIFACTS lib/libvulkan.*
)
