#!/usr/bin/env bash
# B039: see building/MAINTAINERS.md#b039 (Houdini-hosted plugin and render checks).
# Usage: smoke-test-houdini.sh <installed moonray dir> <output dir> <mode>...
#        smoke-test-houdini.sh --check-license
set -eo pipefail

license_only=false
if [[ $# -eq 1 && "$1" == --check-license ]]; then
    license_only=true
fi
if [[ -z "${HOUDINI_INSTALL_DIR:-}" || ( "$license_only" == false && $# -lt 3 ) ]]; then
    echo "Usage: HOUDINI_INSTALL_DIR=<dir> $0 <installed moonray dir> <output dir> <mode>..." >&2
    echo "       HOUDINI_INSTALL_DIR=<dir> $0 --check-license" >&2
    exit 1
fi

HOUDINI_INSTALL_DIR="$(cd "$HOUDINI_INSTALL_DIR" && pwd -P)"
export HOUDINI_INSTALL_DIR
case "$(uname -s)" in
    Darwin) setup_platform=macOS ;;
    Linux)
        setup_platform=Rocky9
        if [[ ! -f "${HOUDINI_INSTALL_DIR}/houdini_setup" ]]; then
            echo "ERROR: Houdini setup not found: ${HOUDINI_INSTALL_DIR}/houdini_setup" >&2
            exit 1
        fi
        ;;
    *) echo "ERROR: Houdini smoke tests support macOS and Linux only." >&2; exit 1 ;;
esac

if [[ -f "${HOUDINI_INSTALL_DIR}/houdini_setup" ]]; then
    pushd "$HOUDINI_INSTALL_DIR" >/dev/null
    source ./houdini_setup
    popd >/dev/null
fi
if [[ "$setup_platform" == macOS ]]; then
    export HFS="${HOUDINI_INSTALL_DIR}/Frameworks/Houdini.framework/Versions/Current/Resources"
else
    export HFS="$HOUDINI_INSTALL_DIR"
fi
hython="${HFS}/bin/hython"
if [[ ! -x "$hython" ]]; then
    echo "ERROR: Houdini interpreter not found: $hython" >&2
    exit 1
fi
export PATH="${HFS}/bin:${PATH}"
if [[ "$license_only" == true ]]; then
    exec "$hython" -c 'import hou; print("Houdini:", hou.applicationVersionString(), flush=True); print("License:", hou.licenseCategory(), flush=True); print("MOONRAY_HOUDINI_LICENSE_AVAILABLE", flush=True)'
fi

install="$(cd "$1" && pwd -P)"
mkdir -p "$2"
out="$(cd "$2" && pwd -P)"
shift 2
source_dir="$(cd "$(dirname "$0")/../.." && pwd -P)"
export MOONRAY_INSTALL_DIR="$install"
source "$install/scripts/${setup_platform}/setupHoudini.sh"
export PATH="${HFS}/bin:${PATH}"
export USDIMAGINGGL_ENGINE_ENABLE_SCENE_INDEX=1

failed=0
for mode in "$@"; do
    case "$mode" in
        scalar|vectorized|auto|xpu) ;;
        *) echo "ERROR: Unknown execution mode: $mode" >&2; exit 1 ;;
    esac
done
for mode in "$@"; do
    rm -f "${out}/hdMoonray-houdini-${mode}.png"
done
for mode in "$@"; do
    image="${out}/hdMoonray-houdini-${mode}.png"
    diagnostics_args=()
    if [[ -n "${HOUDINI_LOADER_DIAGNOSTICS_DIR:-}" ]]; then
        diagnostics_args=(--loader-diagnostics-dir "${HOUDINI_LOADER_DIAGNOSTICS_DIR}/${mode}")
    fi
    echo "=== Houdini hdMoonray $mode"
    if env HDMOONRAY_EXEC_MODE="$mode" \
        "$hython" "$source_dir/building/scripts/smoke-test-houdini.py" \
        "$source_dir/testdata/sphere.usd" "$image" "${diagnostics_args[@]}" && [[ -s "$image" ]]; then
        echo "OK   Houdini hdMoonray $mode"
    else
        echo "FAIL Houdini hdMoonray $mode" >&2
        failed=1
    fi
done
exit "$failed"
