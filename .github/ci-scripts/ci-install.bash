#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the MoonRay Project.

# Installs the build for one CI variant. Expects BUILD_DIR to be set. Runs
# inside the build container (see ci-exec.bash).
set -ex

: "${BUILD_DIR:?BUILD_DIR must be set}"

cmake --install "$BUILD_DIR"
