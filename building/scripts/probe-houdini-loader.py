"""Collect Houdini live-process TBB diagnostics, plus macOS SDK/link reports."""
# B026: see building/MAINTAINERS.md#b026 (runtime library selection).
import argparse
import os
from pathlib import Path
import platform
import re
import subprocess


def inspect(command):
    result = subprocess.run(command, capture_output=True, text=True, timeout=60)
    if result.returncode:
        raise RuntimeError(
            f"Inspection failed: {command!r}\n{result.stdout}\n{result.stderr}"
        )
    return result.stdout


def record_runtime(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    system = platform.system()
    if system == "Darwin":
        output = inspect(["vmmap", str(os.getpid())])
        (directory / "vmmap.txt").write_text(output)
        paths = {
            match.group(1)
            for line in output.splitlines()
            if (match := re.search(r"\bSM=\S+\s+(/[^\r\n]*libtbb[^/]*\.dylib)\s*$", line, re.I))
        }
    elif system == "Linux":
        output = Path("/proc/self/maps").read_text()
        (directory / "proc-maps.txt").write_text(output)
        paths = {
            fields[5]
            for line in output.splitlines()
            if len(fields := line.split(maxsplit=5)) == 6
            and re.search(r"/libtbb[^/]*\.so(?:\.[0-9]+)*(?: \(deleted\))?$", fields[5], re.I)
        }
    else:
        raise RuntimeError(f"Unsupported Houdini loader diagnostic platform: {system}")
    paths = sorted({str(Path(path).resolve()) for path in paths})
    (directory / "tbb-loaded.txt").write_text("\n".join(paths) + "\n")
    if not paths:
        raise RuntimeError("No TBB libraries found in the Houdini render process")
    print(f"Loaded TBB libraries (PID {os.getpid()}):", flush=True)
    for path in paths:
        print(f"  {path}", flush=True)
    for name in ("libtbb.", "libtbbmalloc."):
        copies = [path for path in paths if Path(path).name.lower().startswith(name)]
        if len(copies) > 1:
            print(f"::warning::Multiple {name} libraries loaded; see {directory}", flush=True)
    if os.environ.get("HOUDINI_REQUIRE_SDK_TBB") == "1":
        sdk = Path(os.environ["HOUDINI_INSTALL_DIR"])
        sdk = (sdk / ("Frameworks/Houdini.framework" if system == "Darwin" else "dsolib")).resolve()
        unexpected = [path for path in paths if not Path(path).is_relative_to(sdk)]
        if unexpected:
            raise RuntimeError(f"Non-Houdini TBB libraries loaded: {unexpected}")
        for name in ("libtbb.", "libtbbmalloc."):
            copies = [path for path in paths if Path(path).name.lower().startswith(name)]
            if len(copies) != 1:
                raise RuntimeError(f"Expected exactly one SDK {name} library: {copies}")


def record_sdk(install, directory):
    framework = Path(install) / "Frameworks/Houdini.framework"
    resources = framework / "Versions/Current/Resources"
    roots = [resources / "toolkit", framework / "Headers"]
    files = set()
    for root in roots:
        if root.is_dir():
            for path in root.rglob("*"):
                if path.is_file() and (
                    (
                        path.name in ("version.h", "tbb_stddef.h")
                        and any(part.lower() in ("tbb", "onetbb") for part in path.parts)
                    )
                    or ("tbb" in path.name.lower() and path.suffix == ".cmake")
                ):
                    files.add(path.resolve())
    lines = ["Houdini TBB headers and CMake files:"]
    for path in sorted(files):
        lines.append(str(path))
        if path.suffix == ".h":
            lines.extend(
                line for line in path.read_text().splitlines()
                if re.match(r"\s*#define\s+TBB_(VERSION|INTERFACE|COMPATIBLE)", line)
            )
        else:
            lines.append(path.read_text())
    if not files:
        lines.append("No TBB version headers or CMake files found in toolkit/Headers.")
    for path in sorted((framework / "Libraries").glob("*tbb*.dylib")):
        lines.append(inspect(["otool", "-L", str(path)]))
    (directory / "tbb-sdk.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines), flush=True)


def record_links(install, prefix, directory):
    libraries = set()
    for root in (Path(install) / "lib", Path(install) / "plugin", Path(prefix) / "lib"):
        if not root.is_dir():
            raise RuntimeError(f"Library directory missing: {root}")
        libraries.update(path.resolve() for path in root.glob("*.dylib"))
    lines = []
    for path in sorted(libraries):
        output = inspect(["otool", "-L", str(path)])
        dependencies = [
            line for line in output.splitlines()[1:]
            if re.search(r"libtbb", line, re.I)
        ]
        if dependencies:
            lines.extend([str(path), *dependencies])
    if not lines:
        raise RuntimeError("No TBB link references found in installed libraries")
    (directory / "tbb-links.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("sdk", "links"))
    parser.add_argument("--install", required=True)
    parser.add_argument("--prefix")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    directory = Path(args.output)
    directory.mkdir(parents=True, exist_ok=True)
    if args.mode == "sdk":
        record_sdk(args.install, directory)
    else:
        if not args.prefix:
            parser.error("links requires --prefix")
        record_links(args.install, args.prefix, directory)


if __name__ == "__main__":
    main()
