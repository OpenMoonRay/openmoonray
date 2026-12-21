#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the MoonRay Project.

# Runs the unit test suite for one CI variant. Expects BUILD_DIR to be set.
# Runs inside the build container (see ci-exec.bash).
set -ex

: "${BUILD_DIR:?BUILD_DIR must be set}"

ctest -L unit \
      -E scenerdl2_common_grid_util_tests \
      --test-dir "$BUILD_DIR" \
      --output-on-failure \
      --no-compress-output \
      --timeout 1500 \
      -j"$(nproc)"
