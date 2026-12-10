# Copyright 2023-2024 DreamWorks Animation LLC
# SPDX-License-Identifier: Apache-2.0

# Empty when there is no dependency context; setup.sh then requires DEPS_PREFIX
# B024: see building/MAINTAINERS.md#b024.
configure_file(setup.sh.in ${CMAKE_CURRENT_BINARY_DIR}/setup.sh @ONLY)
install(FILES ${CMAKE_CURRENT_BINARY_DIR}/setup.sh
    DESTINATION scripts)

# Generate the shader descriptions the Hydra plugin needs, so that sourcing setup.sh
# never has to write into the install. setup.sh still generates them if this fails.
# B025: see building/MAINTAINERS.md#b025.
install(CODE "
    set(_install_root \"\$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}\")
    execute_process(
        COMMAND ${CMAKE_COMMAND} -E env RDL2_DSO_PATH=\${_install_root}/rdl2dso
                \${_install_root}/bin/rdl2_json_exporter --out \${_install_root}/shader_json/ --sparse
        RESULT_VARIABLE _exporter_result)
    if(NOT _exporter_result EQUAL 0)
        message(WARNING \"rdl2_json_exporter failed; setup.sh will generate shader_json on first use\")
    endif()
")

configure_file(macOS/setupHoudini.sh.in ${CMAKE_CURRENT_BINARY_DIR}/macOS/setupHoudini.sh @ONLY)
install(FILES ${CMAKE_CURRENT_BINARY_DIR}/macOS/setupHoudini.sh
    DESTINATION scripts/macOS)

configure_file(Rocky9/setupHoudini.sh.in ${CMAKE_CURRENT_BINARY_DIR}/Rocky9/setupHoudini.sh @ONLY)
install(FILES ${CMAKE_CURRENT_BINARY_DIR}/Rocky9/setupHoudini.sh
    DESTINATION scripts/Rocky9)
