#!/usr/bin/env bash
# B040: see building/MAINTAINERS.md#b040 (license-free Linux SDK inspection).
# Usage: HOUDINI_INSTALL_DIR=/opt/hfs21.0.762 bash probe-houdini-linux.sh
set -eo pipefail

if [[ -z "${HOUDINI_INSTALL_DIR:-}" || ! -d "$HOUDINI_INSTALL_DIR" ]]; then
    echo "ERROR: Set HOUDINI_INSTALL_DIR to an installed Houdini 21 SDK." >&2
    exit 1
fi
install="$(cd "$HOUDINI_INSTALL_DIR" && pwd -P)"
for tool in readelf file find grep; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        echo "ERROR: Required inspection tool not found: $tool" >&2
        exit 1
    fi
done

echo "Houdini Linux SDK probe (no Houdini executables or license checkout)"
echo "Install: $install"
echo "Host: $(uname -sm)"
if [[ -f /etc/os-release ]]; then
    cat /etc/os-release
fi
for compiler in /usr/bin/g++ /opt/rh/gcc-toolset-14/root/usr/bin/g++; do
    if [[ -x "$compiler" ]]; then
        "$compiler" --version
    fi
done

failed=0
require_file() {
    if [[ ! -f "$1" ]]; then
        echo "ERROR: Missing SDK file: $1" >&2
        failed=1
    fi
}

echo "Houdini and USD header versions:"
for header in toolkit/include/UT/UT_Version.h toolkit/include/pxr/pxr.h; do
    require_file "$install/$header"
    if [[ -f "$install/$header" ]]; then
        grep -E '^#define[[:space:]]+(UT_(MAJOR|MINOR|BUILD|VERSION)|PXR_(MAJOR|MINOR|PATCH)_VERSION)' \
            "$install/$header" || {
            echo "ERROR: No recognized version macros in $header" >&2
            failed=1
        }
    fi
done
require_file "$install/houdini_setup"
require_file "$install/bin/hython"

echo "CMake package metadata:"
find "$install/toolkit" -maxdepth 6 -type f \
    \( -iname '*config.cmake' -o -iname '*configversion.cmake' \) -print

echo "Python development files and configuration:"
find "$install" -maxdepth 7 \
    \( -name Python.h -o -name pyconfig.h -o -name patchlevel.h \
       -o -name 'libpython*.so*' -o -name '_sysconfigdata*.py' \
       -o -name 'python*config*' \) -print

echo "Compiler and C++ ABI metadata (inspection only):"
for directory in "$install/toolkit/cmake" "$install/toolkit/include/UT"; do
    if [[ -d "$directory" ]]; then
        grep -R -n -E 'GLIBCXX_USE_CXX11_ABI|GCC_VERSION|CMAKE_CXX_COMPILER_VERSION|gcc[0-9]+|g\\+\\+' \
            "$directory" || {
            status=$?
            if [[ "$status" -ne 1 ]]; then
                echo "ERROR: Could not inspect compiler metadata in $directory" >&2
                exit "$status"
            fi
        }
    fi
done
if [[ -f "$install/toolkit/bin/hcustom" ]]; then
    grep -n -E 'gcc|g\\+\\+|CXX|ABI|std=' "$install/toolkit/bin/hcustom" || {
        status=$?
        if [[ "$status" -ne 1 ]]; then
            exit "$status"
        fi
    }
fi

echo "USD libraries and ELF dependencies:"
for name in ar ndr sdr usd hd usdImaging; do
    library="$install/dsolib/libpxr_${name}.so"
    require_file "$library"
    if [[ -f "$library" ]]; then
        file -L "$library"
        readelf -d "$library" | grep -E 'NEEDED|SONAME|RPATH|RUNPATH'
    fi
done

echo "Bundled ABI-sensitive libraries:"
find "$install/dsolib" -maxdepth 1 \
    \( -name '*tbb*.so*' -o -name '*boost_python*.so*' \
       -o -name 'libstdc++*.so*' -o -name 'libpython*.so*' \) -print

echo "USD compiler comment section (not an authoritative SDK compiler requirement):"
if [[ -f "$install/dsolib/libpxr_usd.so" ]]; then
    readelf -p .comment "$install/dsolib/libpxr_usd.so"
fi
exit "$failed"
