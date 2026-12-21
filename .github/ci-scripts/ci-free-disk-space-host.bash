#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the MoonRay Project.

# Workaround: img-host-runner-disk-budget — GitHub-hosted ubuntu-latest
# runners only guarantee ~14GB free disk, most of which is already
# consumed by large preinstalled toolchains this project never uses
# (.NET, Android SDK, Haskell, Swift, etc). The aswf/ci-moonray:2026
# image alone is >11GB decompressed, so pulling it without first
# reclaiming this space can exhaust the runner's disk before our own
# steps ever run. Runs on the bare host runner, before the build image is
# pulled — this is the same pattern aswf-docker's own CI and
# OpenImageIO's CI use for the identical problem.
#
# Safe to remove (or trim) once a future aswf/ci-moonray image bump
# reduces decompressed image size enough that this reclaiming is no
# longer needed, or once GitHub raises the standard runner's disk budget.
set -ex

echo "=== Disk usage before cleanup ==="
df -h /

# Each removal is independent and best-effort: these paths vary across
# runner image versions, and a missing path here should never fail the job.
sudo rm -rf /usr/share/dotnet || true
sudo rm -rf /usr/local/lib/android || true
sudo rm -rf /opt/ghc || true
sudo rm -rf /usr/local/.ghcup || true
sudo rm -rf /usr/local/share/boost || true
sudo rm -rf /usr/share/swift || true
sudo rm -rf /opt/hostedtoolcache/CodeQL || true
sudo rm -rf "${AGENT_TOOLSDIRECTORY:-/opt/hostedtoolcache}"/* || true

# Reclaim space from any images/layers Docker ships preinstalled; nothing
# we need has been pulled yet at this point in the job.
docker image prune -af || true

echo "=== Disk usage after cleanup ==="
df -h /
