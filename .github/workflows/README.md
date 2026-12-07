# GitHub Actions workflows

This directory contains the MoonRay project's GitHub Actions workflows.
This document explains what each workflow does, and tracks every active
**workaround** embedded in the CI workflows — so a maintainer can find out
*why* a workaround exists and *when it's safe to remove* without having to
dig through commit history or old session notes.

## The CI matrix: `ci.yml` + `build-moonray.yml`

`ci.yml` is the main, public-facing build/test workflow. It defines one job
per CI variant (e.g. "CY2025 Release", "CY2026 Release"), each of which
calls the reusable `build-moonray.yml` workflow with a different
`aswf_version` (which `aswf/ci-moonray` image tag to build against) and
`cmake_preset` (which preset in `CMakeCIPresets.json` to configure with).

`build-moonray.yml` holds the actual build steps (checkout, configure,
build, unit tests, install, smoke tests) once, shared by every variant.

- **Trigger:** `workflow_dispatch` only (no automatic `pull_request`
  trigger yet — see note in `ci.yml`).
- **Fast targeted iteration:** the `variant` dispatch input lets you run
  just one variant instead of the full matrix, e.g.:
  ```
  gh workflow run ci.yml -f variant=aswf-ci-2025-debug
  ```
- **Image tags are floating** (`aswf/ci-moonray:2025`, not a pinned patch
  version like `:2025.11`) — new image releases are picked up automatically
  on the next run, with no workflow change required.

### Known, accepted limitations (not workarounds — nothing to "fix" here)

- **CY2025 clang**: the USD hydra smoke test is skipped
  (`skip_hd_smoke_test: true`). The container's USD is built with gcc; a
  clang-compiled `libhydramoonray.so` has an ABI mismatch with it at
  runtime. Root fix requires a clang-built USD in the image — out of this
  project's control.
- **CY2025 Sanitizer**: same hydra-smoke-test skip, for the same gcc/clang
  USD ABI reason.
- **CY2025 Debug**: unit tests, Install, and both smoke tests are skipped
  (`skip_smoke_tests: true`). GitHub-hosted runners' 4 vCPUs make several
  tests hang/timeout-prone in a Debug build; this job's only purpose is
  confirming the code builds in Debug.

## Workaround naming scheme

Every workaround step is tagged with a short descriptive slug in a
`# Workaround: <slug>` comment, so it can be found again by grepping the
workflow files. Each slug starts with a prefix identifying where the real
fix belongs:

| Prefix | Meaning | Where the real fix belongs |
|---|---|---|
| `img-` | **Image**-side issue — something missing, broken, or stale in the `aswf/ci-moonray` container image itself | Upstream `aswf-docker` repo |
| `mr-` | **MoonRay**-source-side issue — something that needs a real code/config fix in `openmoonray` or one of its submodules | `openmoonray` or the relevant submodule |
| `bug-` | A specific, named bug, mostly found via the Sanitizer job | Varies — see each entry below |

## Active workarounds

