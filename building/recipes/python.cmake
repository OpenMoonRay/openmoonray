# B015: see building/MAINTAINERS.md#b015 (shared Python with profile OpenSSL).
# B003: see building/MAINTAINERS.md#b003 (RPATH instead of LD_LIBRARY_PATH).
# Built early: Boost, OpenImageIO and OpenUSD need its headers and libpython.
# The rpath lets the installed python3 find libpython without LD_LIBRARY_PATH.

moonray_make_dep(
    python
    URL https://www.python.org/ftp/python/${PYTHON_VERSION}/Python-${PYTHON_VERSION}.tgz
    SHA256 ${PYTHON_SHA256}
    DEPENDS openssl
    CONFIGURE_ARGS --enable-shared --with-ensurepip=install --with-openssl=${MOONRAY_PREFIX}
                   --with-openssl-rpath=auto "LDFLAGS=-Wl,-rpath,${MOONRAY_PREFIX}/lib"
    ARTIFACTS bin/python3 lib/libpython3.*
)
