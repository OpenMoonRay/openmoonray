# Usage: cmake -DSOURCE_DIR=<tree> -DPATCH_FILE=<file> -P apply_patch.cmake
# Applies a -p1 patch. Succeeds if it is already applied; fails if it applies neither way.
# B012: see building/MAINTAINERS.md#b012.

execute_process(
    COMMAND patch -p1 -R --dry-run -i ${PATCH_FILE} WORKING_DIRECTORY ${SOURCE_DIR}
    RESULT_VARIABLE already_applied OUTPUT_QUIET ERROR_QUIET
)
if(already_applied EQUAL 0)
    message(STATUS "${PATCH_FILE} is already applied")
    return()
endif()

execute_process(
    COMMAND patch -p1 -i ${PATCH_FILE} WORKING_DIRECTORY ${SOURCE_DIR} RESULT_VARIABLE result
)
if(NOT result EQUAL 0)
    message(FATAL_ERROR "${PATCH_FILE} does not apply to ${SOURCE_DIR}")
endif()
