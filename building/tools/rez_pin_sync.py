#!/usr/bin/env python3
"""Keep a profile in building/profiles/ in step with a variant of the studio's package.py.

Maintainer tool: it needs Rez, which standalone builds do not. It resolves the variant's
packages with rez-env, then compares each resolved version with the profile's pin.

    rez_pin_sync.py --variant 8 profiles/vfx2026.cmake            # report differences
    rez_pin_sync.py --variant 8 profiles/vfx2026.cmake --update   # fix them

--update rewrites only the version lines and downloads the new tarballs to compute their
SHA-256. To start a new profile, copy an existing one and run --update.

A pin that must differ from Rez says why in its comment, written as
    # override: Rez has <Rez version>; <reason>
It is accepted only while Rez still has that version, so a changed Rez package is noticed.
"""

# B031: see building/MAINTAINERS.md#b031 (version spelling, overrides, tarball hashes).
import argparse
import hashlib
import re
import runpy
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

PACKAGE_PY = Path(__file__).resolve().parents[2] / "package.py"

# A pin looks like: set(NAME   value)   # comment
PIN = re.compile(r"^set\((\w+)\s+([^\s)]+)")


def usd_tag(rez_version):
    """Rez calls OpenUSD v26.05 '0.26.5'."""
    _, year, patch = rez_version.split(".")[:3]
    return f"v{year}.{int(patch):02d}"


def major(rez_version):
    return rez_version.split(".")[0]


def upstream_version(rez_version):
    """Rez adds a studio build digit: 13.0.0.3 is upstream 13.0.0."""
    return ".".join(rez_version.split(".")[:3])


def underscored(version):
    return version.replace(".", "_")


# Rez package -> profile variable, or (variable, function) when the profile spells
# the version differently.
SYNCED = {
    "blosc": "BLOSC_VERSION",
    "boost": "BOOST_VERSION",
    "cppunit": "CPPUNIT_VERSION",
    "cpp_std": ("MOONRAY_CXX_STANDARD", major),
    "curl_no_ldap": "CURL_VERSION",
    "embree": "EMBREE_VERSION",
    "expat": "EXPAT_VERSION",
    "freetype": "FREETYPE_VERSION",
    "gcc": ("MOONRAY_MIN_GCC", major),
    "glfw": "GLFW_VERSION",
    "imath": "IMATH_VERSION",
    "ispc": "ISPC_VERSION",
    "jsoncpp": "JSONCPP_VERSION",
    "libjpeg_turbo": "JPEG_VERSION",
    "libmicrohttpd": "LIBMICROHTTPD_VERSION",
    "log4cplus": "LOG4CPLUS_VERSION",
    "lua": "LUA_VERSION",
    "openexr": "OPENEXR_VERSION",
    "openimagedenoise": "OIDN_VERSION",
    "openimageio": "OPENIMAGEIO_VERSION",
    "opencolorio": "OPENCOLORIO_VERSION",
    "opensubdiv": "OPENSUBDIV_VERSION",
    "openvdb": ("OPENVDB_VERSION", upstream_version),
    "png": "LIBPNG_VERSION",
    "python": "PYTHON_VERSION",
    "random123": "RANDOM123_VERSION",
    "tbb": "ONETBB_VERSION",
    "tiff": "LIBTIFF_VERSION",
    "usd_core": ("OPENUSD_GIT_TAG", usd_tag),
    "uuid": "LIBUUID_VERSION",
}

