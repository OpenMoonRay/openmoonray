# B015: see building/MAINTAINERS.md#b015 (b2 Python selection and combined install).
# B014: see building/MAINTAINERS.md#b014 (exclude optional host libraries).

string(REGEX MATCH "^[0-9]+\\.[0-9]+" _python_mm ${PYTHON_VERSION})
string(REPLACE "." "_" _boost_underscored ${BOOST_VERSION})
set(_python ${MOONRAY_PREFIX}/bin/python3)
if(APPLE)
    set(_toolset clang)
else()
    set(_toolset gcc)
endif()

# Select the configured compiler rather than b2's default toolset from PATH.
set(_boost_jam ${CMAKE_BINARY_DIR}/boost-user-config.jam)
file(
    WRITE ${_boost_jam}
    "using ${_toolset} : ${CMAKE_CXX_COMPILER_VERSION} : \"${CMAKE_CXX_COMPILER}\" ;\n"
    "using python : ${_python_mm} : \"${_python}\" : \"${MOONRAY_PREFIX}/include/python${_python_mm}\" : \"${MOONRAY_PREFIX}/lib\" ;\n"
)

# b2 builds and installs in one step, so INSTALL_COMMAND does nothing.
# --disable-icu, NO_ZSTD and NO_LZMA stop Boost linking host libraries (ICU, zstd, lzma).
moonray_make_dep(
    boost
    URL https://archives.boost.io/release/${BOOST_VERSION}/source/boost_${_boost_underscored}.tar.gz
    SHA256 ${BOOST_SHA256}
    DEPENDS python
    CONFIGURE_COMMAND ./bootstrap.sh --prefix=${MOONRAY_PREFIX} --with-toolset=${_toolset}
                      --with-python=${_python}
    BUILD_COMMAND
        ./b2
        install
        -j${MOONRAY_JOBS}
        --user-config=${_boost_jam}
        variant=release
        toolset=${_toolset}-${CMAKE_CXX_COMPILER_VERSION}
        link=shared
        threading=multi
        cxxstd=${MOONRAY_CXX_STANDARD}
        --disable-icu
        -sNO_ZSTD=1
        -sNO_LZMA=1
        --with-python
        --with-filesystem
        --with-system
        --with-thread
        --with-regex
        --with-date_time
        --with-chrono
        --with-program_options
        --with-iostreams
    INSTALL_COMMAND ${CMAKE_COMMAND} -E echo "installed by b2"
    ARTIFACTS lib*/cmake/Boost-*/BoostConfig.cmake lib*/libboost_python*
)
