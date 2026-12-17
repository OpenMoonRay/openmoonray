# Usage: cmake -DPREFIX=<dir> -DNAME=<recipe> -DARTIFACTS="glob;glob" -P verify_artifacts.cmake
# B011: see building/MAINTAINERS.md#b011 (install success must include expected files).

foreach(pattern IN LISTS ARTIFACTS)
    file(GLOB found "${PREFIX}/${pattern}")
    if(NOT found)
        message(
            FATAL_ERROR
                "Recipe '${NAME}' installed successfully but expected artifact is missing: ${PREFIX}/${pattern}"
        )
    endif()
endforeach()
message(STATUS "Recipe '${NAME}': all expected artifacts present")