| Slug | Step (file) | What | Why | Safe to remove when... |
|---|---|---|---|---|
| `img-missing-system-libs` | Install missing system dependencies (`build-moonray.yml`) | `dnf install`s `cppunit-devel`, `libglvnd-devel`, `blosc-devel`, `libtiff-devel`, `giflib-devel`, `freetype-devel`, `ccache` | These libs aren't present in the `aswf/ci-moonray` image, but MoonRay links against them | The image ships them by default — re-check after each image bump; not true as of `2025.11`/`2026.9` |
| `img-stale-conan-paths` | Fix Conan artifacts in deployed cmake files (`build-moonray.yml`) | Rewrites stale `/opt/conan_home/...` absolute paths (baked in at image-build time) to `/usr/local` in every deployed `.cmake` file, including `pxrConfig.cmake` | The image's Conan packages were built against a different path than where they're actually deployed at `/usr/local` | The image's Conan deploy step stops baking in build-time absolute paths — confirmed still needed as of `2025.11`/`2026.9` |
| `img-opensubdiv-global-targets` | `CMAKE_FIND_PACKAGE_TARGETS_GLOBAL=ON` (`CMakeCIPresets.json`, base preset) | Forces all `find_package()` imported targets to be `GLOBAL`, since OpenSubdiv's targets aren't declared `GLOBAL` by default | Without it, OpenSubdiv's imported targets aren't visible outside the directory scope `find_package()` was called in | OpenSubdiv's own CMake config declares its targets `GLOBAL` |
| `mr-usd26-ndr-removed` | Patch moonray for USD 26+ NDR removal (`build-moonray.yml`) | Disables the `moonray_sdr_plugins` subdirectory when USD ≥ 26.0 is detected at configure time | USD 26.x removed the standalone `ndr/` component that `moonray_sdr_plugins` depends on | `moonray_sdr_plugins` is ported to USD's newer SDR API — **a real, complete port already exists internally** (DWA fork); exporting it via PR removes this entirely |
| `mr-findtbb-cmake4-compat` | `CMAKE_POLICY_VERSION_MINIMUM=3.5` (`CMakeCIPresets.json`, 2026+ presets) | CMake policy-compatibility escape hatch | `moonray`'s `FindTBB.cmake` declares `cmake_minimum_required(VERSION 3.1)`, which CMake 4.x rejects outright | `FindTBB.cmake`'s own `cmake_minimum_required()` is bumped — **already fixed internally** (DWA fork); a small, low-risk PR removes this |
| `bug-hvd-validate-ub` | `continue-on-error` on Build, Install, Unit tests, and both Smoke-test steps, only for the `aswf-ci-2025-sanitizer` preset (`build-moonray.yml`) | Lets the Sanitizer job finish green overall while the real failures stay fully visible/uncovered in each step's logs | A pre-existing, pervasive null-pointer-offset UB in the `HVD_VALIDATE` macro (`scene_rdl2`) fires as a hard UBSan abort under this preset. Deferred rather than fixed, by explicit decision — filed as **JIRA MOONRAY-6241** | `HVD_VALIDATE`'s UB is fixed for real in `scene_rdl2` (tracked by MOONRAY-6241) |

A few other steps look workaround-shaped but aren't — documented inline in
`build-moonray.yml` rather than here, since they're load-bearing plumbing,
not bugs being papered over:

- **"Export CMake dep paths"** — exports `*_ROOT`/`*_DIR` env vars for
  Conan-deployed packages that don't land at a standard `find_package()`
  location. Legitimate configuration, not a bug workaround.
- **"Free disk space" steps** (tool-cache removal, `*.o` pruning) — disk
  budget management for GitHub-hosted runners, not a correctness issue.
- **Unity builds were tried and reverted** (see the comment in
  `.github/ci-scripts/ci-configure.bash`) — this codebase has
  anonymous-namespace symbol collisions across `.cc` files that unity
  builds can't tolerate. Noted as history, not an active workaround.

## Other workflows in this directory

These predate/are separate from the `ci.yml`/`build-moonray.yml` pair above
and are largely DWA-internal (guarded by `if: github.repository_owner ==
'dwanim'`), not part of the public MoonRay CI:

| File | Purpose |
|---|---|
| `OnMerge.yml` | Post-merge automation (DWA-internal) |
| `SubmoduleUpdate.yml` | Propagates submodule updates and triggers downstream CI/RATS (DWA-internal) |
| `harmony_cd.yml` | Triggers the internal Harmony pipeline CD/rez release (DWA-internal) |
| `mac_CI_rats.yml` | macOS/M3 CI + RATS, run on internally provisioned hosts (DWA-internal; see `building/MAINTAINERS.md#b029`) |
| `validate_community_profiles.yml` | Manual-dispatch validation of the community build profiles on provisioned runners; has its own `B0NN` code scheme documented in `building/MAINTAINERS.md`, unrelated to the `IMG-`/`MR-`/`B-` codes above |
