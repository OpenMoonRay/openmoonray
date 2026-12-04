# Building MoonRay

MoonRay provides a CMake-based build system for building its third-party dependencies
and MoonRay itself from source. You do not need Rez or access to studio packages.

The build profiles align dependency and compiler versions with the
[VFX Reference Platform](https://vfxplatform.com/), an annual set of version targets
for visual-effects software. Using a shared baseline helps reduce compatibility
problems between applications and libraries.

## How the build works

A **profile** selects a dependency stack and build options for your operating system,
VFX Reference Platform year, and intended use. Choose standalone or Houdini integration
before building: a Houdini profile uses the installed Houdini SDK rather than the
standalone USD build.

The first build follows the same sequence on both platforms:

1. **Prepare:** install the host tools and any required SDKs, then clone MoonRay
   with its submodules and Git LFS assets.
2. **Configure:** select a profile and a work directory using its CMake preset.
3. **Build:** build the `moonray` target. The CMake *superbuild* downloads and builds
   the dependencies, builds and installs MoonRay, and runs its unit tests.
4. **Verify:** render sample scenes using the checks available for your profile.

You do not need to build each dependency separately. Once the dependencies are
installed, you can reuse them when rebuilding MoonRay after source changes.

## Platform guides

Follow one guide for the profile list, prerequisites, build commands, and runtime setup:

| Guide | Build choices |
|---|---|
| [Rocky Linux 9 (x86_64)](Rocky9/README.md) | CY2025/CY2026 standalone CPU or CUDA/OptiX XPU; experimental CY2025 Houdini 21 build-only support |
| [macOS (Apple silicon)](macOS/README.md) | CY2025/CY2026 standalone with Metal XPU included; CY2025 Houdini 21 integration |

## Two sets of CMake presets

| Preset file | Purpose | Run from |
|---|---|---|
| [`building/CMakePresets.json`](CMakePresets.json) | Configure the superbuild for the first build and incremental rebuilds | `openmoonray/building` |
| Root [`CMakePresets.json`](../CMakePresets.json) | Configure and build an independent MoonRay-only development build using installed dependencies | `openmoonray` |

The superbuild generates a **dependency context**: a CMake file recording where
the selected profile's dependencies and SDKs are located. The root presets read
this context from your work directory (`MOONRAY_WORK_ROOT`), so you do not have to specify
each library's location again.

The **superbuild** is the simplest route to a complete, installed MoonRay build.
You can keep using it for ordinary source changes.

The **root presets** are intended for developers working on MoonRay itself. They
configure MoonRay directly, making it easier to work with its targets in an IDE,
build individual targets, or run selected tests without invoking the full superbuild
build/install/test sequence. They also offer Debug builds for profiles that provide
a Debug preset and let you change MoonRay's build settings independently of the
superbuild's CMake cache.

Root presets are optional and reuse the installed dependencies. Their separate build
directory means the first build compiles MoonRay again.

## Source, work directory, and installations

The **source checkout** (`openmoonray/`) contains MoonRay's source and build
definitions. **`MOONRAY_WORK_ROOT`** is a work directory you choose that contains downloaded
dependencies, build outputs, and installed software. Each profile has its own
subdirectories, so multiple profiles can coexist within the same work directory.

A **build directory** holds intermediate files used to compile the software. An
**installation directory** holds the resulting executables, libraries, and runtime
resources. For example, the guides use this layout for `rocky9-vfx2026`:

```text
openmoonray/                              Source checkout
|-- building/                             Superbuild definitions
`-- build/                                Optional developer builds
    |-- rocky9-vfx2026-release/
    `-- rocky9-vfx2026-debug/

$MOONRAY_WORK_ROOT/                       User-selected work directory
|-- build/
|   `-- rocky9-vfx2026/                   Superbuild's CMake state
|-- build-moonray/
|   `-- rocky9-vfx2026-release/           MoonRay build managed by the superbuild
|-- install/
|   |-- rocky9-vfx2026-deps/              Installed dependencies
|   |-- rocky9-vfx2026-moonray-release/   Installed MoonRay Release
|   `-- rocky9-vfx2026-moonray-debug/     Installed MoonRay Debug
|-- context/
|   `-- rocky9-vfx2026/                   Generated dependency configuration
|-- src/
|   `-- rocky9-vfx2026/                   Dependency source trees
|-- logs/
|   `-- rocky9-vfx2026/
`-- downloads/                            Shared download cache
```

The superbuild and developer presets use separate build directories but share
installed dependencies. Both Release build methods install MoonRay to the same
`-moonray-release` directory. Debug presets, where available, install to a separate
`-moonray-debug` directory.

## HTTPS certificates

The profile's OpenSSL uses a `cert.pem` symlink in its dependency installation to
the host's maintained CA bundle: `/etc/pki/tls/certs/ca-bundle.crt` on Rocky Linux
or `/etc/ssl/cert.pem` on macOS. Certificate updates do not require rebuilding.
On macOS, certificates added only to Keychain are not automatically included.
For custom trust, set `SSL_CERT_FILE` to an appropriate PEM CA bundle before
running the profile's Python or other OpenSSL clients. Certificate verification
remains enabled.

## Rebuilding

An interrupted build can resume with the same build command. After ordinary MoonRay
source changes, run the superbuild's `moonray` target again: it rebuilds MoonRay
incrementally, reuses the unchanged dependencies, and updates the installation.
If you prefer an independent development build, use the matching root preset with
`MOONRAY_WORK_ROOT` pointing to the same work directory.

Changes to dependencies, compilers, or SDKs may require a clean rebuild.

For implementation details and maintainer guidance, see
[MAINTAINERS.md](MAINTAINERS.md).
