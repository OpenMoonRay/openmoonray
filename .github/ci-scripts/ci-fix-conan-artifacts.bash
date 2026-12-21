#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the MoonRay Project.

# Workaround: img-stale-conan-paths — some cmake files deployed into
# /usr/local (including pxrConfig.cmake itself) retain stale absolute
# /opt/conan_home/... paths from the image build environment. Rewrite them
# to /usr/local, where the packages actually live at runtime. Runs inside
# the build container (see ci-exec.bash).
set -e

affected=$(grep -rl '/opt/conan_home/' /usr/local --include='*.cmake' 2>/dev/null || true)
if [ -n "$affected" ]; then
  count=$(echo "$affected" | wc -l)
  echo "Found $count cmake file(s) with stale Conan paths"
  echo "$affected" | while IFS= read -r f; do
    sed -i -E 's|/opt/conan_home/[a-zA-Z0-9/_.-]+|/usr/local|g' "$f"
  done
  echo "Done"
else
  echo "no stale paths found"
fi
