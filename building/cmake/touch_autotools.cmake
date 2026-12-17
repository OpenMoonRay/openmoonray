# Usage: cmake -DSOURCE_DIR=<tree> -P touch_autotools.cmake
# Gives generated autotools files fresh timestamps, in dependency order, so make does not
# try to regenerate them (which would require automake). Harmless for non-autotools trees.
# B013: see building/MAINTAINERS.md#b013.

file(GLOB_RECURSE templates ${SOURCE_DIR}/*.in)
# Generated from testsuite.at by autom4te; log4cplus ships it prebuilt.
file(GLOB_RECURSE testsuites ${SOURCE_DIR}/testsuite)
set(ordered ${SOURCE_DIR}/aclocal.m4 ${templates} ${SOURCE_DIR}/configure ${testsuites})
foreach(file IN LISTS ordered)
    if(EXISTS ${file})
        file(TOUCH ${file})
    endif()
endforeach()
