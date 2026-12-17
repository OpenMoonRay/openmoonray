# B016: see building/MAINTAINERS.md#b016 (profile-owned OCIO dependency).
# B031: see building/MAINTAINERS.md#b031 (upstream tag spelling).

string(REPLACE "." "_" _expat_tag ${EXPAT_VERSION})

# OpenColorIO would otherwise pick up a host copy (MacPorts, Homebrew, distro -devel).
moonray_cmake_dep(
    expat
    GIT_REPOSITORY https://github.com/libexpat/libexpat.git
    GIT_TAG R_${_expat_tag}
    SOURCE_SUBDIR expat
    CMAKE_ARGS -DEXPAT_BUILD_TESTS=OFF -DEXPAT_BUILD_TOOLS=OFF -DEXPAT_BUILD_EXAMPLES=OFF
               -DEXPAT_BUILD_DOCS=OFF -DEXPAT_SHARED_LIBS=ON
    ARTIFACTS lib/libexpat.*
)
