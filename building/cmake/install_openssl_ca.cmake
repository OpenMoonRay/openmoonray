# Keep OPENSSLDIR private while following the host's maintained CA bundle.

if(NOT IS_ABSOLUTE "${PREFIX}" OR NOT IS_DIRECTORY "${PREFIX}")
    message(FATAL_ERROR "Expected an existing absolute OpenSSL installation prefix: ${PREFIX}")
endif()
if(NOT IS_ABSOLUTE "${CA_BUNDLE}" OR NOT EXISTS "${CA_BUNDLE}" OR IS_DIRECTORY "${CA_BUNDLE}")
    message(
        FATAL_ERROR "System CA bundle not found: ${CA_BUNDLE}. Restore the host's CA certificates "
                    "(ca-certificates on Rocky Linux) and retry the build."
    )
endif()
file(SIZE "${CA_BUNDLE}" bundle_size)
if(bundle_size EQUAL 0)
    message(FATAL_ERROR "System CA bundle is empty: ${CA_BUNDLE}")
endif()

file(CREATE_LINK "${CA_BUNDLE}" "${PREFIX}/cert.pem" SYMBOLIC RESULT link_result)
if(NOT link_result STREQUAL "0")
    message(FATAL_ERROR "Could not link the system CA bundle: ${link_result}")
endif()
