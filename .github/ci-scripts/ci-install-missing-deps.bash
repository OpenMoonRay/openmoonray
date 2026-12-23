#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the MoonRay Project.

# Workaround: img-missing-system-libs — a handful of system libs used by
# MoonRay aren't included in the ci-moonray image and must be installed
# here. Runs inside the build container (see ci-exec.bash).
set -ex

dnf install -y epel-release 2>/dev/null || true
# --disablerepo=cuda: none of these packages come from the image's
# pre-enabled 'cuda' yum repo, so skipping its metadata refresh avoids
# spurious failures during upstream repo outages.
dnf install -y --disablerepo=cuda \
  cppunit-devel \
  libglvnd-devel \
  blosc-devel \
  libtiff-devel \
  giflib-devel \
  freetype-devel \
  ccache

# Drop the downloaded-package cache; we never reinstall from it within this
# job, so it's pure disk overhead past this point.
dnf clean all
