# Building MoonRay on Rocky Linux 9

Build MoonRay on Rocky Linux 9 (x86_64), either as a standalone renderer or against
Houdini's SDK. For an overview of profiles, presets, and directory layout, see
[Building MoonRay](../README.md).

## 1. Choose a profile

| Profile | Rendering / integration | Compiler |
|---|---|---|
| `rocky9-vfx2026` | Standalone CPU | GCC 14 |
| `rocky9-vfx2026-xpu` | Standalone CPU + CUDA/OptiX XPU | GCC 14 |
| `rocky9-vfx2025` | Standalone CPU | GCC 11 |
| `rocky9-vfx2025-xpu` | Standalone CPU + CUDA/OptiX XPU | GCC 11 |
| `rocky9-vfx2025-houdini21` | Houdini 21, experimental; runtime unvalidated | GCC 11 |

The year selects the VFX Reference Platform dependency baseline. CPU profiles need
neither CUDA nor Houdini. XPU and Houdini prerequisites are listed with their
configuration commands below.

## 2. Prepare the host and source

The commands and runtime setup below work in Bash or Zsh. Install Git and Git LFS,
then clone MoonRay with its submodules and LFS assets:

```bash
sudo dnf install -y git git-lfs
git lfs install
git clone --recurse-submodules https://github.com/OpenMoonRay/openmoonray.git
cd openmoonray
```

**Run all remaining commands from this checkout root.** Install the host build tools:

```bash
sudo bash building/scripts/install-rocky9-prerequisites.sh
export MOONRAY_WORK_ROOT="$HOME/moonray-work"
```

The [installer](../scripts/install-rocky9-prerequisites.sh) enables EPEL/CRB and may
replace `curl-minimal` with full `curl`; review it before running on an existing
development host. Legacy system `tbb-devel` headers conflict with OpenUSD, so
configuration rejects them if present.

Choose any work-directory location outside the checkout. The build creates its
subdirectories, and multiple profiles can share the same work root.

### Select the compiler

For **CY2026**, enable GCC 14 in every shell used to configure or build:

```bash
source /opt/rh/gcc-toolset-14/enable
export CC=gcc
export CXX=g++
```

For **CY2025**, including Houdini, use Rocky 9's GCC 11:

```bash
export CC=/usr/bin/gcc
export CXX=/usr/bin/g++
```

## 3. Configure and build

Run **one** of the following configuration blocks. Each sets `profile`, which is
also used by the build and runtime commands.

### Standalone CPU

Set `profile` to `rocky9-vfx2026` or `rocky9-vfx2025`, matching your compiler:

```bash
profile=rocky9-vfx2026
cmake -S building --preset "$profile" \
    -B "$MOONRAY_WORK_ROOT/build/$profile" \
    -DMOONRAY_WORK_ROOT="$MOONRAY_WORK_ROOT"
```

### Standalone CUDA/OptiX XPU

XPU requires an NVIDIA GPU and compatible driver, CUDA toolkit 12.8, and OptiX 7.6 SDK
headers. CUDA 12.8 requires driver 570 or newer. The OptiX SDK requires an NVIDIA
developer login and cannot be redistributed; only its `include/` directory is needed.

The default CUDA location is `/usr/local/cuda-12.8`. For another location, add
`-DCUDAToolkit_ROOT=<CUDA-install-directory>` to the command below. Set `OPTIX_ROOT`
to the SDK directory containing `include/optix.h`.

Choose `rocky9-vfx2026-xpu` or `rocky9-vfx2025-xpu`, matching your compiler:

```bash
profile=rocky9-vfx2026-xpu
cmake -S building --preset "$profile" \
    -B "$MOONRAY_WORK_ROOT/build/$profile" \
    -DMOONRAY_WORK_ROOT="$MOONRAY_WORK_ROOT" \
    -DOPTIX_ROOT=/opt/optix-7.6.0
```

### Houdini 21 (experimental)

Install a Houdini 21.0 build that includes Python 3.11, USD 0.25.5 or newer, and
their development files. These come bundled with Houdini; no separate USD
installation is needed. This profile has been built against Houdini 21.0.762.
Set the SDK path to your installation and use GCC 11:

```bash
profile=rocky9-vfx2025-houdini21
export HOUDINI_INSTALL_DIR=/opt/hfs21.0.762
cmake -S building --preset "$profile" \
    -B "$MOONRAY_WORK_ROOT/build/$profile" \
    -DMOONRAY_WORK_ROOT="$MOONRAY_WORK_ROOT" \
    -DHOUDINI_INSTALL_DIR="$HOUDINI_INSTALL_DIR"
```

