# B019: see building/MAINTAINERS.md#b019 (macOS library alias and TLS selection).
# B014: see building/MAINTAINERS.md#b014 (disable optional host-linked features).

if(APPLE)
    set(_curl_tls --with-secure-transport)
    # MoonRay's FindLibcurl looks for libcurl.so.4, even on macOS.
    set(_curl_post ln -sf ${MOONRAY_PREFIX}/lib/libcurl.4.dylib ${MOONRAY_PREFIX}/lib/libcurl.so.4)
else()
    set(_curl_tls --with-openssl=${MOONRAY_PREFIX} "LDFLAGS=-Wl,-rpath,${MOONRAY_PREFIX}/lib")
    set(_curl_post "")
endif()

# Every --without-* below turns off an optional feature that would otherwise link a host library.
moonray_make_dep(
    curl
    URL https://curl.se/download/curl-${CURL_VERSION}.tar.gz
    SHA256 ${CURL_SHA256}
    DEPENDS openssl
    CONFIGURE_ARGS ${_curl_tls} --without-brotli --without-zstd --without-libidn2 --without-libpsl
                   --without-nghttp2 --without-libssh2 --disable-ldap
    POST_INSTALL ${_curl_post}
    ARTIFACTS lib/libcurl.* include/curl/curl.h
)
