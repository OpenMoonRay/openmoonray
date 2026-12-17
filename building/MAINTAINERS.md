# Maintaining the community build system

This guide is for maintainers of the open-source dependency recipes, VFX Reference
Platform profiles, presets, and validation workflows. Contributor instructions for
cloning and building MoonRay are in [README.md](README.md).

Run all command examples from the repository root, after following the platform
guide's host setup, compiler selection, and `MOONRAY_WORK_ROOT` setup.

## How the superbuild works

The superbuild is an outer CMake project that builds third-party dependencies and
then invokes MoonRay's own CMake project. It coordinates separate builds rather
than compiling everything as one project.

1. **Select the configuration.** A superbuild preset selects a profile and features
   such as XPU or Houdini integration. The profile supplies dependency pins and
   compiler settings; `MOONRAY_WORK_ROOT` supplies the location for saved build
   state and installations.
2. **Check whether the workspace can be used.** During configuration, the
   superbuild checks host and SDK requirements and compares its dependency
   fingerprint with any saved one. Incompatible saved state stops configuration
   rather than silently reusing potentially stale libraries.
3. **Define the dependency graph.** Recipes use the shared helpers to create
   CMake `ExternalProject` targets. Each recipe specifies its source, build options,
   prerequisites, and expected installed files. `DEPENDS` relationships determine
   build order; the recipe list is not a sequential build script.
4. **Build and install dependencies.** At build time, dependency targets fetch
   pinned sources, apply any patches, configure, build, install, and check expected
   artifacts. Installations share the profile-specific
   `install/<profile>-deps` prefix. The `dependencies` target builds this stack
   without building MoonRay; an individual dependency target also builds its
   prerequisites.
