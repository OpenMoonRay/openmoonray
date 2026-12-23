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

### Bare-runner + manual Docker orchestration

`build-moonray.yml` runs on a bare `ubuntu-latest` runner rather than using
a job-level `container:` directive. A "Start build container" step
explicitly `docker pull`s the `aswf/ci-moonray` image and starts it as a
long-lived background container (`docker run -d ... sleep infinity`), with
the checkout's parent directory and a host ccache directory bind-mounted
in. Every subsequent build/test step runs via `.github/ci-scripts/ci-exec.bash`,
a thin wrapper around `docker exec` that forwards a fixed set of env vars
into the container. A final `if: always()` step stops and removes the
container.

This exists so a host-level disk-cleanup step
(`ci-free-disk-space-host.bash`) can run *before* the image is pulled —
impossible under the old `container:` approach, since GitHub Actions
auto-pulls that image before any of the job's own steps run. See the
`img-host-runner-disk-budget` entry below for the full story.

Because `BUILD_DIR`/`INSTALL_DIR` are defined (in `CMakeCIPresets.json`) as
siblings of the checkout directory, bind-mounting the checkout's *parent*
directory at an identical host/container path means build outputs are
directly visible to both the host (for `actions/upload-artifact`, disk-usage
diagnostics, `*.o` pruning) and the container (for the actual compiler/
ctest/cmake invocations) with no path-translation logic needed anywhere.

Two env vars reflect this split:
- `HOST_CCACHE_DIR` — a host path (`$RUNNER_TEMP/ccache`), bind-mounted to
  the container's `/opt/ccache` (`$CCACHE_DIR` inside the container).
  `actions/cache/restore` and `/save` target this host path.
- `RENDER_OUTPUT_DIR` — inside the bind-mounted parent directory, used by
  the smoke-test scripts instead of `/tmp` (the container's own `/tmp` is
  not visible to the host, unlike under the old `container:` model, so
  `actions/upload-artifact` needs renders written somewhere bind-mounted).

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
| `img-missing-system-libs` | Install missing system dependencies (`ci-install-missing-deps.bash`) | `dnf install`s `cppunit-devel`, `libglvnd-devel`, `blosc-devel`, `libtiff-devel`, `giflib-devel`, `freetype-devel`, `ccache` | These libs aren't present in the `aswf/ci-moonray` image, but MoonRay links against them | The image ships them by default — re-check after each image bump; not true as of `2025.11`/`2026.9` |
| `img-stale-conan-paths` | Fix Conan artifacts in deployed cmake files (`ci-fix-conan-artifacts.bash`) | Rewrites stale `/opt/conan_home/...` absolute paths (baked in at image-build time) to `/usr/local` in every deployed `.cmake` file, including `pxrConfig.cmake` | The image's Conan packages were built against a different path than where they're actually deployed at `/usr/local` | The image's Conan deploy step stops baking in build-time absolute paths — confirmed still needed as of `2025.11`/`2026.9` |
| `img-opensubdiv-global-targets` | `CMAKE_FIND_PACKAGE_TARGETS_GLOBAL=ON` (`CMakeCIPresets.json`, base preset) | Forces all `find_package()` imported targets to be `GLOBAL`, since OpenSubdiv's targets aren't declared `GLOBAL` by default | Without it, OpenSubdiv's imported targets aren't visible outside the directory scope `find_package()` was called in | OpenSubdiv's own CMake config declares its targets `GLOBAL` |
| `img-host-runner-disk-budget` | Bare-runner + manual Docker orchestration (`build-moonray.yml`, `ci-free-disk-space-host.bash`, `ci-start-container.bash`) | Removes the job-level `container:` directive in favor of running on a bare runner and manually `docker pull`/`run`/`exec`ing the image, so a host-level cleanup step can reclaim preinstalled-tool disk space before the image is pulled | GitHub-hosted runners only guarantee ~14GB free disk, which erodes further over each runner image's lifecycle; the `aswf/ci-moonray:2026` image alone is >11GB decompressed, intermittently exhausting that budget before our own steps even start | GitHub significantly raises the guaranteed free-disk floor on standard runners, or `aswf-docker` shrinks `ci-moonray` images enough that this margin stops mattering — neither has happened yet |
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

## Infrastructure issue: CY2026 disk space (resolved via bare-runner rewrite)

**Problem (historical):** the CY2026 job used to intermittently fail before
any of our own steps ran at all — the job died at GitHub's automatic
"Initialize containers" step with the runner's own worker process crashing
(`System.IO.IOException: No space left on device`, writing its own
diagnostic log). None of our in-job disk-cleanup steps got a chance to run,
because this happened while GitHub was still pulling/unpacking the
`aswf/ci-moonray` image, before our workflow's own steps started.

**Root cause:** GitHub-hosted `ubuntu-latest` runners only *guarantee*
14GB of free disk — the real free space is highest when a runner image is
first released and shrinks over that image's lifecycle as more
preinstalled tools accumulate (confirmed directly by GitHub's own
maintainers: [actions/runner-images#13528](https://github.com/actions/runner-images/issues/13528)).
The runner's root filesystem is ~72-73GB total, of which the OS and
preinstalled software already consume ~59GB, leaving that ~14GB. The
`aswf/ci-moonray:2026` image alone is >11GB once decompressed on disk, so
it can consume most or all of that remaining budget by itself, before our
build even starts. This isn't unique to us — several other ASWF projects
(OpenImageIO, `aswf-docker`'s own CI) have hit the identical failure mode
against their own large VFX-Platform images.

The `aswf/ci-moonray` images aren't unusually bloated — `:2026`'s LLVM/clang
toolchain already uses combined shared libraries (`libLLVM.so`,
`libclang-cpp.so`) rather than large statically-linked CLI tools — but
upstream `aswf-docker` is actively shrinking images further (e.g. a newer
`clang20.3`-based foundation layer, trimming build-time Conan caches from
image layers), so this may also shrink further on a future image bump.

**Fix implemented:** see `img-host-runner-disk-budget` in the workaround
table above and the "Bare-runner + manual Docker orchestration" section
earlier in this document — `ci.yml`/`build-moonray.yml` no longer use a
job-level `container:` directive, so `ci-free-disk-space-host.bash` can run
on the bare host and reclaim tens of GB of preinstalled tooling (`/usr/share/dotnet`,
Android SDK, GHC, CodeQL cache, etc.) *before* the `aswf/ci-moonray` image
is ever pulled.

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
| `validate_community_profiles.yml` | Manual-dispatch validation of the community build profiles on provisioned runners (DWA-internal; only tested on internal Rocky 9 hosts and one Mac, not yet validated on default GitHub-hosted runners); has its own `B0NN` code scheme documented in `building/MAINTAINERS.md`, unrelated to the `IMG-`/`MR-`/`B-` codes above |
