# B003: see building/MAINTAINERS.md#b003 (prefix RPATH, not Linux loader overrides).
# B004: see building/MAINTAINERS.md#b004 (Apple silicon target).
# B015: see building/MAINTAINERS.md#b015 (host-maintained CA certificates).

if(APPLE)
    set(_openssl_target darwin64-arm64-cc)
    set(_openssl_ca_bundle /etc/ssl/cert.pem)
else()
    set(_openssl_target linux-x86_64)
    set(_openssl_ca_bundle /etc/pki/tls/certs/ca-bundle.crt)
endif()

moonray_make_dep(
    openssl
    GIT_REPOSITORY https://github.com/openssl/openssl.git
    GIT_TAG openssl-${OPENSSL_VERSION}
    CONFIGURE_COMMAND ./Configure ${_openssl_target} --prefix=${MOONRAY_PREFIX}
                      --openssldir=${MOONRAY_PREFIX} --libdir=lib "-Wl,-rpath,${MOONRAY_PREFIX}/lib"
    INSTALL_COMMAND make install_sw install_ssldirs
    POST_INSTALL ${CMAKE_COMMAND} "-DPREFIX=${MOONRAY_PREFIX}" "-DCA_BUNDLE=${_openssl_ca_bundle}"
                 -P "${MOONRAY_BUILDING_DIR}/cmake/install_openssl_ca.cmake"
    ARTIFACTS lib/libssl.* lib/libcrypto.* include/openssl/ssl.h cert.pem
)