# For dependencies downloaded as a tarball: the download URL of each checksum variable.
# Keep these the same as the URLs in recipes/.
TARBALLS = {
    "BOOST_VERSION": lambda v: {
        "BOOST_SHA256": f"https://archives.boost.io/release/{v}/source/boost_{underscored(v)}.tar.gz"},
    "CPPUNIT_VERSION": lambda v: {
        "CPPUNIT_SHA256": f"https://dev-www.libreoffice.org/src/cppunit-{v}.tar.gz"},
    "CURL_VERSION": lambda v: {
        "CURL_SHA256": f"https://curl.se/download/curl-{v}.tar.gz"},
    "LIBMICROHTTPD_VERSION": lambda v: {
        "LIBMICROHTTPD_SHA256": f"https://ftp.gnu.org/gnu/libmicrohttpd/libmicrohttpd-{v}.tar.gz"},
    "LIBUUID_VERSION": lambda v: {
        "LIBUUID_SHA256": f"https://downloads.sourceforge.net/project/libuuid/libuuid-{v}.tar.gz"},
    "LOG4CPLUS_VERSION": lambda v: {
        "LOG4CPLUS_SHA256": f"https://github.com/log4cplus/log4cplus/releases/download/REL_{underscored(v)}/log4cplus-{v}.tar.xz"},
    "LUA_VERSION": lambda v: {
        "LUA_SHA256": f"https://www.lua.org/ftp/lua-{v}.tar.gz"},
    "PYTHON_VERSION": lambda v: {
        "PYTHON_SHA256": f"https://www.python.org/ftp/python/{v}/Python-{v}.tgz"},
    "ISPC_VERSION": lambda v: {
        "ISPC_SHA256_LINUX": f"https://github.com/ispc/ispc/releases/download/v{v}/ispc-v{v}-linux.tar.gz",
        "ISPC_SHA256_MACOS": f"https://github.com/ispc/ispc/releases/download/v{v}/ispc-v{v}-macOS.universal.tar.gz"},
}


def variant_request(package_py, variant):
    """The packages a build of this variant asks Rez for."""
    package = runpy.run_path(str(package_py))
    request = package["variants"][variant] + package["requires"] + package["private_build_requires"]
    return [r for r in request if not r.startswith(".")]


def resolve(request):
    """Resolve the request with Rez; returns {package: version} with build suffixes removed."""
    with tempfile.TemporaryDirectory() as tmp:
        context = Path(tmp) / "context.rxt"
        subprocess.run(["rez-env", "--no-local", "-o", str(context), *request], check=True)
        listing = subprocess.run(["rez-context", str(context), "--print-resolve"],
                                 check=True, capture_output=True, text=True).stdout
    resolved = {}
    for entry in listing.split():
        name, _, version = entry.partition("-")
        resolved[name] = re.split(r"\.(?:x|bld)(?:\.|$)", version)[0]
    return resolved


def sha256_of(url):
    print(f"  downloading {url}")
    digest = hashlib.sha256()
    with urllib.request.urlopen(url) as response:
        while chunk := response.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def set_value(lines, row, new_value):
    old_value = PIN.match(lines[row]).group(2)
    lines[row] = lines[row].replace(old_value, new_value, 1)


def sync(profile_path, resolved, update):
    """Compare (and with update, fix) the profile; returns True if any pin differed."""
    lines = profile_path.read_text().splitlines()
    rows = {m.group(1): row for row, line in enumerate(lines) if (m := PIN.match(line))}
    drifted = False
    for rez_name, target in SYNCED.items():
        variable, convert = target if isinstance(target, tuple) else (target, str)
        if rez_name not in resolved or variable not in rows:
            continue
        wanted = convert(resolved[rez_name])
        row = rows[variable]
        current = PIN.match(lines[row]).group(2)
        if current == wanted:
            continue
        override = re.search(r"override: Rez has ([^\s;,]+)", lines[row])
        if override and override.group(1) == resolved[rez_name]:
            print(f"ok       {variable} = {current} (Rez has {resolved[rez_name]}; override)")
            continue
        drifted = True
        print(f"DIFFERS  {variable} = {current} (Rez has {resolved[rez_name]})")
        if update:
            set_value(lines, row, wanted)
            lines[row] = re.sub(r"\s*# override:.*$", "", lines[row])
            for sha_variable, url in TARBALLS.get(variable, lambda v: {})(wanted).items():
                set_value(lines, rows[sha_variable], sha256_of(url))
    if update and drifted:
        profile_path.write_text("\n".join(lines) + "\n")
    return drifted


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("profile", type=Path, help="profile file, such as profiles/vfx2026.cmake")
    parser.add_argument("--variant", type=int, required=True, help="index of the variant in package.py")
    parser.add_argument("--package-py", type=Path, default=PACKAGE_PY)
    parser.add_argument("--update", action="store_true", help="rewrite the profile instead of only reporting")
    args = parser.parse_args()

    drifted = sync(args.profile, resolve(variant_request(args.package_py, args.variant)), args.update)
    if not drifted:
        print("Profile matches Rez.")
    sys.exit(1 if drifted and not args.update else 0)


if __name__ == "__main__":
    main()