5. **Pass dependency locations to MoonRay.** Configuration generates
   `context/<profile>/moonray-context.cmake`, recording dependency locations and
   selected features. Both the superbuild's MoonRay build and the optional root
   development presets consume this context instead of assuming where dependencies
   were installed. See [B009](#b009).
6. **Build MoonRay and validate it.** The `moonray` target waits for its
   dependencies, builds MoonRay in a separate build directory, installs it, and
   runs unit tests. Additional validation scripts check library dependencies,
   root-preset configuration, and rendering; those checks are not all part of the
   `moonray` target itself. See [Validating changes](#validating-changes).
7. **Reuse compatible work on later builds.** Dependency targets use CMake's
   step-completion stamps to avoid repeating finished work. MoonRay's build command
   always runs, but its underlying build is incremental, so application and
   submodule source changes do not require rebuilding third-party dependencies.

The fingerprint is a conservative safety check, not a per-dependency rebuild
planner. It hashes all files under `recipes/`, `cmake/`, and `patches/`, plus
`building/CMakeLists.txt` and the selected profile file, and records toolchain,
workspace, feature, and selected SDK metadata. Workflow files and files under
`scripts/` are not hashed, although changes to the settings they supply can affect
the fingerprint. A mismatch requires explicit cleanup or a fresh workspace; it
does not automatically rebuild the affected dependencies. See [B010](#b010) before
cleaning or changing the invalidation rules.

## Build-system structure

The CMake superbuild in `building/` downloads and builds dependencies, checks their
installed files, then builds MoonRay against them. The main files are listed below;
paths in this table are relative to `building/`.

| Path | Responsibility |
|---|---|
| [CMakeLists.txt](CMakeLists.txt) | Work-directory layout, host checks, and recipe inclusion |
| [profiles/](profiles/) | Dependency versions, checksums, and compiler settings |
| [profiles/system-libs-rocky9.txt](profiles/system-libs-rocky9.txt) | Permitted Rocky 9 system libraries |
| [recipes/](recipes/) | Each dependency's source, build options, prerequisites, and expected installed files |
| [cmake/MoonrayDep.cmake](cmake/MoonrayDep.cmake) | Shared recipe helpers and build environment |
| [cmake/Houdini.cmake](cmake/Houdini.cmake) | Checks Houdini's SDK and configures its USD integration |
| [cmake/checks.cmake](cmake/checks.cmake) | Checks host requirements before building |
| [cmake/moonray-context.cmake.in](cmake/moonray-context.cmake.in) | Generates the file telling MoonRay where to find dependencies |
| [scripts/check-leaks.sh](scripts/check-leaks.sh) | Checks for unintended host-library dependencies |
| [scripts/smoke-test.sh](scripts/smoke-test.sh) | Runs small standalone render tests |
| [scripts/validate-regular-profile.sh](scripts/validate-regular-profile.sh) | Combines library, root-preset, and render checks |
| [scripts/smoke-test-houdini.sh](scripts/smoke-test-houdini.sh) | Checks licensing or runs macOS/Linux Houdini render tests |
| [scripts/smoke-test-houdini.py](scripts/smoke-test-houdini.py) | Loads MoonRay and renders a scene inside Houdini |
| [tools/rez_pin_sync.py](tools/rez_pin_sync.py) | Compares profile versions with studio Rez packages |

`MOONRAY_WORK_ROOT` holds each profile's build outputs and installations, plus
cached sources and downloads. See [B009](#b009) for the layout and [B010](#b010)
before cleaning saved build state. Rules for avoiding unintended host libraries
and checking the result are in [B003](#b003) and [B027](#b027).

## Profiles and presets

**Profiles choose dependencies; presets configure builds.** The
[profile files](profiles/) define dependency versions and compiler settings.
The [Rocky guide](Rocky9/README.md) and [macOS guide](macOS/README.md) list available
profiles and their prerequisites, including XPU and Houdini options.

There are two sets of presets:

- [Superbuild presets](CMakePresets.json) configure the dependency builds and
  MoonRay. Building the `moonray` target installs MoonRay and runs its unit tests.
- [Root development presets](../CMakePresets.json) are optional: they build MoonRay
  separately against dependencies already installed by the superbuild. They use
  `MOONRAY_WORK_ROOT` to find `context/<profile>/moonray-context.cmake`.

Keep both sets consistent when adding or changing profiles. See
[the preset overview](README.md#two-sets-of-cmake-presets) for how developers use
them and [B009](#b009) for their shared dependency context.

## Adding or changing a dependency

For a **version update**, change the existing pins and recipe as needed. For a
**new dependency**, also add its recipe and connect it to the build:

1. Set the version in each affected [profile](profiles/). For a source archive,
   update its SHA-256 checksum alongside the version.
2. Add or update `building/recipes/<name>.cmake`. Use `moonray_cmake_dep` or
   `moonray_make_dep` from the [shared helpers](cmake/MoonrayDep.cmake). Keep the
   recipe small: pinned source, `DEPENDS`, build options, and `ARTIFACTS` identifying
   expected installed files. Review existing patches when upgrading.
3. For a new recipe, include it in [building/CMakeLists.txt](CMakeLists.txt) after
   its prerequisites. If MoonRay needs it, add it to `_moonray_deps` in the
   [MoonRay recipe](recipes/moonray.cmake).
4. Check how MoonRay finds the dependency. Add a `<Package>_ROOT` hint to the
   [dependency context](cmake/moonray-context.cmake.in) only when necessary;
   packages providing CMake configuration files can already be found under the
   dependency installation.
5. Disable optional features that would introduce undeclared dependencies. Do not
   expand the [Rocky system-library list](profiles/system-libs-rocky9.txt) merely to
   make a check pass; additions must be available on every supported Rocky 9 host.
6. Build the changed dependency, then validate a clean full build of the affected
   profiles as described below.

For example, with the Rocky CY2026 compiler selected and clean profile build state,
replace `foo` with the dependency's target name:

```bash
cmake -S building --preset rocky9-vfx2026 \
  -B "$MOONRAY_WORK_ROOT/build/rocky9-vfx2026" \
  -DMOONRAY_WORK_ROOT="$MOONRAY_WORK_ROOT"
cmake --build "$MOONRAY_WORK_ROOT/build/rocky9-vfx2026" --target foo
bash building/scripts/check-leaks.sh rocky9 "$MOONRAY_WORK_ROOT/install/rocky9-vfx2026-deps"
cmake --build "$MOONRAY_WORK_ROOT/build/rocky9-vfx2026" --target moonray
```

A dependency target builds its prerequisites too; `--target dependencies` builds
all dependencies without MoonRay. Incremental builds are useful during development,
but previously installed files can hide problems with a changed recipe. Use a
clean full build before accepting dependency changes, following [B010](#b010) for
safe cleanup. Source checks, patch handling, and optional features are covered in
[B011](#b011), [B012](#b012), and [B014](#b014).

## Optional: compare pins with studio Rez

The supported profiles track studio package variants: CY2025 is Rez variant 6 and
CY2026 is variant 8. Rez is needed only for maintainers running the sync tool; it is
not required to build MoonRay.

Run the first command to report differences; use the second to apply updates:

```bash
building/tools/rez_pin_sync.py --variant 8 building/profiles/vfx2026.cmake
building/tools/rez_pin_sync.py --variant 8 building/profiles/vfx2026.cmake --update
```

`--update` changes supported pins and downloads source archives to recalculate
checksums. Review the resulting diff and validate the builds; see [B031](#b031)
for intentional differences and the tool's limitations.

## Validating changes

Run the fast maintenance contract tests from the repository root:

```bash
python3 -B -m unittest discover -s building/tests
```

These check the build configuration and helper scripts without building
dependencies. They do not replace actual builds and render tests.

For each affected profile, build the `moonray` target using the
[Rocky guide](Rocky9/README.md) or [macOS guide](macOS/README.md). This also installs
MoonRay and runs its unit tests. Dependency and recipe changes require a clean
build; see [Rebuilding](README.md#rebuilding).

After building, check library dependencies, root-preset configuration, and rendering
with the validation script. For example, in the same build environment:

```bash
bash building/scripts/validate-regular-profile.sh rocky9-vfx2026
```

Replace `rocky9-vfx2026` with the profile you built. The script selects the render
modes automatically, including GPU rendering for GPU-enabled profiles, and replaces
the checkout's `renders/` directory with fresh outputs. See `--help` for options.

Houdini uses separate checks: see [macOS runtime validation](#b039) and
[Rocky build-only validation](#b040).

## Reference conventions

The **Bnnn** catalog entries explain non-obvious build decisions, workarounds, and
validation limits. Code comments link to them, for example
`B001: see building/MAINTAINERS.md#b001`. Implementation links lead back to the code;
Markdown links are relative to this document.

Use one ID per distinct reason, shared across its implementation and checks.
Never renumber or reuse IDs. When removing an entry, remove its backlinks too;
retain a retirement note only when it still helps explain the maintained code.
Keep community build steps in [README.md](README.md) and the platform guides,
and supporting rationale here rather than documenting every submodule detail.

## Build reference catalog

| ID | Constraint or customization |
|---|---|
| [B001](#b001) | Two ISPC compilers |
| [B002](#b002) | Houdini USD SDK adapter |
| [B003](#b003) | Isolate host library discovery |
| [B004](#b004) | macOS Xcode and Metal build requirements |
| [B005](#b005) | Reject legacy system TBB |
| [B006](#b006) | Separate dependency and MoonRay C++ standards |
| [B007](#b007) | USD version and standalone feature selection |
| [B008](#b008) | Linux XPU is opt-in |
| [B009](#b009) | Profile layout and dependency context |
| [B010](#b010) | Incremental rebuilds and stale dependency detection |
| [B011](#b011) | Pinned sources and verified install artifacts |
| [B012](#b012) | Retry-safe source patches |
| [B013](#b013) | Make-style dependency build safeguards |
| [B014](#b014) | Dependency feature and library choices |
| [B015](#b015) | Profile-owned Python and Boost.Python |
| [B016](#b016) | OpenImageIO dependencies and codec checks |
| [B017](#b017) | OpenSubdiv Metal shader header |
| [B018](#b018) | Embree 4.2.0 compiler compatibility patch |
| [B019](#b019) | curl's macOS compatibility name and TLS backend |
| [B020](#b020) | libuuid's macOS header layout |
| [B021](#b021) | Lua and header-only Random123 installation |
| [B023](#b023) | Minimal Vulkan discovery support |
| [B024](#b024) | Installed runtime environment |
| [B025](#b025) | Shader descriptions generated at install time |
| [B026](#b026) | Houdini runtime setup and library compatibility |
| [B027](#b027) | Checking for unintended host-library dependencies |
| [B028](#b028) | Standalone render smoke tests |
| [B029](#b029) | Clean-host CI versus provisioned runners |
| [B030](#b030) | Community CI workspaces and concurrency |
| [B031](#b031) | Rez alignment and intentional pin differences |
| [B032](#b032) | Older dependency CMake policy compatibility |
| [B033](#b033) | Rocky compiler, package, and portability baseline |
| [B034](#b034) | OIDN CPU and GPU support |
| [B035](#b035) | Excluding legacy Qt applications |
| [B036](#b036) | Prevent pthread flags leaking into ISPC |
| [B037](#b037) | Discover TBB before MKL |
| [B039](#b039) | Testing MoonRay inside Houdini |
| [B040](#b040) | Rocky Houdini builds without a runtime license |

<a id="b001"></a>
### B001: Two ISPC compilers

MoonRay and Open Image Denoise (OIDN) use separate ISPC versions because of
generated-header compatibility. Keep MoonRay's compiler in `bin/ispc` and OIDN's
in `tools/ispc-oidn/ispc`. Revisit this split when both can build with the same version.
The internal JIRA ticket MOONRAY-6060 tracks upgrading to ISPC 1.29.

**Implementation:** [ISPC recipe](recipes/ispc.cmake), [OIDN recipe](recipes/oidn.cmake),
and version pins in [CY2025](profiles/vfx2025.cmake) and [CY2026](profiles/vfx2026.cmake).

<a id="b002"></a>
### B002: Houdini USD SDK adapter

Houdini profiles build against the USD shipped with Houdini, rather than building
standalone USD. Houdini provides the headers and libraries but lacks the CMake
package metadata our build needs, so we generate an adapter describing their
locations, dependencies, and required Houdini Python development files.

The adapter checks versions using SDK metadata and headers without launching
Houdini. Build-time Python discovery uses the SDK's ordinary Python interpreter,
not `hython`. Interpreter, header, and library paths are derived from
`HOUDINI_INSTALL_DIR`; explicit library paths avoid stale build-machine paths
reported by Python's `sysconfig`.

Revisit the adapter when SideFX changes the SDK layout or supplies suitable CMake
package metadata.

**Implementation:** [SDK adapter](cmake/Houdini.cmake),
[USD package template](cmake/houdini-pxrConfig.cmake.in), and
[dependency context](cmake/moonray-context.cmake.in).
For Houdini runtime validation, see [B039](#b039).

<a id="b003"></a>
### B003: Isolate host library discovery

Dependency builds should use the selected profile's libraries, not accidentally
pick up unrelated host installations. The build helpers clear inherited compiler
search paths, restrict pkg-config to the profile, and exclude common
Homebrew/MacPorts locations from macOS searches. System libraries and explicitly
selected SDKs remain necessary.

On Linux, use recorded library search paths (RPATH), not a profile-wide
`LD_LIBRARY_PATH` that could make host tools load incompatible libraries. macOS
dependency build commands use a controlled `DYLD_LIBRARY_PATH`; this is separate
from [Houdini runtime setup](#b026), which rejects loader overrides.

**Implementation:** [Build helpers](cmake/MoonrayDep.cmake) and
[dependency context](cmake/moonray-context.cmake.in).
See [B027](#b027) for host-library checks.

<a id="b004"></a>
### B004: macOS Xcode and Metal build requirements

macOS profiles include Metal XPU by default. MoonRay uses the Xcode generator to
compile Metal shaders, so full Xcode is required; Command Line Tools alone are
insufficient. Dependency builds use Unix Makefiles.

The selected macOS SDK is passed as `CMAKE_OSX_SYSROOT` to CMake builds and
`SDKROOT` to Make-style builds. Direct Xcode compiler paths need this to find
system headers. SDK selection and metadata are included in the build fingerprint.
Only the Xcode build invocation clears `CC` and `CXX`: overriding them through
the process environment makes Xcode expose conflicting non-macOS deployment
targets to custom build scripts. Dependency builds retain the selected compilers.

MoonRay's ISPC compilation uses its own build integration rather than CMake's
native ISPC support. The MoonRay recipe therefore clears `CMAKE_ISPC_COMPILER`
when configuring the Xcode build.

See the [macOS guide](macOS/README.md#2-prepare-the-host-and-source) for Xcode and
Metal toolchain setup.

**Implementation:** [MoonRay recipe](recipes/moonray.cmake),
[superbuild presets](CMakePresets.json), and [development presets](../CMakePresets.json).

<a id="b005"></a>
### B005: Reject legacy system TBB

Older TBB development headers installed on Rocky 9 can cause OpenUSD to select an
API incompatible with the profile's oneTBB libraries.

Configuration stops early if it finds `/usr/include/tbb/tbb_stddef.h`, rather than
allowing a confusing build failure later. The OpenUSD recipe also explicitly
selects the profile's TBB package and excludes system TBB include locations.

Revisit this restriction if OpenUSD's dependency discovery can reliably avoid the
conflicting headers.

**Implementation:** [Host checks](cmake/checks.cmake),
[OpenUSD recipe](recipes/openusd.cmake), and [oneTBB recipe](recipes/onetbb.cmake).

<a id="b006"></a>
### B006: Separate dependency and MoonRay C++ standards

Dependency profiles select their own C++ standard: CY2025 uses C++17 and CY2026
uses C++20. MoonRay itself is configured for C++17 in both profiles.

Keep these settings separate when updating profiles. Raising the dependency
standard should not automatically change MoonRay's standard. The MoonRay recipe
and generated dependency context preserve this distinction for superbuild and
development builds.

Revisit MoonRay's setting when the application adopts a newer C++ standard.

**Implementation:** [CY2025 profile](profiles/vfx2025.cmake),
[CY2026 profile](profiles/vfx2026.cmake), [dependency build helpers](cmake/MoonrayDep.cmake),
[MoonRay recipe](recipes/moonray.cmake), and
[dependency context](cmake/moonray-context.cmake.in).

<a id="b007"></a>
### B007: USD version and standalone feature selection

hdMoonray requires USD 0.25.5 or newer.

The standalone OpenUSD build enables Python, command-line tools, and Ptex support.
It disables usdview, USD GPU imaging, and USD OpenVDB integration to reduce
dependency requirements. These settings do not disable MoonRay's own XPU rendering.

Houdini profiles use Houdini's bundled USD instead; these recipe options do not
change its features.

Revisit the selected features when hdMoonray's requirements or supported workflows
change.

**Implementation:** [OpenUSD recipe](recipes/openusd.cmake) and
[hdMoonray configuration](../moonray/hydra/hdMoonray/CMakeLists.txt).
See [B002](#b002) for the Houdini adapter and [B016](#b016) for Ptex dependency details.

<a id="b008"></a>
### B008: Linux XPU is opt-in

Linux CPU profiles do not require CUDA or OptiX. Dedicated `-xpu` profiles enable
GPU rendering and require users to supply the CUDA toolkit and OptiX SDK headers.

Select SDK locations explicitly rather than relying on the mutable
`/usr/local/cuda` symlink. The superbuild defaults to a versioned CUDA directory,
checks that the required SDK files exist, and records the selected locations in
the dependency context for subsequent MoonRay builds.

When updating the CUDA baseline, review NVIDIA driver compatibility as well.
See the [Rocky 9 guide](Rocky9/README.md#standalone-cudaoptix-xpu) for SDK versions
and installation requirements.

**Implementation:** [Superbuild configuration](CMakeLists.txt),
[SDK checks](cmake/checks.cmake), and
[dependency context](cmake/moonray-context.cmake.in).

<a id="b009"></a>
### B009: Profile layout and dependency context

Each profile has separate dependency sources, build state, installations, and
generated configuration. Do not share CMake caches or dependency installations
between profiles.

The superbuild generates a dependency context recording the selected dependency
and SDK locations. Both the superbuild's MoonRay build and the root development
presets consume it. The context checks the dependency directory, host OS and
architecture, and compiler requirements before supplying library search paths.

Superbuild and development builds use separate MoonRay build directories but share
the profile's installed dependencies. Both Release build methods update the same
MoonRay installation; Debug installs separately where supported.

Generated configuration and installed binaries contain absolute paths. Moving an
installation is not a supported substitute for rebuilding at a new location.

Dependencies install libraries under `lib`; Linux MoonRay uses `lib64` to match
its runtime search paths.

See the [directory layout](README.md#source-work-directory-and-installations).

**Implementation:** [Superbuild](CMakeLists.txt),
[dependency context](cmake/moonray-context.cmake.in),
[MoonRay recipe](recipes/moonray.cmake), and [development presets](../CMakePresets.json).

<a id="b010"></a>
### B010: Incremental rebuilds and stale dependency detection

Ordinary MoonRay source changes rebuild incrementally without rebuilding unchanged
dependencies.

Dependency changes need more care: CMake's ExternalProject completion markers do
not reliably trigger every affected downstream rebuild. The superbuild therefore
records a fingerprint of build definitions, profile settings, toolchain information,
and selected SDK metadata. If these inputs change, configuration refuses to reuse
potentially stale dependencies.

This check is deliberately conservative: even comment-only changes in tracked
recipe files invalidate the fingerprint. It detects changed inputs; it does not
calculate which dependencies need rebuilding.

When configuration rejects saved state, clean the affected profile or use a new
work and build directory. Do not delete only the fingerprint file; that leaves the
stale dependencies in place.

SDK checks inspect selected metadata, not every installed binary. Replacing an SDK
in place without changing that metadata requires an explicit clean rebuild.

See the clean-rebuild instructions for [Rocky 9](Rocky9/README.md#clean-rebuilds)
and [macOS](macOS/README.md#clean-rebuilds).

**Implementation:** [Fingerprint check](cmake/BuildState.cmake),
[MoonRay recipe](recipes/moonray.cmake), and
[regression tests](tests/test_build_contracts.py).

<a id="b011"></a>
### B011: Pinned sources and verified install artifacts

Recipes select dependency versions using Git tags or archive URLs with SHA-256
checksums. Existing Git checkouts do not automatically update during ordinary
rebuilds. Git tags are not immutable, so this is version selection rather than a
guarantee that future downloads are identical.

Recipes can declare expected installed files, such as headers, libraries, and
CMake package files. After installation, every declared pattern must match at least
one file. This catches incomplete installations even when the install command
reports success; it does not replace link or runtime checks.

MoonRay's unit-test step also fails if no unit tests are discovered, preventing an
empty test run from appearing successful.

**Implementation:** [Recipe helpers](cmake/MoonrayDep.cmake),
[artifact checker](cmake/verify_artifacts.cmake), [MoonRay recipe](recipes/moonray.cmake),
and [CY2025](profiles/vfx2025.cmake) and [CY2026](profiles/vfx2026.cmake) profile definitions.

<a id="b012"></a>
### B012: Retry-safe source patches

Dependency patches modify downloaded source trees in place. Retrying a build must
not fail merely because a patch was already applied, or apply the same change twice.

The patch-file helper checks whether a patch is already applied before attempting
it, and stops the build if application fails. Script-based patches must also be
safe to repeat.

When updating a dependency, review whether its patches are still needed and still
match the upstream source.

**Implementation:** [Patch helper](cmake/apply_patch.cmake),
[recipe helpers](cmake/MoonrayDep.cmake), and
[Embree patch example](patches/embree-4.2.0-debug-operators.cmake).

<a id="b013"></a>
### B013: Make-style dependency build safeguards

Some dependency source archives include generated Autotools files, such as
`configure`. The build helper refreshes their timestamps in dependency order so
Make does not unnecessarily regenerate them using tools installed on the host.
This preserves the supplied build files; it does not regenerate them.

Recipes that skip configuration or compilation use an explicit no-op command
(`cmake -E true`). An empty command can disappear when CMake expands argument lists,
accidentally enabling ExternalProject's default configure or build command.

Preserve these safeguards when changing the Make-style build helper.

**Implementation:** [Timestamp helper](cmake/touch_autotools.cmake),
[recipe helpers](cmake/MoonrayDep.cmake), and the [Lua](recipes/lua.cmake) and
[Random123](recipes/random123.cmake) recipes.

<a id="b014"></a>
### B014: Dependency feature and library choices

Dependency recipes disable unneeded tools, examples, documentation, tests, and
optional integrations to reduce build requirements and accidental dependencies on
host-installed libraries. This does not disable MoonRay's own unit tests.

Shared versus static libraries, position-independent code, and bundled versus
external dependencies are deliberate recipe choices. Preserve them unless the
consuming code's requirements have been checked.

When enabling a feature, explicitly provide its dependencies and extend build or
runtime validation. A successful build on a pre-provisioned developer machine is
not sufficient evidence that the feature works on a clean host.

**Implementation:** [Dependency recipes](recipes/), [build helpers](cmake/MoonrayDep.cmake),
and [Lua's static-library recipe](recipes/lua.cmake).
See [B027](#b027) for host-library checks.

<a id="b015"></a>
### B015: Profile-owned Python and Boost.Python

Each profile builds its own Python interpreter and shared library against the
profile's OpenSSL. Boost.Python, OpenImageIO, and standalone OpenUSD are explicitly
configured to use that Python rather than a host-installed copy.

OpenSSL keeps its configuration directory inside the dependency prefix, with
`cert.pem` linked to the host's CA bundle rather than a copied snapshot. The
[CA installation step](cmake/install_openssl_ca.cmake) rejects missing or empty
bundles. Standard `SSL_CERT_FILE` and `SSL_CERT_DIR` overrides remain untouched;
see [HTTPS certificates](README.md#https-certificates) for platform details.

Python discovery hints are also passed through the build environment so nested
dependency builds select the same installation. Recorded library search paths let
the installed Python find its libraries without requiring a global library-path
override.

On macOS, the Python recipe disables `pipe2` and `dup3` configure detections so
Python uses its compatible `pipe`/`dup2` fallbacks. New SDKs can link these APIs
even when they are unavailable on the deployment target, causing runtime crashes
(including during `ensurepip`). OpenSSL's automatic rpath option is also disabled
on macOS: it generates `-rpath=...`, which Apple's linker rejects. The recipe's
explicit `-Wl,-rpath,...` already covers the profile library directory. Linux
retains automatic OpenSSL rpath handling and normal function detection.

Houdini integration is an exception: MoonRay's Houdini USD integration uses
Houdini's Python development files. The profile's Python is still built for other
dependencies; selecting Houdini does not replace Python throughout the superbuild.

**Implementation:** [Python recipe](recipes/python.cmake),
[Boost recipe](recipes/boost.cmake), [build helpers](cmake/MoonrayDep.cmake), and
[dependency context](cmake/moonray-context.cmake.in).
See [B002](#b002) for the Houdini adapter.

<a id="b016"></a>
### B016: OpenImageIO dependencies and codec checks

OpenImageIO uses explicitly built profile dependencies rather than arbitrary
host-installed libraries. Its recipe supplies dependency locations, including
explicit OpenJPEG hints to prevent discovery from selecting a host copy.

Ptex support is enabled and checked in OpenImageIO, including in Houdini profiles,
to accommodate potential future Ptex support in MoonRay. MoonRay does not currently
use Ptex, and no delivery timeline is implied. The post-install check confirms that
OpenImageIO provides the Ptex input plugin, not that MoonRay supports Ptex rendering.

On macOS, an additional check verifies OpenImageIO's expected OpenJPEG library
reference, the library's presence in the dependency installation, and the
installation's runtime search path. These targeted checks complement, rather than
replace, the broader [host-library checks](#b027).

OpenImageIO is also allowed to build missing dependencies itself. Review those
builds when updating the recipe rather than assuming every dependency comes from
our explicit recipes.

**Implementation:** [OpenImageIO recipe](recipes/openimageio.cmake),
[verification script](cmake/verify_openimageio.cmake), and
[Ptex recipe](recipes/ptex.cmake).

<a id="b017"></a>
### B017: OpenSubdiv Metal shader header

The macOS OpenSubdiv recipe preserves installation of `mtlPatchShaderSource.h`,
a Metal shader header used by USD's Storm renderer (`hdSt`).

OpenSubdiv 3.6 installs this header only when its Metal backend is enabled.
OpenSubdiv 3.7 provides `OSD_PATCH_SHADER_SOURCE_MSL`, allowing the header to be
installed without enabling that backend.

This is a dependency compatibility measure, separate from MoonRay's own Metal XPU
support. Recheck whether the header is still required with our GPU-disabled
standalone USD configuration before retaining the workaround indefinitely.

**Implementation:** [OpenSubdiv recipe](recipes/opensubdiv.cmake),
[OpenUSD recipe](recipes/openusd.cmake), and the [CY2025](profiles/vfx2025.cmake)
and [CY2026](profiles/vfx2026.cmake) profile definitions.

<a id="b018"></a>
### B018: Embree 4.2.0 compiler compatibility patch

Embree 4.2.0 contains diagnostic stream operators (`operator<<`) that reference
nonexistent members. Clang rejects these function bodies, so the recipe patches
out the invalid references.

Both profiles currently select Embree 4.2.0. When upgrading Embree, check whether
the source still needs this patch and remove it once unnecessary. The replacement
script is safe to repeat, but does not detect when its search text no longer matches.

CPU instruction-set selection and other Embree build options are defined in the
recipe and should be reviewed when changing supported architectures.

**Implementation:** [Embree recipe](recipes/embree.cmake) and
[patch script](patches/embree-4.2.0-debug-operators.cmake).
See [B012](#b012) for retry-safe patch guidance.

<a id="b019"></a>
### B019: curl's macOS compatibility name and TLS backend

MoonRay's curl finder searches for the Linux-style name `libcurl.so.4` on all
platforms. On macOS, the recipe creates that name as a symlink to `libcurl.4.dylib`.
This is a discovery workaround; the library remains a native macOS library.

For HTTPS/TLS, macOS curl uses Apple's Secure Transport backend. Linux curl uses
the profile's OpenSSL, with a recorded runtime search path to its libraries.

Remove the alias when the finder supports native macOS library names. Review the
TLS backend choice when updating curl or supported platforms.

**Implementation:** [curl recipe](recipes/curl.cmake) and
[curl finder](../cmake_modules/cmake/FindLibcurl.cmake).
See [B014](#b014) for the optional-feature policy.

<a id="b020"></a>
### B020: libuuid's macOS header layout

Rocky builds use the system `libuuid-devel` package. macOS builds libuuid into the
profile's dependency installation.

MoonRay's finder looks for `uuid.h` directly in an include directory. The macOS
recipe adapts libuuid's installed layout by moving `include/uuid/` to
`include/_uuid/` and creating an `include/uuid.h` symlink to the relocated header.

Revisit this adaptation when the finder can consume libuuid's original include
layout directly.

**Implementation:** [libuuid recipe](recipes/libuuid.cmake),
[libuuid finder](../cmake_modules/cmake/FindLibuuid.cmake), and
[dependency context](cmake/moonray-context.cmake.in).

<a id="b021"></a>
### B021: Lua and header-only Random123 installation

The Lua recipe builds with `make generic`, enabling position-independent code so
its static library can be linked into shared libraries. It then explicitly copies
the interpreter, compiler, headers, and static library into the profile's dependency
installation.

Random123 is header-only. Its recipe skips configuration and compilation and copies
the `Random123` include directory into the dependency installation.

Review the copied files when updating either dependency, and prefer an upstream
installation mechanism if it meets the required layout.

**Implementation:** [Lua recipe](recipes/lua.cmake) and
[Random123 recipe](recipes/random123.cmake).
See [B013](#b013) for skipped-step safeguards.

<a id="b023"></a>
### B023: Minimal Vulkan discovery support

hdMoonray's CMake configuration requires Vulkan when building against USD 0.25.5
or newer. The superbuild supplies Vulkan headers and the loader library to satisfy
that requirement.

The loader's XCB, Xlib, and Wayland window-system integrations are disabled to avoid
unnecessary host dependencies. This is a minimal build dependency, not a complete
Vulkan development environment or a Vulkan rendering backend for MoonRay.

Revisit this recipe if hdMoonray's Vulkan requirement changes or additional Vulkan
functionality becomes necessary.

**Implementation:** [Vulkan recipe](recipes/vulkan.cmake) and
[hdMoonray configuration](../moonray/hydra/hdMoonray/CMakeLists.txt).

<a id="b024"></a>
### B024: Installed runtime environment

Building and installing MoonRay puts its files on disk, but your terminal still
needs to know where to find its commands, libraries, Python modules, and plugins.
The installed `scripts/setup.sh` supplies that information through environment
variables, without requiring Rez.

Source the script in the terminal where you will run MoonRay:

```sh
source /path/to/moonray-install/scripts/setup.sh
```

Source this script in each terminal where you want to use MoonRay. It supports
Bash and Zsh, and its settings also apply to programs launched from that terminal.

The script puts MoonRay's commands and the selected profile's dependency tools
ahead of other installed versions. This helps ensure, for example, that the Python
and USD tools you launch match the libraries used to build MoonRay.

Installation locations are recorded when CMake generates the script. Moving the
installed directories afterward does not update those locations or the paths
recorded in compiled libraries. The `DEPS_PREFIX` override changes where the setup
script looks for dependencies; it does not make the installation relocatable.

For Houdini, use the [specialized setup described in B026](#b026) rather than
sourcing this script separately.

**Implementation:** [Setup template](../scripts/setup.sh.in),
[script-generation rules](../scripts/CMakeLists.txt), and
[runtime regression tests](tests/test_runtime_setup.py).

<a id="b025"></a>
### B025: Shader descriptions generated at install time

MoonRay's USD integration uses JSON files describing the available shaders and
their parameters. Installation runs `rdl2_json_exporter` to generate these files
under `shader_json/`, so normal runtime setup does not need to write into the
installation.

If generation fails, installation reports a warning rather than stopping. When
`setup.sh` finds the `shader_json/` directory missing, it attempts generation again.

This fallback checks only whether the directory exists; it does not detect
incomplete or outdated descriptions. Do not treat a successful installation or
setup as proof that all shader descriptions are valid.

**Implementation:** [Installation rules](../scripts/CMakeLists.txt) and
[setup template](../scripts/setup.sh.in).

<a id="b026"></a>
### B026: Houdini runtime setup and library compatibility

Houdini integration must preserve the Python and library environment expected by
Houdini. On macOS, source the installed `scripts/macOS/setupHoudini.sh`, not the
standalone setup script separately. The Houdini helper performs the shared setup,
restores the original `PYTHONPATH`, and adds MoonRay's Houdini-specific search paths.

The helper rejects nonempty `DYLD_LIBRARY_PATH` and `DYLD_FALLBACK_LIBRARY_PATH`
overrides. Broad library-path overrides can make Houdini load incompatible
libraries; fix the specific dependency or recorded library path instead.

The macOS Houdini profile builds its TBB-dependent components against Houdini's TBB
rather than installing a separate copy. Removing library-path overrides alone is
not enough to prevent incompatible runtimes from being mixed.

Launch Houdini from the configured terminal using the application executable
described in the [macOS guide](macOS/README.md#4-run-moonray).

Rocky's installed `scripts/Rocky9/setupHoudini.sh` is experimental. Source it after
Houdini's own setup, using the same SDK as the build. It checks basic SDK and
installation files, then adds MoonRay's discovery paths without sourcing the
standalone helper or changing Python and library-loader settings. Missing shader
descriptions are an error, not a reason to run the exporter during setup.
See the [Rocky setup instructions](Rocky9/README.md#experimental-houdini-environment-setup).
Shell tests do not establish plugin loading or TBB compatibility; Rocky's validated
support remains build-only.

**Implementation:** [macOS setup helper](../scripts/macOS/setupHoudini.sh.in),
[experimental Rocky helper](../scripts/Rocky9/setupHoudini.sh.in), and
[TBB adapter](cmake/HoudiniTBB.cmake).
See [B039](#b039) for runtime checks and [B040](#b040) for Rocky limitations.

<a id="b027"></a>
### B027: Checking for unintended host-library dependencies

Builds can accidentally link against libraries already installed on a developer's
machine instead of the selected profile's dependencies. The library check inspects
installed binaries for these unintended dependencies.

On Rocky, dependency names must match libraries supplied by the inspected
installations or an explicit list of permitted system libraries. The list uses
one filename pattern per line, such as `libz.so*` or the exact name `libGLX.so.0`;
patterns match the whole name. Blank lines and `#` comment lines are ignored.
On macOS, the check accepts system paths, paths within the inspected installations,
and relative library references whose filenames are present there.

This inspects recorded dependency names and paths; it does not prove which library
the runtime loader will actually select or detect every library loaded dynamically.
Passing this check therefore complements, rather than replaces, runtime tests.

Add permitted system libraries deliberately, with corresponding host prerequisites.
Do not expand the permitted list merely to silence an unexpected dependency.

**Implementation:** [Library check](scripts/check-leaks.sh) and
[Rocky system-library list](profiles/system-libs-rocky9.txt).
See [B028](#b028) for render checks.

<a id="b028"></a>
### B028: Standalone render smoke tests

The standalone smoke test checks the installed renderer in two ways: MoonRay
renders an RDLA scene directly, and `usdrecord` renders a USD scene using hdMoonray.

Validation covers scalar, vectorized, and auto execution modes, plus XPU where
supported. Before each render, the script removes the previous output. Success
requires the render command to complete successfully and produce a nonempty image
file.

The script continues after individual render failures so it can report multiple
problems, but returns failure if any render fails. It configures its own runtime
environment using the installed setup script.

These are basic checks that rendering works, not comparisons against reference
images or assessments of image quality. Houdini-hosted rendering is checked
separately under [B039](#b039).

**Implementation:** [Smoke-test script](scripts/smoke-test.sh),
[RDLA scene](../testdata/rectangle.rdla), and [USD scene](../testdata/sphere.usd).

<a id="b029"></a>
### B029: Clean-host CI versus provisioned runners

In maintainer-operated CI, Rocky CPU validation runs inside a fresh Rocky 9 container
and installs prerequisites using the same script referenced by the community
guide. This checks whether the documented host prerequisites are sufficient
without relying on extra packages installed on the runner.

A fresh container does not necessarily mean a fresh build: the work directory is
mounted from the runner and may contain previous outputs. Use a fresh workspace
or clean the selected profile when validating a from-scratch build; see
[Rebuilding](README.md#rebuilding).

macOS and Linux XPU validation use hosts with tools and SDKs already installed.
These jobs check builds and runtime behavior, but do not establish that the
prerequisite instructions are complete for a newly provisioned machine.

Root-preset configuration, unit tests, library checks, and render tests provide
different kinds of evidence. Studio RATS validation is separate.

**Implementation:** [Container build script](scripts/ci-container-build.sh),
[prerequisite installer](scripts/install-rocky9-prerequisites.sh), and
[profile validation script](scripts/validate-regular-profile.sh).

<a id="b030"></a>
### B030: Community CI workspaces and concurrency

The maintainer-operated validation jobs use a persistent, branch-specific work directory
under `build-recipe-validation/`, separate from studio CI workspaces. Each run
replaces only its managed checkout with the requested commit, including submodules
and Git LFS assets.

Build outputs remain available for incremental runs. Clean removes the selected
profile's CI-managed build state, dependency and Release installations, context,
and logs; it preserves cached sources, downloads, other profiles, and developer
Debug installations.

The workspace helper encodes branch names into build-tool-compatible directory
names and checks repository ownership, ref collisions, and symlinks before
replacing or deleting managed paths. Keep these safeguards when changing workspace
handling.

Regular and Houdini validation run under one workflow-level concurrency group to
prevent separate runs from replacing a checkout while another build uses it.
Selected profile jobs can still run in parallel within a run.

The default Actions workspace must remain available for Actions tooling, but
community jobs must not clear studio files or caches stored there.

**Implementation:** [Workspace helper](scripts/prepare-ci-workspace.py) and
[workspace regression tests](tests/test_build_contracts.py).

<a id="b031"></a>
### B031: Rez alignment and intentional pin differences

Community profiles follow the corresponding studio Rez variants where practical,
but use upstream source releases and may intentionally select different versions.
Rez is required only for the maintainer sync tool, not for community builds.

The sync tool translates supported studio version conventions into upstream
versions before comparing pins. Document intentional differences beside the pin
using `# override: Rez has <version>; <reason>`. This lets the tool accept a known
difference while flagging it for review when the resolved Rez version changes.

Review proposed updates before applying them. The tool updates mapped version pins
and supported archive checksums; it does not verify that the resulting dependency
stack builds successfully. Dependencies outside its mappings remain manually
maintained.

**Implementation:** [Rez sync tool](tools/rez_pin_sync.py),
[CY2025 profile](profiles/vfx2025.cmake),
[CY2026 profile](profiles/vfx2026.cmake), and
[Rez-sync instructions](#optional-compare-pins-with-studio-rez).

<a id="b032"></a>
### B032: Older dependency CMake policy compatibility

Some dependencies still declare compatibility with very old CMake behavior that
CMake 4 no longer supports. The shared dependency helper passes
`CMAKE_POLICY_VERSION_MINIMUM=3.5` to CMake-based dependencies so they can configure
without patching those declarations individually.

This tells CMake to use at least its version 3.5 policy behavior; it does not select
the CMake executable or guarantee that an older dependency works with every newer
CMake release. Build validation remains necessary.

Revisit this workaround when upgrading dependencies, and remove it once all
supported versions declare a sufficient policy version themselves.

**Implementation:** [Dependency helper](cmake/MoonrayDep.cmake).

<a id="b033"></a>
### B033: Rocky compiler, package, and portability baseline

**Choose the compiler for your profile.** CY2025 uses Rocky 9's standard GCC 11
compiler. CY2026 uses GCC 14, which you must enable in every terminal used to build
MoonRay. The [Rocky build guide](Rocky9/README.md#select-the-compiler) provides the
commands. Configuration rejects compilers older than the profile requires.

**Installing a compiler does not select it.** The
[prerequisite installer](scripts/install-rocky9-prerequisites.sh), run during
[host preparation](Rocky9/README.md#2-prepare-the-host-and-source), installs GCC 14
alongside the other build tools--even for CY2025. Follow the guide's
compiler-selection step afterward to choose the compiler your profile needs.

**The installer changes system packages without asking for confirmation.** It
enables additional package repositories and can replace conflicting packages,
such as `curl-minimal`. Review it before running it on a machine used for other work.

**Builds made on Rocky 9 are not necessarily usable on older Linux systems.**
Matching the VFX Reference Platform's dependency versions does not change Rocky's
underlying system libraries. Rocky 9 uses glibc 2.34, which is newer than the
platform's 2.28 baseline.

Revisit this guidance when changing supported Linux distributions or compilers.

**Implementation:** [CY2025 profile](profiles/vfx2025.cmake),
[CY2026 profile](profiles/vfx2026.cmake), [compiler checks](cmake/checks.cmake), and
[dependency-context template](cmake/moonray-context.cmake.in).

<a id="b034"></a>
### B034: OIDN CPU and GPU support

Open Image Denoise (OIDN) removes noise from rendered images. Its CPU/GPU support
is configured separately from MoonRay's rendering support.

On Linux, the recipe enables OIDN's CUDA support only for XPU profiles, using the
profile's CUDA toolkit. CPU-only profiles disable it. The other GPU backends,
SYCL and HIP, are disabled for all Linux profiles.

On macOS, the recipe leaves device selection to OIDN's own defaults. Review those
defaults when upgrading OIDN rather than assuming they remain unchanged.

OIDN also requires its own ISPC compiler, as explained in [B001](#b001). Building a
GPU backend makes it available; it does not by itself verify GPU denoising at
runtime.

**Implementation:** [OIDN recipe](recipes/oidn.cmake) and
[Linux XPU requirements](#b008).

<a id="b035"></a>
### B035: Excluding legacy Qt applications

The community recipes and development presets set `BUILD_QT_APPS=OFF` so users do
not need Qt. This excludes the original Qt-based MoonRay GUI and `arras_render`,
a lightweight example Arras client.

The replacement MoonRay GUI (`moonray_gui_v2`, also built as `moonray_gui` when the
original is absent) uses Dear ImGui, GLFW, and OpenGL rather than Qt. It remains
available with this option disabled. GPU rendering is also unaffected.

GLFW is built into each profile's dependency installation. On Rocky it uses X11,
with development headers supplied by the prerequisite installer; native Wayland
support is disabled. On macOS it uses Cocoa.

**Implementation:** [MoonRay recipe](recipes/moonray.cmake),
[GLFW recipe](recipes/glfw.cmake),
[root development presets](../CMakePresets.json),
[MoonRay subprojects](../moonray/CMakeLists.txt),
[GUI applications](../moonray/moonray_gui/cmd/CMakeLists.txt), and
[Arras subprojects](../arras/CMakeLists.txt).

<a id="b036"></a>
### B036: Prevent pthread flags leaking into ISPC

The `-pthread` option enables threading support for C/C++ compilation, but ISPC
does not accept it. If CMake passes this option to ISPC, the build fails.

The root CMake configuration sets `THREADS_HAVE_PTHREAD_ARG=FALSE` to prevent
CMake's thread-discovery logic from adding that option automatically. C/C++
targets that need it receive it through their compiler-specific settings instead.
This does not disable MoonRay's multithreading.

Revisit this workaround when changing the ISPC integration or CMake thread
handling. Any replacement must preserve C/C++ threading support without passing
unsupported options to ISPC.

**Implementation:** [Root CMake configuration](../CMakeLists.txt) and
[MoonRay compiler options](../moonray/moonray/cmake/MoonrayCompileOptions.cmake).

<a id="b037"></a>
### B037: Discover TBB before MKL

The root CMake configuration locates TBB, the threading library, before configuring
MoonRay's subprojects. This makes TBB available when those subprojects look for
Intel's Math Kernel Library (MKL).

This ordering works around problems with MKL's own TBB discovery. The existing
code comment does not identify which versions were affected, so do not assume the
workaround is obsolete solely because dependencies have been upgraded.

Before removing or moving this step, verify configurations that use MKL; a
successful build without MKL would not exercise the original problem.

**Implementation:** [Root CMake configuration](../CMakeLists.txt).

<a id="b039"></a>
### B039: Testing MoonRay inside Houdini

A successful build does not prove Houdini can load and use MoonRay. The shared
smoke test runs a small render using Houdini's Python interpreter (`hython`) and
bundled USD, with the installed Houdini-specific MoonRay environment.

The test explicitly loads the MoonRay plugin and confirms that MoonRay, not a
fallback renderer, is selected. It runs the requested rendering modes in separate
processes, removes old output images, and requires each render to succeed and
produce a nonempty image. macOS validation covers scalar, vectorized, auto, and
Metal XPU modes. The experimental Rocky check uses scalar, vectorized, and auto.

**Check the libraries actually loaded.** Optional loader diagnostics inspect the
running process after rendering. With SDK-TBB enforcement enabled, the check
requires exactly one copy each of TBB and its memory allocator, both from
Houdini's SDK. Unexpected copies or failed inspection fail the check. Keep these
diagnostics and enforcement enabled in macOS runtime validation. Linux records
`/proc/self/maps` and reports TBB paths and duplicate copies, without imposing
the macOS SDK-only policy until Linux runtime compatibility is established.

These tests require a Houdini runtime license. They check rendering without
opening the Houdini GUI; they do not verify interactive Solaris use, Houdini
digital assets, image quality, or libraries loaded by separate Arras workers.
Successful Rocky Houdini runtime validation is still pending.

**Implementation:** [shared test wrapper](scripts/smoke-test-houdini.sh),
[Python render test](scripts/smoke-test-houdini.py),
[loader probe](scripts/probe-houdini-loader.py),
[Houdini setup template](../scripts/macOS/setupHoudini.sh.in), and
[test scene](../testdata/sphere.usd).

<a id="b040"></a>
### B040: Rocky Houdini builds without a runtime license

The experimental `rocky9-vfx2025-houdini21` profile builds against Houdini's
development files without launching Houdini or checking out a runtime license.
It uses GCC 11 and Houdini's bundled USD and Python development files, including
its ordinary Python interpreter rather than `hython`.

CMake checks the SDK's version and required files and reads library dependency
information directly from the installed binaries. It also checks Houdini's C++
binary-compatibility setting and applies the matching `_GLIBCXX_USE_CXX11_ABI=1`
definition when compiling MoonRay.

**Building successfully is not proof of runtime compatibility.** Validation covers
building, installation, MoonRay unit tests, and root-preset configuration.
Successful licensed runtime testing remains necessary, including checking whether
Houdini and MoonRay load compatible TBB libraries.

Selecting `rocky9_vfx2025_houdini21` in the internal validation workflow
automatically runs a time-limited license preflight as the runner account, before
configuration and building. If a license is available, it renders through the
shared wrapper and uploads images and logs. Exit code 3 is SideFX's documented
[`UT_Exit::EXIT_LICENSE_ERROR`](https://www.sidefx.com/docs/hdk/_u_t___exit_8h_source.html#l00047):
failure to obtain or verify an appropriate product license. For that code, the
workflow warns, continues build validation, and reports skipped runtime checks in
the job summary, regardless of diagnostic wording. Successful probes must return zero
and print the explicit marker from the Python check. Unrecognized failures,
timeouts, and failed renders fail the job; do not use blanket `continue-on-error`.
The probe logs both output and exit status. It briefly acquires and releases a
license; losing availability before rendering is still a render failure.

With `clean` off, existing outputs are
preserved but configuration and incremental building still run; this is not a
runtime-only workflow. Use the wrapper directly to test an existing installation
without rebuilding. Keep license configuration on the host, not in the repository.

The experimental [runtime helper](../scripts/Rocky9/setupHoudini.sh.in) has
[shell-fixture tests](tests/test_runtime_setup.py) for environment setup without
launching Houdini. These do not extend the runtime validation scope above.

When adopting a new Houdini SDK, use the Linux SDK inspection script to review its
headers, libraries, and compiler information. The script does not launch Houdini.
Do not assume that an SDK's compiler requirements match the profile simply because
both carry the same VFX Reference Platform year.

**Implementation:** [Linux SDK probe](scripts/probe-houdini-linux.sh),
[Houdini configuration](cmake/Houdini.cmake),
[USD adapter](cmake/houdini-pxrConfig.cmake.in),
[dependency-context template](cmake/moonray-context.cmake.in), and
[Rocky Houdini instructions](Rocky9/README.md#houdini-21-experimental).
