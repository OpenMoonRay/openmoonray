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

## Known infrastructure issue: CY2026 runs out of disk space

**Problem:** the CY2026 job intermittently fails before any of our own steps
run at all — the job dies at GitHub's automatic "Initialize containers"
step with the runner's own worker process crashing
(`System.IO.IOException: No space left on device`, writing its own
diagnostic log). None of our in-job disk-cleanup steps get a chance to run,
because this happens while GitHub is still pulling/unpacking the
`aswf/ci-moonray` image, before our workflow's own steps start.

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
image layers), so this may partially self-resolve on a future image bump.

**Why our existing "Free disk space" steps don't help:** they run inside
the already-started container, after the image has already been pulled —
too late to free up the host-level space (preinstalled `dotnet`, Android
SDK, Haskell, Swift, Julia, browsers, etc.) that the image pull itself
competes with.

**Proposed fix (not yet implemented):** drop the job-level `container:`
directive and run on a bare `ubuntu-latest` runner instead, mirroring the
pattern `aswf-docker`'s own CI and OpenImageIO already use for this exact
problem:

1. Run a host-level cleanup step first (`apt-get remove` large preinstalled
   packages, `docker system prune -a`) — reclaims tens of GB that's
   currently locked away before the image is ever pulled.
2. Explicitly `docker pull` the image and start it as a long-lived
   container (`docker run -d ... sleep infinity`), with the workspace
   bind-mounted in.
3. Rewrite every build/test step to run via `docker exec` into that
   container instead of relying on GitHub's automatic container-step
   execution.
4. Add an `if: always()` cleanup step to stop/remove the container at the
   end of the job.

This keeps per-step granularity and `continue-on-error` (needed by the
Sanitizer variant), at the cost of rewriting every step's `run:` block to
go through `docker exec`, and taking on manual env var/working-directory/
container-lifecycle management that `container:` currently provides for
free. It's a real rewrite, not a small patch — tracked as a likely-needed
follow-up rather than something to defer indefinitely, since the
underlying disk budget is shrinking across the whole GitHub-hosted-runner
fleet, not just for us.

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