Compilation does not require a Houdini license; running inside Houdini does.
**Houdini runtime use is not validated on Rocky 9.**
An experimental environment helper is available after installation;
see [Experimental Houdini environment setup](#experimental-houdini-environment-setup).

### Build the selected profile

After configuration succeeds:

```bash
cmake --build "$MOONRAY_WORK_ROOT/build/$profile" --target moonray
```

This downloads and builds dependencies, builds and installs MoonRay, and runs its
unit tests. MoonRay is installed to
`$MOONRAY_WORK_ROOT/install/${profile}-moonray-release/`.

## 4. Run a standalone build

Skip this section for the Houdini profile. Check the installation by
rendering the supplied MoonRay and USD scenes:

```bash
bash building/scripts/smoke-test.sh \
    "$MOONRAY_WORK_ROOT/install/${profile}-moonray-release" \
    "renders/$profile" scalar vectorized auto
```

For an XPU profile, append `xpu` to the mode list. Images are written to
`renders/<profile>/`. The script sets up its own runtime environment.

To use MoonRay directly in your shell:

```bash
source "$MOONRAY_WORK_ROOT/install/${profile}-moonray-release/scripts/setup.sh"
```

## 5. Rebuild

To resume an interrupted build or rebuild after MoonRay source changes, repeat:

```bash
cmake --build "$MOONRAY_WORK_ROOT/build/$profile" --target moonray
```

Keep the same work root, profile, and compiler settings in subsequent shells.
Build logs are under `$MOONRAY_WORK_ROOT/logs/$profile/`.

### Optional development presets

For a direct MoonRay-only build, use the matching root preset from the checkout
root. It reuses installed dependencies but compiles MoonRay in a separate build
directory:

```bash
cmake --preset "${profile}-release"
cmake --build --preset "${profile}-release"
```

This updates the same Release installation as the superbuild. Standalone CPU
profiles also provide `-debug` presets, which install separately. See
[why and when to use root presets](../README.md#two-sets-of-cmake-presets).

### Clean rebuilds

After dependency or toolchain changes, you may need to clean the profile before
configuring again. Stop builds and applications using that profile, then remove
these directories beneath `MOONRAY_WORK_ROOT`:

```text
build/<profile>/
build-moonray/<profile>-release/
install/<profile>-deps/
install/<profile>-moonray-release/
install/<profile>-moonray-debug/     If present
context/<profile>/
src/<profile>/
```

Also remove any matching development build directories in `openmoonray/build/`.
Keep `downloads/` and other profiles. Reconfigure and build using the steps above;
CMake's ordinary `clean` target alone does not reset the dependency installation.

## Experimental Houdini environment setup

Runtime validation is pending; the maintainers hope to validate this setup in the
near future.

After building and installing `rocky9-vfx2025-houdini21`, use a fresh Bash shell
with `MOONRAY_WORK_ROOT` set. Initialize the same Houdini SDK used for the build,
then source the installed helper, not the standalone `scripts/setup.sh`:

```bash
export HOUDINI_INSTALL_DIR=/opt/hfs21.0.762
cd "$HOUDINI_INSTALL_DIR"
source ./houdini_setup
source "$MOONRAY_WORK_ROOT/install/rocky9-vfx2025-houdini21-moonray-release/scripts/Rocky9/setupHoudini.sh"
```

The helper adds MoonRay's discovery paths without changing Houdini's Python or
library-loader settings.

### Licensed headless smoke test

The shared macOS/Linux smoke-test wrapper can exercise this experimental setup.
Use a fresh Bash shell with the same work root and SDK, and run from the checkout
root. First confirm that `hython` can acquire a license, without needing a MoonRay
installation:

```bash
export HOUDINI_INSTALL_DIR=/opt/hfs21.0.762
timeout --kill-after=10s 60s bash building/scripts/smoke-test-houdini.sh --check-license
```

Then test the installed plugin in separate scalar, vectorized, and auto processes:

```bash
profile=rocky9-vfx2025-houdini21
export HOUDINI_LOADER_DIAGNOSTICS_DIR="$MOONRAY_WORK_ROOT/logs/$profile/loader"
bash building/scripts/smoke-test-houdini.sh \
    "$MOONRAY_WORK_ROOT/install/${profile}-moonray-release" \
    "renders/$profile" scalar vectorized auto
```

This profile does not enable XPU. Each render must explicitly select MoonRay and
produce a fresh, nonempty image. Loader diagnostics save `/proc/self/maps` and
the loaded TBB paths after each successful render; review these for conflicting
libraries. The initial Linux check reports TBB selection without requiring all
copies to come from Houdini. These checks do not validate image quality or
interactive Solaris use, and successful licensed validation is still pending.
