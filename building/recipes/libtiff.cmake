# B016: see building/MAINTAINERS.md#b016 (profile-owned OIIO codec).
# B014: see building/MAINTAINERS.md#b014 (disable optional codecs).
# JPEG comes from our own jpeg build. The optional codecs are switched off so libtiff
# does not pick up host copies of them.

moonray_cmake_dep(
    libtiff
    GIT_REPOSITORY https://gitlab.com/libtiff/libtiff.git
    GIT_TAG v${LIBTIFF_VERSION}
    DEPENDS jpeg
    CMAKE_ARGS
        -Dtiff-tools=OFF -Dtiff-tests=OFF -Dtiff-contrib=OFF -Dtiff-docs=OFF -Dlibdeflate=OFF
        -Dzstd=OFF -Dlzma=OFF -Dwebp=OFF -Djbig=OFF -Dlerc=OFF -Dcxx=OFF -DBUILD_SHARED_LIBS=ON
    ARTIFACTS lib*/libtiff.*
)
