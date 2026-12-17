# B014: see building/MAINTAINERS.md#b014.
# --disable-https: HTTPS support would link the host's GnuTLS; MoonRay does not use it.

moonray_make_dep(
    libmicrohttpd
    URL https://ftp.gnu.org/gnu/libmicrohttpd/libmicrohttpd-${LIBMICROHTTPD_VERSION}.tar.gz
    SHA256 ${LIBMICROHTTPD_SHA256}
    CONFIGURE_ARGS --disable-https --disable-doc --disable-examples
    ARTIFACTS lib/libmicrohttpd.* include/microhttpd.h
)
