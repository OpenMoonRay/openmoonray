#!/usr/bin/env bash
# B002: see building/MAINTAINERS.md#b002 (SDK layout, library and version probe).
# B007: see building/MAINTAINERS.md#b007 (minimum USD version).
set -uo pipefail

failures=0

echo "Houdini macOS SDK probe"
echo "Host: $(sw_vers -productVersion 2>/dev/null || uname -a)"
echo "Architecture: $(uname -m)"
echo "HFS: ${HFS:-<unset>}"

if [[ -n "${HOUDINI_INSTALL_DIR:-}" ]]; then
    install_dir="${HOUDINI_INSTALL_DIR}"
else
    candidate_count=0
    candidates=""
    for candidate in /Applications/Houdini/Houdini21.0*; do
        if [[ -d "${candidate}" ]]; then
            candidate_count=$((candidate_count + 1))
            candidates="${candidates}${candidates:+$'\n'}${candidate}"
            install_dir="${candidate}"
        fi
    done
    if [[ "${candidate_count}" -ne 1 ]]; then
        echo "::error::Expected exactly one Houdini 21.0 install under /Applications/Houdini; found ${candidate_count}."
        if [[ -n "${candidates}" ]]; then
            printf '  %s\n' "${candidates}"
        fi
        echo "Set HOUDINI_INSTALL_DIR to the install directory to select it explicitly."
        exit 1
    fi
fi

if [[ ! -d "${install_dir}" ]]; then
    echo "::error::Houdini install directory does not exist: ${install_dir}"
    exit 1
fi
install_dir="$(cd "${install_dir}" && pwd -P)"

echo "Install: ${install_dir}"
echo "Install name: $(basename "${install_dir}")"

houdini_framework="${install_dir}/Frameworks/Houdini.framework"
houdini_resources="${houdini_framework}/Versions/Current/Resources"
python_framework="${install_dir}/Frameworks/Python.framework"

for path in "${houdini_resources}/houdini" "${houdini_framework}/Libraries" "${python_framework}"; do
    if [[ -e "${path}" ]]; then
        echo "Found: ${path}"
    else
        echo "Missing: ${path}"
    fi
done

echo "USD headers:"
header_count=0
while IFS= read -r usd_header; do
    [[ -n "${usd_header}" ]] || continue
    header_count=$((header_count + 1))
    sdk_include="${usd_header%/pxr/pxr.h}"
    echo "  ${usd_header}"
    grep -E '^[[:space:]]*#define[[:space:]]+PXR_(MAJOR|MINOR|PATCH)_VERSION' "${usd_header}" || true
done < <(find -L "${houdini_resources}/toolkit" -type f -path '*/pxr/pxr.h' -print 2>/dev/null | sort -u)
if [[ "${header_count}" -eq 0 ]]; then
    echo "  none found"
    failures=1
fi

echo "USD CMake configs:"
config_count=0
while IFS= read -r config; do
    [[ -n "${config}" ]] || continue
    config_count=$((config_count + 1))
    echo "  ${config}"
done < <(find -L "${houdini_resources}/toolkit" -type f \( -iname 'pxrConfig.cmake' -o -iname 'PXRConfig.cmake' \) -print 2>/dev/null | sort -u)
if [[ "${config_count}" -eq 0 ]]; then
    echo "  none found"
fi

usd_library_count=0
usd_library=""
echo "Core USD libraries:"
while IFS= read -r library; do
    [[ -n "${library}" ]] || continue
    usd_library_count=$((usd_library_count + 1))
    if [[ "${usd_library_count}" -eq 1 ]]; then
        usd_library="${library}"
    fi
    if [[ "${library##*/}" == "libpxr_usd.dylib" ]]; then
        usd_library="${library}"
    fi
    echo "  ${library}"
done < <(find -L "${houdini_framework}/Libraries" -maxdepth 1 -type f \( -name 'libpxr_usd.dylib' -o -name 'libpxr_hd.dylib' -o -name 'libpxr_usdImaging.dylib' -o -name 'libHoudiniUSD.dylib' -o -name 'libgusd.dylib' \) -print 2>/dev/null | sort -u)
if [[ "${usd_library_count}" -eq 0 ]]; then
    echo "  none found"
    failures=1
fi

echo "Boost.Python libraries:"
boost_python_library_count=0
while IFS= read -r library; do
    [[ -n "${library}" ]] || continue
    boost_python_library_count=$((boost_python_library_count + 1))
    echo "  ${library}"
done < <(find -L "${houdini_framework}/Libraries" -maxdepth 1 -type f -iname '*boost_python*.dylib' -print 2>/dev/null | sort -u)
if [[ "${boost_python_library_count}" -eq 0 ]]; then
    echo "  none found"
fi

if [[ -n "${sdk_include:-}" ]]; then
    echo "USD include directory: ${sdk_include}"
else
    echo "USD include directory: not found"
fi

echo "Houdini Python headers/libraries:"
python_details=0
while IFS= read -r python_path; do
    [[ -n "${python_path}" ]] || continue
    python_details=$((python_details + 1))
    echo "  ${python_path}"
done < <(find -L "${python_framework}" -maxdepth 6 -type f \( -name 'Python.h' -o -name 'libpython*.dylib' \) -print 2>/dev/null | sort -u)
if [[ "${python_details}" -eq 0 ]]; then
    echo "  not found"
fi

hython=""
for candidate in \
    "${install_dir}/bin/hython" \
    "${houdini_resources}/bin/hython" \
    "${houdini_resources}/houdini/bin/hython"; do
    if [[ -x "${candidate}" ]]; then
        hython="${candidate}"
        break
    fi
done

if [[ -n "${hython}" ]]; then
    echo "hython: ${hython}"
    query_houdini() {
        cd "${install_dir}" || return 1
        if [[ -f "${install_dir}/houdini_setup" ]]; then
            source "${install_dir}/houdini_setup"
        fi
        "${hython}" -c 'import hou, pxr, sys; from pxr import Usd; version = Usd.GetVersion(); print("Houdini:", hou.applicationVersionString()); print("HFS:", hou.expandString("$HFS")); print("Python:", sys.version.split()[0]); print("USD:", ".".join(map(str, version))); print("pxr Python package:", list(pxr.__path__)); assert version >= (0, 25, 5), "USD 0.25.5 or newer is required by hdMoonray"'
    }
    if ! query_houdini; then
        echo "::error::Could not query Houdini, Python, and USD versions using hython."
        failures=1
    fi
else
    echo "hython: not found in expected install locations"
    failures=1
fi

for tool in file otool; do
    if ! command -v "${tool}" >/dev/null 2>&1; then
        echo "::error::Required inspection tool not found: ${tool}"
        failures=1
    fi
done

if [[ "${usd_library_count}" -gt 0 ]] && command -v file >/dev/null 2>&1; then
    echo "USD library architecture:"
    file "${usd_library}"
    if command -v otool >/dev/null 2>&1; then
        echo "Core USD library dependencies:"
        otool -L "${houdini_framework}/Libraries/libpxr_usd.dylib" 2>/dev/null | sed -n '1,20p'
    fi
fi

exit "${failures}"
