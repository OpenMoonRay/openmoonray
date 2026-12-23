#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the MoonRay Project.

# Most Conan-deployed packages are found automatically via
# CMAKE_PREFIX_PATH. A few land at non-standard paths, so locate them
# explicitly and print *_DIR/*_ROOT assignments so the caller (a host-side
# step in build-moonray.yml) can append them to $GITHUB_ENV. Runs inside
# the build container (see ci-exec.bash).
#
# Only the KEY=VALUE lines go to stdout; everything else goes to stderr so
# a caller capturing stdout for $GITHUB_ENV doesn't pick up noise.
set -e

find_cmake_dir() {
  local name=$1; shift
  local result
  result=$(find /usr/local -name "${name}Config.cmake" -o -name "${name,,}-config.cmake" 2>/dev/null | head -1)
  if [ -n "$result" ]; then
    dirname "$result"
  else
    find / -maxdepth 8 -name "${name}Config.cmake" 2>/dev/null | head -1 | xargs -r dirname
  fi
}

OIDN_DIR=$(find_cmake_dir OpenImageDenoise)
EMBREE_DIR=$(find_cmake_dir embree)

{
  echo "=== CMake config locations ==="
  echo "  OpenImageDenoise: ${OIDN_DIR:-NOT FOUND}"
  echo "  embree:           ${EMBREE_DIR:-NOT FOUND}"
  echo "  ispc:             /usr/local/bin/ispc (provided by image)"
} >&2

echo "ASWF_CMAKE_PREFIX_PATH=/usr/local;/usr/local/x86_64"
echo "JsonCpp_ROOT=/usr/local"
echo "Log4cplus_ROOT=/usr/local"
echo "LIBMICROHTTPD_ROOT=/usr/local"
echo "Random123_ROOT=/usr/local"
echo "LUA_DIR=/usr/local"
echo "ISPC=/usr/local/bin/ispc"
[ -n "$OIDN_DIR" ]   && echo "OpenImageDenoise_DIR=${OIDN_DIR}"
[ -n "$EMBREE_DIR" ] && echo "embree_DIR=${EMBREE_DIR}"
true
