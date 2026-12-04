#!/usr/bin/env bash
# B009/B027/B028: see building/MAINTAINERS.md (context, leaks and render checks).
# Usage: validate-regular-profile.sh <profile> [--dependencies-only]
# Caller activates the compiler and sets MOONRAY_WORK_ROOT. Images go to <checkout>/renders.
set -eo pipefail

usage() {
    cat <<'EOF'
Usage: validate-regular-profile.sh <profile> [--dependencies-only]
       validate-regular-profile.sh --help

Validate an installed regular profile, for example:
  validate-regular-profile.sh rocky9-vfx2026
  validate-regular-profile.sh macos-vfx2026

Checks library dependencies, root-preset configuration, and smoke-test renders.
Render modes are selected automatically: scalar, vectorized, and auto, plus xpu
for macOS and Rocky -xpu profiles. GPU validation requires supported hardware;
it is not silently skipped.

  --dependencies-only  Check dependency libraries only, without validating MoonRay.
  --help               Show this help.

Use the same compiler environment and MOONRAY_WORK_ROOT as the build.
This script does not build MoonRay or run unit tests. Full validation replaces
the checkout's renders/ directory. Houdini profiles use separate validation.
For individual render modes, use smoke-test.sh.
EOF
}

profile=""
checks=full
while [ "$#" -gt 0 ]; do
    case "$1" in
        --help) usage; exit 0 ;;
        --dependencies-only) checks=dependencies ;;
        -*) echo "ERROR: Unknown option: $1 (see --help)" >&2; exit 1 ;;
        *)
            if [ -n "$profile" ]; then
                echo "ERROR: Unexpected argument: $1 (see --help)" >&2
                exit 1
            fi
            profile=$1
            ;;
    esac
    shift
done
if [ -z "$profile" ]; then
    echo "ERROR: Specify a profile (see --help)" >&2
    exit 1
fi
: "${MOONRAY_WORK_ROOT:?Set MOONRAY_WORK_ROOT to the superbuild work directory}"
if [[ ! "$profile" =~ ^[A-Za-z0-9][A-Za-z0-9_-]*$ || "$profile" == *-houdini* ]]; then
    echo "ERROR: Expected a safe regular profile name: $profile" >&2
    exit 1
fi
case "$profile" in
    rocky9-*) platform=rocky9 ;;
    macos-*) platform=macos ;;
    *) echo "ERROR: Expected a regular rocky9 or macos profile: $profile" >&2; exit 1 ;;
esac
modes=(scalar vectorized auto)
case "$profile" in
    macos-*|rocky9-*-xpu) modes+=(xpu) ;;
esac

source_dir=$(cd "$(dirname "$0")/../.." && pwd)
cd "$source_dir"
prefix="$MOONRAY_WORK_ROOT/install/$profile-deps"
application="$MOONRAY_WORK_ROOT/install/$profile-moonray-release"
prefixes=("$prefix")
if [ "$checks" = full ]; then prefixes+=("$application"); fi

echo "=== Check host library leaks: $profile"
bash building/scripts/check-leaks.sh "$platform" "${prefixes[@]}"
if [ "$checks" = dependencies ]; then exit 0; fi

echo "=== Check root preset: $profile-release"
cmake --preset "$profile-release" -B "$MOONRAY_WORK_ROOT/build/$profile-preset-check"
echo "=== Smoke test renders: $profile (${modes[*]})"
rm -rf -- renders
bash building/scripts/smoke-test.sh "$application" renders "${modes[@]}"
