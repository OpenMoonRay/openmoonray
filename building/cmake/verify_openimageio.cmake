# B016: see building/MAINTAINERS.md#b016 (OpenJPEG ABI and RPATH verification).
# B027: see building/MAINTAINERS.md#b027 (complements, not replaces, leak checking).
# B007: see building/MAINTAINERS.md#b007 (required Ptex input plugin).

execute_process(
    COMMAND "${PREFIX}/bin/oiiotool" --list-formats RESULT_VARIABLE _result OUTPUT_VARIABLE _formats
    ERROR_VARIABLE _error
)
if(NOT _result EQUAL 0)
    message(FATAL_ERROR "oiiotool failed to list formats: ${_error}")
endif()
if(NOT _formats MATCHES "(^|[\r\n])[ \t]*ptex[ \t:]")
    message(FATAL_ERROR "OpenImageIO has no Ptex input plugin:\n${_formats}")
endif()
message(STATUS "OpenImageIO provides the Ptex input plugin")

if(NOT APPLE)
    return()
endif()

file(GLOB _oiio_libraries "${PREFIX}/lib/libOpenImageIO.*.dylib")
if(NOT _oiio_libraries)
    message(FATAL_ERROR "No installed OpenImageIO dylib found in ${PREFIX}/lib")
endif()
list(GET _oiio_libraries 0 _oiio_library)

execute_process(
    COMMAND otool -L "${_oiio_library}" RESULT_VARIABLE _result OUTPUT_VARIABLE _dependencies
    ERROR_VARIABLE _error
)
if(NOT _result EQUAL 0)
    message(FATAL_ERROR "otool failed for ${_oiio_library}: ${_error}")
endif()
if(NOT _dependencies MATCHES "@rpath/libopenjp2\\.7\\.dylib")
    message(
        FATAL_ERROR
            "${_oiio_library} is not linked to the profile OpenJPEG dylib:\n${_dependencies}"
    )
endif()
if(NOT EXISTS "${PREFIX}/lib/libopenjp2.7.dylib")
    message(
        FATAL_ERROR "OpenImageIO needs libopenjp2.7.dylib, but it is missing from ${PREFIX}/lib"
    )
endif()

execute_process(
    COMMAND otool -l "${_oiio_library}" RESULT_VARIABLE _result OUTPUT_VARIABLE _load_commands
    ERROR_VARIABLE _error
)
if(NOT _result EQUAL 0)
    message(FATAL_ERROR "otool failed for ${_oiio_library}: ${_error}")
endif()
string(FIND "${_load_commands}" "${PREFIX}/lib" _rpath_position)
if(_rpath_position EQUAL -1)
    message(FATAL_ERROR "${_oiio_library} has no install rpath to ${PREFIX}/lib")
endif()

message(STATUS "OpenImageIO resolves OpenJPEG from ${PREFIX}/lib")
