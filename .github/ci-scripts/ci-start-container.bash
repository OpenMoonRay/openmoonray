#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the MoonRay Project.

# Pulls the aswf/ci-moonray image and starts it as a long-lived background
# container, with the workspace's parent directory (covering the checkout,
# build, and install directories, all siblings of each other) and a host
# ccache directory bind-mounted in at identical paths. Every later step
# execs into this container via ci-exec.bash instead of relying on a
# job-level `container:` directive, so a host-level disk cleanup step can
# run first (see ci-free-disk-space-host.bash) -- something a `container:`
# job can't do, since GitHub pulls that image automatically before any of
# our own steps run.
#
# Expects ASWF_VERSION to be set (the aswf/ci-moonray image tag). Exports
# BUILD_DIR, INSTALL_DIR, RENDER_OUTPUT_DIR, CI_CONTAINER_NAME, and
# HOST_CCACHE_DIR to $GITHUB_ENV for later steps. Runs on the bare host
# runner, not inside the container.
set -ex

: "${ASWF_VERSION:?ASWF_VERSION must be set}"
: "${GITHUB_WORKSPACE:?GITHUB_WORKSPACE must be set}"
: "${GITHUB_ENV:?GITHUB_ENV must be set}"

PARENT_DIR="$(cd "$GITHUB_WORKSPACE/.." && pwd)"
BUILD_DIR="$PARENT_DIR/build"
INSTALL_DIR="$PARENT_DIR/installs/openmoonray"
RENDER_OUTPUT_DIR="$PARENT_DIR/render-output"
HOST_CCACHE_DIR="$RUNNER_TEMP/ccache"
CI_CONTAINER_NAME="moonray-build"

mkdir -p "$RENDER_OUTPUT_DIR" "$HOST_CCACHE_DIR"

{
  echo "BUILD_DIR=$BUILD_DIR"
  echo "INSTALL_DIR=$INSTALL_DIR"
  echo "RENDER_OUTPUT_DIR=$RENDER_OUTPUT_DIR"
  echo "HOST_CCACHE_DIR=$HOST_CCACHE_DIR"
  echo "CI_CONTAINER_NAME=$CI_CONTAINER_NAME"
} >> "$GITHUB_ENV"

docker pull "aswf/ci-moonray:${ASWF_VERSION}"

docker run -d \
  --name "$CI_CONTAINER_NAME" \
  -v "$PARENT_DIR:$PARENT_DIR" \
  -v "$HOST_CCACHE_DIR:/opt/ccache" \
  -w "$GITHUB_WORKSPACE" \
  -e CONAN_HOME \
  -e CCACHE_DIR \
  -e ASAN_OPTIONS \
  -e UBSAN_OPTIONS \
  "aswf/ci-moonray:${ASWF_VERSION}" \
  sleep infinity
