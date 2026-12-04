#!/usr/bin/env bash
# B029: see building/MAINTAINERS.md#b029 (test README commands, not a parallel recipe).
# B033: see building/MAINTAINERS.md#b033 (Rocky packages and compiler activation).
# Follows building/Rocky9/README.md on a pristine Rocky 9 container. CI runs it as:
#   podman run --rm -v <checkout>:/src -v <work dir>:/work rockylinux:9 \
#       bash /src/building/scripts/ci-container-build.sh <vfx2026|vfx2025>
set -euo pipefail

year=${1:?usage: ci-container-build.sh <vfx2026|vfx2025>}
src=/src
export MOONRAY_WORK_ROOT=/work

# The same prerequisite installer used by community users; the container is root.
bash "$src/building/scripts/install-rocky9-prerequisites.sh"
if [ "$year" = vfx2026 ]; then source /opt/rh/gcc-toolset-14/enable; fi

# Configure and build the selected profile.
cd "$src/building"
cmake --preset "rocky9-$year" -B "$MOONRAY_WORK_ROOT/build/rocky9-$year" -DMOONRAY_WORK_ROOT="$MOONRAY_WORK_ROOT"
cmake --build "$MOONRAY_WORK_ROOT/build/rocky9-$year" --target moonray

bash "$src/building/scripts/validate-regular-profile.sh" \
    "rocky9-$year"
