#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the MoonRay Project.

# Smoke test: render a scene via USD hydra (usdrecord -r Moonray), to
# verify hdMoonray is functional without GPU hardware. Expects INSTALL_DIR
# and RENDER_OUTPUT_DIR to be set. See ci-smoke-test-cpu.bash for why
# output goes to RENDER_OUTPUT_DIR instead of /tmp. Runs inside the build
# container (see ci-exec.bash).
set -ex

: "${INSTALL_DIR:?INSTALL_DIR must be set}"
: "${RENDER_OUTPUT_DIR:?RENDER_OUTPUT_DIR must be set}"

source "$INSTALL_DIR/scripts/setup.sh"
env USDIMAGINGGL_ENGINE_ENABLE_SCENE_INDEX=1 \
  usdrecord -r Moonray --disableGpu --disableCameraLight -c medium \
    testdata/sphere.usd "$RENDER_OUTPUT_DIR/sphere.png"
