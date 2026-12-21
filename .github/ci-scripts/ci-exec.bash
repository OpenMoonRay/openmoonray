#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the MoonRay Project.

# Runs one argument (a command, or path to another ci-scripts/*.bash file)
# inside the long-lived build container started by "Start build container"
# in build-moonray.yml, forwarding the env vars later steps rely on. Used
# so every per-step `run:` block in the workflow stays a simple one-liner
# instead of repeating this -e list everywhere.
set -e

: "${CI_CONTAINER_NAME:?CI_CONTAINER_NAME must be set}"
: "${GITHUB_WORKSPACE:?GITHUB_WORKSPACE must be set}"

exec docker exec \
  -w "$GITHUB_WORKSPACE" \
  -e CONAN_HOME \
  -e CCACHE_DIR \
  -e ASAN_OPTIONS \
  -e UBSAN_OPTIONS \
  -e CMAKE_PRESET \
  -e BUILD_DIR \
  -e INSTALL_DIR \
  -e RENDER_OUTPUT_DIR \
  -e ASWF_CMAKE_PREFIX_PATH \
  -e JsonCpp_ROOT \
  -e Log4cplus_ROOT \
  -e LIBMICROHTTPD_ROOT \
  -e Random123_ROOT \
  -e LUA_DIR \
  -e ISPC \
  -e OpenImageDenoise_DIR \
  -e embree_DIR \
  "$CI_CONTAINER_NAME" "$@"
