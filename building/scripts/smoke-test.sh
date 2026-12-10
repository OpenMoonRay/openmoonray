#!/usr/bin/env bash
# B028: see building/MAINTAINERS.md#b028 (render modes, headless USD, image checks).
# Renders the test scenes with an installed MoonRay: moonray on an .rdla scene and
# hdMoonray (through usdrecord) on a USD scene, once per execution mode.
# Usage: smoke-test.sh <installed moonray dir> <output dir> <mode>...
#   modes: scalar vectorized xpu auto
# Writes <output dir>/<renderer>-<mode>.png. Keeps going after a failure and exits
# non-zero if any render failed or produced no image.
set -u
install=$1; out=$2; shift 2
modes=("$@")
source_dir=$(cd "$(dirname "$0")/../.." && pwd)

source "$install/scripts/setup.sh" || exit 1
echo "usdrecord: $(command -v usdrecord) ($(head -n1 "$(command -v usdrecord)" 2>/dev/null))"
echo "python3:   $(command -v python3)"
echo "PYTHONPATH=$PYTHONPATH"
mkdir -p "$out"
failed=0

# Runs a command, then checks that it wrote the expected image.
render() {
  local label=$1 image=$2; shift 2
  echo "=== $label"
  rm -f "$image"
  if "$@" && [ -s "$image" ]; then
    echo "OK   $label"
  else
    echo "FAIL $label"; failed=1
  fi
}

for mode in "${modes[@]}"; do
  render "moonray $mode" "$out/moonray-$mode.png" \
    moonray -exec_mode "$mode" -auto_affinity off \
      -in "$source_dir/testdata/rectangle.rdla" -out "$out/moonray-$mode.png"

  render "hdMoonray $mode" "$out/hdMoonray-$mode.png" \
    env HDMOONRAY_EXEC_MODE="$mode" USDIMAGINGGL_ENGINE_ENABLE_SCENE_INDEX=1 \
      usdrecord -r Moonray --disableGpu --disableCameraLight -c medium \
        "$source_dir/testdata/sphere.usd" "$out/hdMoonray-$mode.png"
done

exit $failed
