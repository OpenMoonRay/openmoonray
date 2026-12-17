#!/usr/bin/env bash
# B033: see building/MAINTAINERS.md#b033 (Rocky packages and compiler activation).
set -euo pipefail

if [[ "$(id -u)" != 0 ]]; then
    echo "ERROR: Run this script as root: sudo bash $0" >&2
    exit 1
fi

dnf install -y epel-release
dnf config-manager --enable crb
dnf install -y --allowerasing \
    gcc-toolset-14-gcc gcc-toolset-14-gcc-c++ gcc-toolset-14-binutils gcc-toolset-14-libatomic-devel \
    git git-lfs make patch perl perl-core perl-IPC-Cmd bison flex wget curl unzip tar xz \
    cmake autoconf automake libtool pkgconf-pkg-config \
    libuuid-devel libglvnd-devel libX11-devel libXext-devel mesa-libGL-devel \
    libXrandr-devel libXinerama-devel libXcursor-devel libXi-devel \
    zlib-devel bzip2-devel xz-devel libffi-devel sqlite-devel readline-devel expat-devel \
    openssl-devel ca-certificates
