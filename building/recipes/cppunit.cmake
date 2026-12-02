# B011: see building/MAINTAINERS.md#b011 (pinned test-library source and artifacts).

moonray_make_dep(
    cppunit URL https://dev-www.libreoffice.org/src/cppunit-${CPPUNIT_VERSION}.tar.gz
    SHA256 ${CPPUNIT_SHA256} ARTIFACTS lib/libcppunit.* include/cppunit/Test.h
)
