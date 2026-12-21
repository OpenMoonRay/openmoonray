#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the MoonRay Project.

# Basic smoke test: render a scene with moonray directly (scalar + vector
# exec modes), to verify the core renderer is functional without GPU
# hardware. Expects INSTALL_DIR and RENDER_OUTPUT_DIR to be set. Output
# goes to RENDER_OUTPUT_DIR rather than /tmp because, under the bare-runner
# + manual-docker setup, only the bind-mounted workspace/build/install
# tree (which RENDER_OUTPUT_DIR lives alongside) is visible to both the
# container and the host-side artifact-upload step; the container's own
# /tmp is not. Runs inside the build container (see ci-exec.bash).
set -ex

: "${INSTALL_DIR:?INSTALL_DIR must be set}"
: "${RENDER_OUTPUT_DIR:?RENDER_OUTPUT_DIR must be set}"

source "$INSTALL_DIR/scripts/setup.sh"
moonray -exec_mode scalar -auto_affinity off -in testdata/rectangle.rdla -out "$RENDER_OUTPUT_DIR/rectangle.jpg"
moonray -exec_mode vector -auto_affinity off -in testdata/rectangle.rdla -out "$RENDER_OUTPUT_DIR/rectangle.jpg"
