# Building MoonRay on macOS

Build MoonRay on Apple silicon Macs running macOS 14 or later. For an overview of
profiles, presets, and directory layout, see [Building MoonRay](../README.md).

## 1. Choose a profile

| Profile | Rendering / integration |
|---|---|
| `macos-vfx2026` | CY2026 standalone CPU + Metal XPU |
| `macos-vfx2025` | CY2025 standalone CPU + Metal XPU |
| `macos-vfx2025-houdini21` | CY2025 Houdini 21, CPU + Metal XPU |

The year selects the VFX Reference Platform dependency baseline. Metal XPU is
included automatically; there is no separate macOS XPU preset. Standalone profiles
do not require Houdini.

## 2. Prepare the host and source

Install the full **Xcode** application and complete its first-launch setup.
Command Line Tools alone are not sufficient: MoonRay uses Xcode to build its Metal
shaders. Select your Xcode installation:

```bash
sudo xcode-select --switch /Applications/Xcode.app/Contents/Developer
```

On macOS 26, also install the Metal toolchain:

```bash
xcodebuild -downloadComponent MetalToolchain
```

Install **CMake 3.24 or newer** and **Git LFS**, and make sure both are on `PATH`.
For example, if you use [Homebrew](https://brew.sh/):

```bash
brew install cmake git-lfs
```

The superbuild supplies MoonRay's dependency libraries; you do not need to install
them through Homebrew.

The commands and runtime setup below work in Bash or Zsh. Clone MoonRay with its
submodules and LFS assets:

```bash
git lfs install
git clone --recurse-submodules https://github.com/OpenMoonRay/openmoonray.git
cd openmoonray
export MOONRAY_WORK_ROOT="$HOME/moonray-work"
```

**Run all remaining commands from this checkout root.** Choose any work-directory
location outside the checkout. The build creates its subdirectories; standalone
and Houdini profiles can share the same work root.

## 3. Configure and build

Run **one** of the following configuration blocks. Each sets `profile`, which is
also used by the build and runtime commands.

### Standalone

Choose `macos-vfx2026` or `macos-vfx2025`:

```bash
profile=macos-vfx2026
cmake -S building --preset "$profile" \
    -B "$MOONRAY_WORK_ROOT/build/$profile" \
    -DMOONRAY_WORK_ROOT="$MOONRAY_WORK_ROOT"
```

### Houdini 21

Install an Apple silicon build of Houdini 21.0 with Python 3.11 and USD 0.25.5 or
newer. This profile has been validated with Houdini 21.0.833. It uses Houdini's USD,
Python, and TBB SDKs rather than standalone USD.

```bash
profile=macos-vfx2025-houdini21
export HOUDINI_INSTALL_DIR=/Applications/Houdini/Houdini21.0.833
cmake -S building --preset "$profile" \
    -B "$MOONRAY_WORK_ROOT/build/$profile" \
    -DMOONRAY_WORK_ROOT="$MOONRAY_WORK_ROOT" \
    -DHOUDINI_INSTALL_DIR="$HOUDINI_INSTALL_DIR"
```

Adjust `HOUDINI_INSTALL_DIR` to your installation. Compilation does not require a
Houdini license; launching Houdini and running the Houdini render check do.

### Build the selected profile

After configuration succeeds:

```bash
cmake --build "$MOONRAY_WORK_ROOT/build/$profile" --target moonray
```

This downloads and builds dependencies, builds and installs MoonRay, and runs its
unit tests. MoonRay is installed to
`$MOONRAY_WORK_ROOT/install/${profile}-moonray-release/`.

## 4. Run MoonRay

Follow the section matching your build.

### Standalone

Check the installation by rendering the supplied MoonRay and USD scenes:

```bash
bash building/scripts/smoke-test.sh \
    "$MOONRAY_WORK_ROOT/install/${profile}-moonray-release" \
    "renders/$profile" scalar vectorized auto xpu
```

Images are written to `renders/<profile>/`. The script sets up its own runtime
environment. To use MoonRay directly in your shell:

```bash
source "$MOONRAY_WORK_ROOT/install/${profile}-moonray-release/scripts/setup.sh"
```

### Houdini 21

Use a fresh shell without a standalone MoonRay environment. Set the work root
and Houdini location used for your build:

```bash
export MOONRAY_WORK_ROOT="$HOME/moonray-work"
export HOUDINI_INSTALL_DIR=/Applications/Houdini/Houdini21.0.833
profile=macos-vfx2025-houdini21
```

From the checkout root, run the headless plugin and rendering check with a working
Houdini runtime license:

```bash
bash building/scripts/smoke-test-houdini.sh \
    "$MOONRAY_WORK_ROOT/install/${profile}-moonray-release" \
    "renders/$profile" scalar vectorized auto xpu
```

This checks plugin loading and rendering, not image quality or Solaris UI behavior.
To launch Houdini interactively with MoonRay:

```bash
source "$MOONRAY_WORK_ROOT/install/${profile}-moonray-release/scripts/macOS/setupHoudini.sh"
"$HOUDINI_INSTALL_DIR/Houdini FX 21.0.833.app/Contents/MacOS/houdini"
```

Adjust the application name if your Houdini build differs, and launch from this
terminal so it inherits the environment. Source **only `setupHoudini.sh`**, not the
standalone `scripts/setup.sh`; the Houdini script handles the shared setup itself.
If setup reports inherited `DYLD_LIBRARY_PATH` or `DYLD_FALLBACK_LIBRARY_PATH`
overrides, explicitly unset them and retry:

```bash
unset DYLD_LIBRARY_PATH DYLD_FALLBACK_LIBRARY_PATH
```

## 5. Rebuild

To resume an interrupted build or rebuild after MoonRay source changes, repeat:

```bash
cmake --build "$MOONRAY_WORK_ROOT/build/$profile" --target moonray
```

Keep the same work root and profile in subsequent shells. Build logs are under
`$MOONRAY_WORK_ROOT/logs/$profile/`.

### Optional development presets

For a direct MoonRay-only build, use the matching root preset from the checkout
root. It reuses installed dependencies but compiles MoonRay in a separate build
directory:

```bash
cmake --preset "${profile}-release"
cmake --build --preset "${profile}-release"
```

This updates the same Release installation as the superbuild. Standalone profiles
also provide `-debug` presets, which install separately. See
[why and when to use root presets](../README.md#two-sets-of-cmake-presets).

### Clean rebuilds

After dependency or SDK changes, you may need to clean the profile before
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
