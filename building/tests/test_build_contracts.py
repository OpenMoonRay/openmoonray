"""Fast build-maintenance checks; no SDKs, downloads or third-party Python packages."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shlex
import shutil
import ssl
import subprocess
import tarfile
import tempfile
import textwrap
import unittest
from unittest.mock import patch


REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "workspace", REPO / "building/scripts/prepare-ci-workspace.py"
)
workspace = importlib.util.module_from_spec(spec)
spec.loader.exec_module(workspace)


def presets(path):
    return json.loads((REPO / path).read_text())


class PresetContracts(unittest.TestCase):
    def test_root_presets_share_dependencies_and_separate_configurations(self):
        application = presets("CMakePresets.json")
        configure = {item["name"]: item for item in application["configurePresets"]}
        builds = {item["name"]: item for item in application["buildPresets"]}
        self.assertEqual(configure["moonray-base"]["binaryDir"], "${sourceDir}/build/${presetName}")
        for name, item in configure.items():
            if item.get("hidden"):
                continue
            with self.subTest(preset=name):
                profile, configuration = name.rsplit("-", 1)
                self.assertIn(configuration, ("release", "debug"))
                variables = item["cacheVariables"]
                self.assertEqual(
                    variables["MOONRAY_DEPENDENCY_CONTEXT"],
                    f"$env{{MOONRAY_WORK_ROOT}}/context/{profile}/moonray-context.cmake",
                )
                self.assertEqual(
                    variables["CMAKE_INSTALL_PREFIX"],
                    f"$env{{MOONRAY_WORK_ROOT}}/install/{profile}-moonray-{configuration}",
                )
                self.assertEqual(builds[name]["targets"], ["install"])

    def test_profile_and_root_presets_agree(self):
        dependencies = presets("building/CMakePresets.json")["configurePresets"]
        application = presets("CMakePresets.json")
        configure = {item["name"]: item for item in application["configurePresets"]}
        builds = {item["name"]: item for item in application["buildPresets"]}
        for item in dependencies:
            if item.get("hidden"):
                continue
            profile = item["name"]
            with self.subTest(profile=profile):
                variables = item["cacheVariables"]
                self.assertEqual(variables["MOONRAY_PROFILE"], profile)
                if "MOONRAY_PROFILE_FILE" in variables:
                    self.assertTrue(
                        (REPO / "building/profiles" / variables["MOONRAY_PROFILE_FILE"]).is_file()
                    )
                release = profile + "-release"
                root_variables = configure[release]["cacheVariables"]
                self.assertEqual(
                    root_variables["MOONRAY_DEPENDENCY_CONTEXT"],
                    f"$env{{MOONRAY_WORK_ROOT}}/context/{profile}/moonray-context.cmake",
                )
                self.assertEqual(
                    root_variables["CMAKE_INSTALL_PREFIX"],
                    f"$env{{MOONRAY_WORK_ROOT}}/install/{profile}-moonray-release",
                )
                self.assertEqual(builds[release]["configurePreset"], release)
                self.assertIn("install", builds[release]["targets"])

class RezPinSyncContracts(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.profile = Path(temporary.name) / "profile.cmake"
        spec = importlib.util.spec_from_file_location(
            "rez_pin_sync", REPO / "building/tools/rez_pin_sync.py",
        )
        self.tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.tool)

    def test_exact_override_preserves_pin_and_checksum(self):
        for suffix in ("; reason", ", reason", " (studio package); reason", ""):
            with self.subTest(suffix=suffix):
                original = (
                    f"set(LIBUUID_VERSION 1.0.3) # override: Rez has 1.0.0.0{suffix}\n"
                    "set(LIBUUID_SHA256 original-checksum)\n"
                )
                self.profile.write_text(original)
                with contextlib.redirect_stdout(io.StringIO()), patch.object(
                    self.tool, "sha256_of",
                ) as download:
                    self.assertFalse(self.tool.sync(self.profile, {"uuid": "1.0.0.0"}, True))
                download.assert_not_called()
                self.assertEqual(self.profile.read_text(), original)

    def test_version_prefixes_are_reported_as_drift(self):
        for recorded, resolved in (
            ("1.0.0.0", "1.0.0"),
            ("1.0.10", "1.0.1"),
            ("1.0.0", "1.0.0.0"),
            ("1.0.0rc1", "1.0.0"),
        ):
            with self.subTest(recorded=recorded, resolved=resolved):
                original = f"set(LIBUUID_VERSION 1.0.3) # override: Rez has {recorded}; reason\n"
                self.profile.write_text(original)
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    self.assertTrue(self.tool.sync(self.profile, {"uuid": resolved}, False))
                self.assertIn("DIFFERS", output.getvalue())
                self.assertEqual(self.profile.read_text(), original)

    def test_update_replaces_expired_override_and_checksum(self):
        self.profile.write_text(
            "set(LIBUUID_VERSION 1.0.3) # override: Rez has 1.0.0.0, studio version\n"
            "set(LIBUUID_SHA256 original-checksum)\n"
        )
        with contextlib.redirect_stdout(io.StringIO()), patch.object(
            self.tool, "sha256_of", return_value="updated-checksum",
        ) as download:
            self.assertTrue(self.tool.sync(self.profile, {"uuid": "1.0.0"}, True))
        download.assert_called_once_with(
            "https://downloads.sourceforge.net/project/libuuid/libuuid-1.0.0.tar.gz",
        )
        self.assertEqual(self.profile.read_text(),
                         "set(LIBUUID_VERSION 1.0.0)\nset(LIBUUID_SHA256 updated-checksum)\n")


class HoudiniRuntimeContracts(unittest.TestCase):
    def make_wrapper_fixture(self, system):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        sdk = root / "Houdini SDK"
        hfs = sdk / "Frameworks/Houdini.framework/Versions/Current/Resources" if system == "Darwin" else sdk
        (hfs / "bin").mkdir(parents=True)
        (sdk / "houdini_setup").write_text('export HFS="$PWD"\nexport PYTHONPATH=sdk-python\n')
        hython = hfs / "bin/hython"
        hython.write_text(textwrap.dedent("""\
            #!/usr/bin/env python3
            import json
            import os
            from pathlib import Path
            import sys
            with open(os.environ["HYTHON_CALLS"], "a") as log:
                log.write(json.dumps({"args": sys.argv[1:], "env": dict(os.environ)}) + "\\n")
            if sys.argv[1] == "-c":
                sys.exit(int(os.environ.get("LICENSE_STATUS", "0")))
            if os.environ.get("FAIL_MODE") == os.environ["HDMOONRAY_EXEC_MODE"]:
                sys.exit(1)
            Path(sys.argv[3]).write_text("fresh render")
            """))
        hython.chmod(0o755)
        tools = root / "tools"
        tools.mkdir()
        uname = tools / "uname"
        uname.write_text(f"#!/bin/sh\nprintf '%s\\n' {shlex.quote(system)}\n")
        uname.chmod(0o755)
        install = root / "MoonRay install"
        helper = install / "scripts" / ("macOS" if system == "Darwin" else "Rocky9") / "setupHoudini.sh"
        helper.parent.mkdir(parents=True)
        helper.write_text('export MOONRAY_HELPER_SOURCED=1\n')
        env = {
            **os.environ, "PATH": str(tools) + os.pathsep + os.environ["PATH"],
            "HOUDINI_INSTALL_DIR": str(sdk), "HYTHON_CALLS": str(root / "calls.jsonl"),
            "HOUDINI_LOADER_DIAGNOSTICS_DIR": str(root / "loader reports"),
        }
        return root, hfs, install, env

    def test_shared_wrapper_selects_sdk_and_helper_and_rejects_stale_renders(self):
        for system in ("Darwin", "Linux"):
            with self.subTest(system=system):
                root, hfs, install, env = self.make_wrapper_fixture(system)
                output = root / "render output"
                output.mkdir()
                for mode in ("scalar", "vectorized", "auto"):
                    (output / f"hdMoonray-houdini-{mode}.png").write_text("stale render")
                result = subprocess.run(
                    ["bash", str(REPO / "building/scripts/smoke-test-houdini.sh"),
                     str(install), str(output), "scalar", "vectorized", "auto"],
                    env={**env, "FAIL_MODE": "vectorized"}, capture_output=True, text=True,
                )
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertFalse((output / "hdMoonray-houdini-vectorized.png").exists())
                for mode in ("scalar", "auto"):
                    self.assertEqual((output / f"hdMoonray-houdini-{mode}.png").read_text(), "fresh render")
                calls = [json.loads(line) for line in (root / "calls.jsonl").read_text().splitlines()]
                self.assertEqual([call["env"]["HDMOONRAY_EXEC_MODE"] for call in calls],
                                 ["scalar", "vectorized", "auto"])
                for call in calls:
                    self.assertEqual(call["env"]["HFS"], str(hfs))
                    self.assertEqual(call["env"]["MOONRAY_INSTALL_DIR"], str(install))
                    self.assertEqual(call["env"]["MOONRAY_HELPER_SOURCED"], "1")
                    self.assertEqual(call["env"]["PYTHONPATH"], "sdk-python")
                    self.assertEqual(call["args"][-2:], [
                        "--loader-diagnostics-dir",
                        str(root / "loader reports" / call["env"]["HDMOONRAY_EXEC_MODE"]),
                    ])
                success = subprocess.run(
                    ["bash", str(REPO / "building/scripts/smoke-test-houdini.sh"),
                     str(install), str(output), "scalar", "vectorized", "auto",
                     *(["xpu"] if system == "Darwin" else [])],
                    env=env, capture_output=True, text=True,
                )
                self.assertEqual(success.returncode, 0, success.stdout + success.stderr)
                self.assertEqual((output / "hdMoonray-houdini-vectorized.png").read_text(), "fresh render")
                if system == "Darwin":
                    self.assertEqual((output / "hdMoonray-houdini-xpu.png").read_text(), "fresh render")

    def test_license_preflight_needs_no_moonray_install_and_propagates_failure(self):
        for system in ("Darwin", "Linux"):
            with self.subTest(system=system):
                root, hfs, install, env = self.make_wrapper_fixture(system)
                shutil.rmtree(install)
                for status in (0, 7):
                    result = subprocess.run(
                        ["bash", str(REPO / "building/scripts/smoke-test-houdini.sh"), "--check-license"],
                        env={**env, "LICENSE_STATUS": str(status)}, capture_output=True, text=True,
                    )
                    self.assertEqual(result.returncode, status, result.stdout + result.stderr)
                calls = [json.loads(line) for line in (root / "calls.jsonl").read_text().splitlines()]
                self.assertEqual(len(calls), 2)
                for call in calls:
                    self.assertEqual(call["args"][0], "-c")
                    self.assertIn("hou.licenseCategory()", call["args"][1])
                    self.assertIn("MOONRAY_HOUDINI_LICENSE_AVAILABLE", call["args"][1])
                    self.assertEqual(call["env"]["HFS"], str(hfs))
                    self.assertNotIn("MOONRAY_HELPER_SOURCED", call["env"])

    def test_macos_helper_only_overrides_houdini_specific_paths(self):
        helper = (REPO / "scripts/macOS/setupHoudini.sh.in").read_text()
        common_setup = (REPO / "scripts/setup.sh.in").read_text()
        for variable in ("MOONRAY_CLASS_PATH", "ARRAS_SESSION_PATH", "PXR_PLUGINPATH_NAME"):
            with self.subTest(variable=variable):
                self.assertRegex(common_setup, rf"(?m)^export {variable}=")
                self.assertNotRegex(helper, rf"(?m)^export {variable}=")
        self.assertIn('export RDL2_DSO_PATH="${omr_install_dir}/rdl2dso.proxy:${omr_install_dir}/rdl2dso"', helper)
        self.assertIn('export HOUDINI_PATH=', helper)
        self.assertIn('old_pythonpath="${PYTHONPATH:-}"', helper)
        self.assertIn('export PYTHONPATH="${old_pythonpath}"', helper)
        self.assertIn('DYLD_LIBRARY_PATH', helper)
        self.assertIn('DYLD_FALLBACK_LIBRARY_PATH', helper)


class HoudiniLoaderContracts(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        spec = importlib.util.spec_from_file_location(
            "houdini_loader", REPO / "building/scripts/probe-houdini-loader.py",
        )
        self.probe = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.probe)

    def record(self, system, paths, enforce=True):
        if system == "Linux":
            output = "".join(
                f"1000-2000 r-xp 00000000 08:01 123 {path}\n" for path in paths
            )
        else:
            output = "".join(f"__TEXT 1000-2000 [ 4K] r-x/rwx SM=COW {path}\n" for path in paths)
        with patch.object(self.probe.platform, "system", return_value=system), \
                patch.object(self.probe, "inspect", return_value=output), \
                patch.object(Path, "read_text", return_value=output), \
                patch.dict(os.environ, {
                    "HOUDINI_INSTALL_DIR": str(self.root / "Houdini SDK"),
                    "HOUDINI_REQUIRE_SDK_TBB": "1" if enforce else "0",
                }), contextlib.redirect_stdout(io.StringIO()) as report:
            self.probe.record_runtime(self.root / "diagnostics")
        return report.getvalue()

    def test_runtime_maps_deduplicate_segments_and_preserve_spaced_paths(self):
        for system, directory, suffix, report in (
            ("Linux", "dsolib", ".so.12.12", "proc-maps.txt"),
            ("Darwin", "Frameworks/Houdini.framework/Libraries", ".12.dylib", "vmmap.txt"),
        ):
            with self.subTest(system=system):
                libraries = self.root / "Houdini SDK" / directory
                paths = [str(libraries / (name + suffix)) for name in ("libtbb", "libtbbmalloc")]
                self.record(system, [paths[0], paths[0], paths[1], "/usr/lib/libunrelated.so"])
                self.assertEqual((self.root / "diagnostics/tbb-loaded.txt").read_text().splitlines(),
                                 sorted(paths))
                self.assertTrue((self.root / "diagnostics" / report).is_file())

    def test_linux_reports_duplicates_and_enforces_sdk_origin_only_when_requested(self):
        sdk = self.root / "Houdini SDK/dsolib"
        paths = [str(sdk / "libtbb.so.12"), str(sdk / "libtbbmalloc.so.2"),
                 str(self.root / "other/libtbb.so.12")]
        self.assertIn("Multiple libtbb.", self.record("Linux", paths, enforce=False))
        with self.assertRaisesRegex(RuntimeError, "Non-Houdini TBB libraries"):
            self.record("Linux", paths)

    def test_missing_tbb_fails_with_raw_maps_preserved(self):
        with self.assertRaisesRegex(RuntimeError, "No TBB libraries"):
            self.record("Linux", ["/usr/lib/libunrelated.so"], enforce=False)
        self.assertIn("libunrelated.so", (self.root / "diagnostics/proc-maps.txt").read_text())


class HoudiniSDKContracts(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()

    def make_sdk(self, platform):
        self.executed = self.base / platform / "interpreter-executed"
        self.install = self.base / platform / "Houdini SDK"
        if platform == "Darwin":
            framework = self.install / "Frameworks/Houdini.framework"
            self.sdk_root = framework / "Versions/Current/Resources"
            libraries = framework / "Libraries"
            python_root = self.install / "Frameworks/Python.framework/Versions/3.11"
            self.python_include = python_root / "include/python3.11"
            suffix = ".dylib"
        else:
            self.sdk_root = self.install
            libraries = self.install / "dsolib"
            python_root = self.install / "python"
            self.python_include = self.sdk_root / "toolkit/include/python3.11"
            suffix = ".so"
        self.python_library = python_root / f"lib/libpython3.11{suffix}"
        self.interpreter = python_root / "bin/python3.11"
        self.config = self.sdk_root / "toolkit/cmake/HoudiniConfig.cmake"
        self.usd_header = self.sdk_root / "toolkit/include/pxr/pxr.h"
        self.python_header = self.python_include / "patchlevel.h"
        files = {
            self.config: 'set(_houdini_defines VERSION="21.0.833";_GLIBCXX_USE_CXX11_ABI=1)\n',
            self.usd_header: (
                "#define PXR_MAJOR_VERSION 0\n"
                "#define PXR_MINOR_VERSION 25\n"
                "#define PXR_PATCH_VERSION 5\n"
            ),
            self.python_header: '#define PY_VERSION "3.11.7"\n',
            self.python_include / "Python.h": "",
            self.python_include / "pyconfig.h": "",
            self.python_library: "",
        }
        for component in ("ar", "ndr", "usd", "sdr", "hd", "usdImaging"):
            files[libraries / f"libpxr_{component}{suffix}"] = ""
        if platform == "Darwin":
            files[self.sdk_root / "toolkit/include/tbb/tbb.h"] = ""
            files[self.sdk_root / "toolkit/include/oneapi/tbb/version.h"] = (
                "#define TBB_VERSION_MAJOR 2021\n"
                "#define TBB_VERSION_MINOR 12\n"
                "#define TBB_VERSION_PATCH 0\n"
                "#define TBB_INTERFACE_VERSION 12120\n"
            )
            for component in ("tbb", "tbbmalloc", "tbbmalloc_proxy"):
                files[libraries / f"lib{component}.dylib"] = ""
            files[self.config] = 'set(_houdini_defines VERSION="21.0.833";H_PYTHON_VERSION=3.11)\n'
        for path, text in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        for executable in (self.interpreter, self.sdk_root / "bin/hython"):
            executable.parent.mkdir(parents=True, exist_ok=True)
            executable.write_text(
                f"#!/bin/sh\nprintf invoked > {shlex.quote(str(self.executed))}\nexit 91\n"
            )
            executable.chmod(0o755)
        self.script = self.base / platform / "configure.cmake"
        self.selected = self.base / platform / "selected-python"
        self.work = self.base / platform / "work"
        self.script.write_text(textwrap.dedent(f"""\
            cmake_minimum_required(VERSION 3.24)
            set(CMAKE_SYSTEM_NAME "{platform}")
            set(APPLE {"TRUE" if platform == "Darwin" else "FALSE"})
            set(MOONRAY_USE_HOUDINI_USD ON)
            set(MOONRAY_REFERENCE_PLATFORM CY2025)
            set(HOUDINI_INSTALL_DIR "{self.install}")
            set(MOONRAY_BUILDING_DIR "{REPO}/building")
            set(MOONRAY_WORK_ROOT "{self.work}")
            set(MOONRAY_PREFIX "{self.work}/install")
            set(MOONRAY_PROFILE test)
            include("{REPO}/building/cmake/Houdini.cmake")
            moonray_configure_houdini_usd()
            file(WRITE "{self.selected}"
              "${{MOONRAY_HOUDINI_PYTHON_EXECUTABLE}}\\n"
              "${{MOONRAY_HOUDINI_PYTHON_INCLUDE_DIR}}\\n"
              "${{MOONRAY_HOUDINI_PYTHON_LIBRARY}}\\n")
        """))

    def configure_sdk(self):
        return subprocess.run(
            ["cmake", "-P", str(self.script)], capture_output=True, text=True,
        )

    def test_sdk_configuration_does_not_execute_python(self):
        for platform in ("Darwin", "Linux"):
            with self.subTest(platform=platform):
                self.make_sdk(platform)
                result = self.configure_sdk()
                self.assertFalse(self.executed.exists(), "SDK configuration executed an interpreter")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(self.selected.read_text().splitlines(), [
                    str(self.interpreter), str(self.python_include), str(self.python_library),
                ])
                config = (self.work / "context/test/houdini-pxr/pxrConfig.cmake").read_text()
                self.assertIn('set(pxr_VERSION "0.25.5")', config)
                self.assertIn("set(PXR_VERSION 2505)", config)

    def test_sdk_metadata_rejects_incompatible_versions(self):
        for platform in ("Darwin", "Linux"):
            self.make_sdk(platform)
            for path, old, new, message in (
                (self.config, "21.0.833", "20.5.999", "Expected Houdini 21.0"),
                (self.usd_header, "PXR_PATCH_VERSION 5", "PXR_PATCH_VERSION 4", "too old"),
                (self.python_header, "3.11.7", "3.10.7", "Expected Houdini Python 3.11"),
            ):
                with self.subTest(platform=platform, metadata=path.name):
                    original = path.read_text()
                    path.write_text(original.replace(old, new))
                    result = self.configure_sdk()
                    path.write_text(original)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(message, result.stdout + result.stderr)

    def test_linux_sdk_still_requires_cxx11_abi(self):
        self.make_sdk("Linux")
        self.config.write_text(self.config.read_text().replace(
            "_GLIBCXX_USE_CXX11_ABI=1", "_GLIBCXX_USE_CXX11_ABI=0",
        ))
        result = self.configure_sdk()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("_GLIBCXX_USE_CXX11_ABI=1", result.stdout + result.stderr)


class WorkspaceContracts(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        (self.base / "_temp").mkdir()
        self.env = self.base / "env"
        environment = patch.dict(os.environ, {
            "RUNNER_TEMP": str(self.base / "_temp"),
            "GITHUB_WORKSPACE": str(self.base / "openmoonray/openmoonray"),
            "GITHUB_ENV": str(self.env),
            "GITHUB_REF": "refs/heads/owner/Build",
            "GITHUB_REPOSITORY": "owner/repo",
        })
        environment.start()
        self.addCleanup(environment.stop)
        self.root = self.base / "build-recipe-validation/owner_2FBuild"
        stdout = contextlib.redirect_stdout(io.StringIO())
        stdout.__enter__()
        self.addCleanup(stdout.__exit__, None, None, None)

    def test_encoding_is_safe_and_collision_free(self):
        names = [
            "owner/Build", "owner_2FBuild", "owner%2FBuild", "owner~2FBuild",
            "../escape", ".", "é", "lower", "LOWER", "_ref-refs/tags/release",
        ]
        encoded = [workspace.branch_directory("refs/heads/" + name) for name in names]
        encoded.append(workspace.branch_directory("refs/tags/release"))
        self.assertEqual(len(encoded), len(set(encoded)))
        self.assertEqual(encoded[0], "owner_2FBuild")
        for name in encoded:
            self.assertRegex(name, r"^[A-Za-z0-9_-]+$")

    def test_clean_is_profile_scoped(self):
        profile = "newos-vfx2030-variant"
        workspace.prepare(profile, False)
        targets = [
            f"build/{profile}", f"build/{profile}-preset-check",
            f"build-moonray/{profile}-release", f"install/{profile}-deps",
            f"install/{profile}-moonray-release", f"context/{profile}", f"logs/{profile}",
        ]
        retained = [
            "src/" + profile, "downloads", "install/other-profile-deps",
            f"install/{profile}-moonray-debug",
            f"build-moonray/{profile}", f"install/{profile}", f"install/{profile}-moonray",
        ]
        for relative in targets + retained:
            target = self.root / relative
            target.mkdir(parents=True)
            (target / "sentinel").touch()
        workspace.prepare(profile, False)
        self.assertTrue(all((self.root / target / "sentinel").exists() for target in targets))
        workspace.prepare(profile, True)
        self.assertTrue(all(not (self.root / target).exists() for target in targets))
        self.assertTrue(all((self.root / target / "sentinel").exists() for target in retained))
        self.assertIn(f"MOONRAY_WORK_ROOT={self.root}\n", self.env.read_text())
        self.assertNotIn("MOONRAY_ROOT=", self.env.read_text())
        self.assertIn(f"MOONRAY_CI_PROFILE={profile}\n", self.env.read_text())

    def test_repository_and_ref_collisions_fail(self):
        workspace.prepare("profile", False)
        for marker, value, message in (
            (".repository", "another/repo\n", "another repository"),
            (".ref", "refs/heads/owner/build\n", "ref collision"),
        ):
            path = self.root / marker
            original = path.read_text()
            path.write_text(value)
            with self.assertRaisesRegex(RuntimeError, message):
                workspace.prepare("profile", True)
            path.write_text(original)

    def test_symlinks_are_not_followed(self):
        workspace.prepare("profile", False)
        outside = self.base / "outside"
        outside.mkdir()
        sentinel = outside / "sentinel"
        sentinel.touch()
        for relative in (
            "install", "install/profile-deps", "install/profile-moonray-release",
            "build-moonray/profile-release", ".repository", ".ref",
        ):
            with self.subTest(path=relative):
                target = self.root / relative
                original = target.read_text() if target.is_file() else None
                if original is not None:
                    target.unlink()
                target.parent.mkdir(parents=True, exist_ok=True)
                target.symlink_to(outside, target_is_directory=True)
                with self.assertRaisesRegex(RuntimeError, "symlink"):
                    workspace.prepare("profile", True)
                self.assertTrue(sentinel.exists())
                target.unlink()
                if original is not None:
                    target.write_text(original)

    def test_invalid_inputs_fail_before_creating_workspace(self):
        for profile in ("", ".", "..", "../escape", "/absolute", "nested/name", "a\nB=c"):
            with self.subTest(profile=profile), self.assertRaisesRegex(ValueError, "Unsafe"):
                workspace.prepare(profile, True)
        for ref in ("refs/heads/", "refs/heads/" + "x" * 241):
            with patch.dict(os.environ, GITHUB_REF=ref), self.assertRaises(ValueError):
                workspace.prepare("profile", True)
        self.assertFalse(self.root.parent.exists())

    def test_workspace_roots_cannot_be_symlinks(self):
        outside = self.base / "outside"
        outside.mkdir()
        for target in (self.root.parent, self.root):
            with self.subTest(path=target):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.symlink_to(outside, target_is_directory=True)
                with self.assertRaisesRegex(RuntimeError, "symlink"):
                    workspace.prepare("profile", True)
                target.unlink()

    def test_actions_workspace_is_only_created_or_left_untouched(self):
        workspace.prepare("profile", False)
        self.assertTrue(Path(os.environ["GITHUB_WORKSPACE"]).is_dir())
        sentinel = Path(os.environ["GITHUB_WORKSPACE"]) / "studio-dependency-cache"
        sentinel.touch()
        workspace.prepare("profile", False)
        self.assertTrue(sentinel.exists())

    def test_actions_workspace_symlink_is_rejected(self):
        action_workspace = Path(os.environ["GITHUB_WORKSPACE"])
        action_workspace.parent.mkdir(parents=True)
        target = self.base / "studio-target"
        target.mkdir()
        sentinel = target / "cache"
        sentinel.touch()
        action_workspace.symlink_to(target, target_is_directory=True)
        with self.assertRaisesRegex(RuntimeError, "Actions workspace.*symlink"):
            workspace.prepare("profile", False)
        self.assertTrue(sentinel.exists())
        action_workspace.unlink()

    def test_checkout_is_isolated_and_uses_exact_commit(self):
        studio = self.base / "openmoonray/openmoonray"
        studio.mkdir(parents=True)
        sentinel = studio / "studio-dependency-cache"
        sentinel.touch()
        legacy = self.base / "moonray-builds/old-root"
        legacy.mkdir(parents=True)
        (legacy / "sentinel").touch()
        workspace.prepare("profile", False)
        checkout = self.root / "checkout"
        checkout.mkdir()
        (checkout / "old-file").touch()
        with patch.dict(os.environ, GH_TOKEN="fixture-token", GITHUB_SHA="abc123"), \
                patch.object(workspace.subprocess, "run") as run:
            workspace.prepare("profile", False, checkout=True)
        self.assertFalse((checkout / "old-file").exists())
        self.assertTrue(sentinel.exists())
        self.assertTrue((legacy / "sentinel").exists())
        commands = [call.args[0] for call in run.call_args_list]
        self.assertEqual(commands, [
            ["git", "clone", "--no-checkout", "https://github.com/owner/repo.git", str(checkout)],
            ["git", "-C", str(checkout), "lfs", "install", "--local"],
            ["git", "-C", str(checkout), "checkout", "--detach", "abc123"],
            ["git", "-C", str(checkout), "submodule", "update", "--init", "--recursive"],
        ])
        for call in run.call_args_list:
            self.assertTrue(call.kwargs["check"])
            self.assertNotIn("fixture-token", " ".join(call.args[0]))
        self.assertIn(f"MOONRAY_CHECKOUT={checkout}\n", self.env.read_text())

    def test_checkout_symlink_and_clone_failure_are_explicit(self):
        workspace.prepare("profile", False)
        outside = self.base / "studio"
        outside.mkdir()
        sentinel = outside / "sentinel"
        sentinel.touch()
        checkout = self.root / "checkout"
        checkout.symlink_to(outside, target_is_directory=True)
        with patch.dict(os.environ, GH_TOKEN="fixture-token", GITHUB_SHA="abc123"):
            with self.assertRaisesRegex(RuntimeError, "symlink"):
                workspace.prepare("profile", False, checkout=True)
            self.assertTrue(sentinel.exists())
            checkout.unlink()
            with patch.object(workspace.subprocess, "run", side_effect=subprocess.CalledProcessError(1, ["git"])):
                with self.assertRaises(subprocess.CalledProcessError):
                    workspace.prepare("profile", False, checkout=True)


@unittest.skipUnless(shutil.which("cmake"), "CMake is required for build-state checks")
class BuildStateContracts(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.source = self.base / "source"
        self.build = self.base / "build"
        self.root = self.base / "work"
        for folder in ("cmake", "recipes", "patches", "profiles"):
            (self.source / folder).mkdir(parents=True)
        shutil.copy2(
            REPO / "building/cmake/BuildState.cmake", self.source / "cmake/BuildState.cmake"
        )
        (self.source / "profiles/pins.cmake").write_text("set(VERSION 1)\n")
        (self.source / "recipes/example.cmake").write_text("# recipe\n")
        (self.source / "CMakeLists.txt").write_text(textwrap.dedent("""\
            cmake_minimum_required(VERSION 3.23.1)
            project(StateContract NONE)
            set(MOONRAY_BUILDING_DIR "${CMAKE_CURRENT_SOURCE_DIR}")
            set(MOONRAY_PROFILE test-profile)
            set(MOONRAY_PROFILE_FILE pins.cmake)
            set(MOONRAY_PREFIX "${MOONRAY_WORK_ROOT}/install/${MOONRAY_PROFILE}-deps")
            include(cmake/BuildState.cmake)
            moonray_check_build_state(fingerprint)
            file(MAKE_DIRECTORY "${MOONRAY_WORK_ROOT}/context/${MOONRAY_PROFILE}")
            file(WRITE "${MOONRAY_WORK_ROOT}/context/${MOONRAY_PROFILE}/build-state.sha256"
              "${fingerprint}\\n")
        """))
        self.marker = self.root / "context/test-profile/build-state.sha256"

    def configure(self, *args):
        return subprocess.run(
            ["cmake", "-S", str(self.source), "-B", str(self.build),
             f"-DMOONRAY_WORK_ROOT={self.root}", *args],
            capture_output=True, text=True,
        )

    def assert_configures(self, *args):
        result = self.configure(*args)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def assert_stale(self, *args):
        previous = self.marker.read_text() if self.marker.exists() else None
        result = self.configure(*args)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Refusing to reuse potentially stale dependencies", result.stderr)
        if previous is not None:
            self.assertEqual(self.marker.read_text(), previous)

    def test_unchanged_definitions_resume(self):
        self.assert_configures()
        (self.source / "README.md").write_text("Documentation changes are not build inputs")
        (self.source / "profiles/other-year.cmake").write_text("set(VERSION 2)")
        self.assert_configures("-DMOONRAY_JOBS=3")

    def test_changed_build_inputs_reject_reuse(self):
        for relative in ("profiles/pins.cmake", "recipes/example.cmake", "patches/new.patch"):
            with self.subTest(path=relative):
                path = self.source / relative
                previous = path.read_text() if path.exists() else None
                self.assert_configures()
                path.write_text("changed\n")
                self.assert_stale()
                if previous is None:
                    path.unlink()
                else:
                    path.write_text(previous)

    def test_changed_toolchain_rejects_reuse(self):
        self.assert_configures()
        self.assert_stale("-DCMAKE_CXX_COMPILER_VERSION=99")

    def test_build_rechecks_changed_inputs(self):
        self.assert_configures()
        (self.source / "recipes/example.cmake").write_text("# changed recipe\n")
        result = subprocess.run(
            ["cmake", "--build", str(self.build)], capture_output=True, text=True
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Refusing to reuse potentially stale dependencies", result.stdout + result.stderr)

    def test_legacy_install_requires_clean(self):
        (self.root / "install/test-profile-deps").mkdir(parents=True)
        self.assert_stale()
        self.assertFalse(self.marker.exists())

    def test_old_layout_install_is_not_reused_or_deleted(self):
        old_prefix = self.root / "install/test-profile"
        old_prefix.mkdir(parents=True)
        sentinel = old_prefix / "sentinel"
        sentinel.touch()
        self.assert_configures()
        self.assertTrue(sentinel.exists())

    def test_old_layout_fingerprint_requires_clean(self):
        self.marker.parent.mkdir(parents=True)
        self.marker.write_text("old-layout-fingerprint\n")
        self.assert_stale()

    def test_legacy_stamps_require_clean(self):
        (self.build / "stamp").mkdir(parents=True)
        self.assert_stale()

    def test_clean_allows_reconfigure_and_retains_cached_sources(self):
        self.assert_configures()
        cached = self.root / "src/test-profile/example"
        cached.mkdir(parents=True)
        (cached / "sentinel").touch()
        (self.source / "recipes/example.cmake").write_text("# updated recipe\n")
        self.assert_stale()
        shutil.rmtree(self.build)
        shutil.rmtree(self.marker.parent)
        self.assert_configures()
        self.assertTrue((cached / "sentinel").exists())

    def test_sdk_metadata_and_selection_changes_reject_reuse(self):
        sdk = self.base / "houdini"
        header = sdk / "toolkit/include/pxr/pxr.h"
        header.parent.mkdir(parents=True)
        header.write_text("#define PXR_VERSION 2505\n")
        selection = ("-DMOONRAY_USE_HOUDINI_USD=ON", f"-DHOUDINI_INSTALL_DIR={sdk}")
        self.assert_configures(*selection)
        self.assert_configures(*selection)
        header.write_text("#define PXR_VERSION 2605\n")
        self.assert_stale(*selection)

    def test_sdk_path_change_rejects_reuse(self):
        sdk = self.base / "sdk-one"
        sdk.mkdir()
        self.assert_configures("-DMOONRAY_USE_HOUDINI_USD=ON", f"-DHOUDINI_INSTALL_DIR={sdk}")
        other = self.base / "sdk-two"
        other.mkdir()
        self.assert_stale("-DMOONRAY_USE_HOUDINI_USD=ON", f"-DHOUDINI_INSTALL_DIR={other}")

    def test_macos_sdk_selection_and_metadata_reject_reuse(self):
        project = self.source / "CMakeLists.txt"
        project.write_text(project.read_text().replace(
            "project(StateContract NONE)",
            "set(CMAKE_SYSTEM_NAME Linux)\nproject(StateContract NONE)",
        ).replace(
            "include(cmake/BuildState.cmake)",
            "set(APPLE TRUE)\ninclude(cmake/BuildState.cmake)",
        ))
        sdk = self.base / "macOS.sdk"
        sdk.mkdir()
        metadata = sdk / "SDKSettings.json"
        metadata.write_text('{"Version": "26.0"}')
        selection = f"-DCMAKE_OSX_SYSROOT={sdk}"
        self.assert_configures(selection)
        metadata.write_text('{"Version": "26.1"}')
        self.assert_stale(selection)
        metadata.write_text('{"Version": "26.0"}')
        other = self.base / "other.sdk"
        other.mkdir()
        shutil.copy2(metadata, other / metadata.name)
        self.assert_stale(f"-DCMAKE_OSX_SYSROOT={other}")

    def test_fresh_download_stamps_reset_cached_in_source_builds(self):
        payload = self.base / "payload"
        payload.mkdir()
        (payload / "input").write_text("original")
        archive = self.base / "source.tar.gz"
        with tarfile.open(archive, "w:gz") as output:
            output.add(payload, arcname="example")
        project = self.base / "external-project"
        project.mkdir()
        cached = self.root / "src/test-profile/example"
        (project / "CMakeLists.txt").write_text(textwrap.dedent(f"""\
            cmake_minimum_required(VERSION 3.24)
            project(SourceReset NONE)
            include(ExternalProject)
            ExternalProject_Add(example
              URL "{archive.as_uri()}"
              SOURCE_DIR "{cached}"
              BUILD_IN_SOURCE ON
              DOWNLOAD_EXTRACT_TIMESTAMP ON
              CONFIGURE_COMMAND ""
              BUILD_COMMAND "${{CMAKE_COMMAND}}" -E touch "<SOURCE_DIR>/built"
              INSTALL_COMMAND "")
        """))
        build = self.base / "external-build"
        for attempt in range(2):
            result = subprocess.run(
                ["cmake", "-S", str(project), "-B", str(build)],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            result = subprocess.run(
                ["cmake", "--build", str(build)], capture_output=True, text=True
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual((cached / "input").read_text(), "original")
            self.assertTrue((cached / "built").exists())
            self.assertFalse((cached / "stale-artifact").exists())
            if attempt == 0:
                (cached / "input").write_text("modified")
                (cached / "stale-artifact").touch()
                shutil.rmtree(build)


class RecipeInstallContracts(unittest.TestCase):
    def test_lua_installs_all_files_with_spaced_prefix(self):
        expected = {
            "bin": ("lua", "luac"),
            "include": ("lua.h", "luaconf.h", "lualib.h", "lauxlib.h", "lua.hpp"),
            "lib": ("liblua.a",),
        }
        for directory_name in ("install", "install with spaces"):
            with self.subTest(prefix=directory_name), tempfile.TemporaryDirectory(
                prefix="moonray-lua-", dir="/tmp"
            ) as directory:
                base = Path(directory).resolve()
                prefix = base / directory_name
                source = base / "src"
                source.mkdir()
                for names in expected.values():
                    for name in names:
                        (source / name).write_text(f"{name}\n")
                for name in expected["bin"]:
                    (source / name).chmod(0o755)
                script = base / "CMakeLists.txt"
                script.write_text(textwrap.dedent(f"""\
                    cmake_minimum_required(VERSION 3.24)
                    project(LuaInstallContract NONE)
                    include(ExternalProject)
                    set(MOONRAY_PREFIX "{prefix}")
                    set(MOONRAY_BUILDING_DIR "{REPO}/building")
                    function(moonray_make_dep name)
                      cmake_parse_arguments(RECIPE "" ""
                        "BUILD_COMMAND;INSTALL_COMMAND;ARTIFACTS" ${{ARGN}})
                      ExternalProject_Add(${{name}}
                        SOURCE_DIR "{base}"
                        DOWNLOAD_COMMAND ""
                        CONFIGURE_COMMAND ""
                        BUILD_COMMAND ""
                        BUILD_IN_SOURCE ON
                        INSTALL_COMMAND ${{RECIPE_INSTALL_COMMAND}}
                        LOG_INSTALL ON
                        LOG_OUTPUT_ON_FAILURE ON)
                    endfunction()
                    include("{REPO}/building/recipes/lua.cmake")
                """))
                for command in (
                    ["cmake", "-S", str(base), "-B", str(base / "build"), "-G", "Unix Makefiles"],
                    ["cmake", "--build", str(base / "build")],
                ):
                    result = subprocess.run(command, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                for destination, names in expected.items():
                    for name in names:
                        self.assertEqual((prefix / destination / name).read_text(), f"{name}\n")
                for name in expected["bin"]:
                    self.assertTrue(os.access(prefix / "bin" / name, os.X_OK))

    def test_libuuid_header_adapter_preserves_sibling_directory(self):
        for workspace_name in ("workspace", "workspace with spaces"):
            with self.subTest(workspace=workspace_name), tempfile.TemporaryDirectory(
                prefix="moonray-libuuid-", dir="/tmp"
            ) as directory:
                base = Path(directory).resolve()
                prefix = base / workspace_name / "install"
                original = prefix / "include/uuid"
                original.mkdir(parents=True)
                (original / "uuid.h").write_text("new header\n")
                relocated = prefix / "include/_uuid"
                relocated.mkdir()
                (relocated / "uuid.h").write_text("old header\n")
                sibling = base / "workspace"
                sibling.mkdir(exist_ok=True)
                marker = sibling / "keep"
                marker.write_text("unrelated data\n")
                script = base / "install.cmake"
                script.write_text(textwrap.dedent(f"""\
                    set(APPLE TRUE)
                    set(MOONRAY_PREFIX "{prefix}")
                    function(moonray_make_dep name)
                      cmake_parse_arguments(RECIPE "" "" "POST_INSTALL;ARTIFACTS" ${{ARGN}})
                      execute_process(COMMAND ${{RECIPE_POST_INSTALL}}
                        RESULT_VARIABLE result)
                      if(NOT result EQUAL 0)
                        message(FATAL_ERROR "Header adaptation failed: ${{result}}")
                      endif()
                    endfunction()
                    include("{REPO}/building/recipes/libuuid.cmake")
                """))
                result = subprocess.run(
                    ["cmake", "-P", str(script)], cwd=base,
                    capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(marker.read_text(), "unrelated data\n")
                header = prefix / "include/uuid.h"
                self.assertTrue(header.is_symlink())
                self.assertEqual(header.resolve(), relocated / "uuid.h")
                self.assertEqual(header.read_text(), "new header\n")
                self.assertFalse(original.exists())


class OpenSSLTrustContracts(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.prefix = self.base / "install with spaces"
        self.prefix.mkdir()

    def install_bundle(self, bundle):
        return subprocess.run(
            ["cmake", f"-DPREFIX={self.prefix}", f"-DCA_BUNDLE={bundle}",
             "-P", str(REPO / "building/cmake/install_openssl_ca.cmake")],
            capture_output=True, text=True,
        )

    def test_recipe_installs_loadable_host_ca_bundle(self):
        apple = os.uname().sysname == "Darwin"
        bundle = Path("/etc/ssl/cert.pem" if apple else "/etc/pki/tls/certs/ca-bundle.crt")
        if not bundle.is_file():
            self.skipTest("Requires the macOS or Rocky system CA bundle")
        script = self.base / "install.cmake"
        script.write_text(textwrap.dedent(f"""\
            set(APPLE {"TRUE" if apple else "FALSE"})
            set(MOONRAY_PREFIX "{self.prefix}")
            set(MOONRAY_BUILDING_DIR "{REPO}/building")
            function(moonray_make_dep name)
              cmake_parse_arguments(RECIPE "" ""
                "CONFIGURE_COMMAND;INSTALL_COMMAND;POST_INSTALL;ARTIFACTS" ${{ARGN}})
              if(NOT RECIPE_POST_INSTALL)
                message(FATAL_ERROR "OpenSSL has no CA installation step")
              endif()
              execute_process(COMMAND ${{RECIPE_POST_INSTALL}} RESULT_VARIABLE result)
              if(NOT result EQUAL 0)
                message(FATAL_ERROR "CA installation failed: ${{result}}")
              endif()
            endfunction()
            include("{REPO}/building/recipes/openssl.cmake")
        """))
        result = subprocess.run(
            ["cmake", "-P", str(script)], capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        installed = self.prefix / "cert.pem"
        self.assertTrue(installed.is_symlink())
        self.assertEqual(installed.resolve(), bundle.resolve())
        context = ssl.create_default_context(cafile=str(installed))
        self.assertGreater(context.cert_store_stats()["x509_ca"], 0)

    def test_ca_link_tracks_host_bundle_replacement_and_reinstallation(self):
        original = self.base / "original.pem"
        original.write_text("original bundle\n")
        replacement = self.base / "replacement.pem"
        replacement.write_text("updated bundle\n")
        bundle = self.base / "host bundle.pem"
        bundle.symlink_to(original)
        for target in (original, replacement):
            if target == replacement:
                bundle.unlink()
                bundle.symlink_to(replacement)
                self.assertEqual((self.prefix / "cert.pem").read_text(), "updated bundle\n")
            result = self.install_bundle(bundle)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            installed = self.prefix / "cert.pem"
            self.assertEqual(installed.readlink(), bundle)
            self.assertEqual(installed.read_text(), target.read_text())

    def test_missing_directory_and_empty_bundles_are_rejected(self):
        empty = self.base / "empty.pem"
        empty.touch()
        for bundle in (self.base / "missing.pem", self.base, empty):
            with self.subTest(bundle=bundle.name):
                result = self.install_bundle(bundle)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("CA bundle", result.stdout + result.stderr)
                self.assertFalse((self.prefix / "cert.pem").is_symlink())


class PythonRecipeContracts(unittest.TestCase):
    def test_platform_configure_arguments_preserve_macos_compatibility(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            prefix = base / "dependency prefix"
            script = base / "recipe.cmake"
            # Capture the arguments passed by the real recipe to the build helper.
            # `set(APPLE ...)` here, not a `-DAPPLE=` cache override: CMake's script
            # mode re-derives APPLE from the real host platform, which would silently
            # win over a command-line override when run on an actual Mac.
            script_template = textwrap.dedent(f"""\
                cmake_minimum_required(VERSION 3.24)
                set(APPLE {{apple}})
                set(MOONRAY_PREFIX "{prefix}")
                set(PYTHON_VERSION 3.11.13)
                set(PYTHON_SHA256 unused)
                function(moonray_make_dep name)
                    cmake_parse_arguments(DEP "" "" "CONFIGURE_ARGS;ARTIFACTS;DEPENDS;URL;SHA256" ${{{{ARGN}}}})
                    file(WRITE "{base}/arguments" "")
                    foreach(arg IN LISTS DEP_CONFIGURE_ARGS)
                        file(APPEND "{base}/arguments" "${{{{arg}}}}\\n")
                    endforeach()
                endfunction()
                include("{REPO}/building/recipes/python.cmake")
            """)
            for apple in ("TRUE", "FALSE"):
                with self.subTest(apple=apple):
                    script.write_text(script_template.format(apple=apple))
                    result = subprocess.run(
                        ["cmake", "-P", str(script)],
                        capture_output=True, text=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    arguments = (base / "arguments").read_text().splitlines()
                    self.assertIn(f"--with-openssl={prefix}", arguments)
                    self.assertIn(f"LDFLAGS=-Wl,-rpath,{prefix}/lib", arguments)
                    self.assertIn("--enable-shared", arguments)
                    self.assertIn("--with-ensurepip=install", arguments)
                    if apple == "TRUE":
                        self.assertIn("ac_cv_func_pipe2=no", arguments)
                        self.assertIn("ac_cv_func_dup3=no", arguments)
                        self.assertIn("--with-openssl-rpath=no", arguments)
                        self.assertNotIn("--with-openssl-rpath=auto", arguments)
                    else:
                        self.assertFalse(any(arg.startswith("ac_cv_func_") for arg in arguments))
                        self.assertIn("--with-openssl-rpath=auto", arguments)
                        self.assertNotIn("--with-openssl-rpath=no", arguments)


class CompilerContracts(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.source = self.base / "source"
        self.source.mkdir()
        self.build = self.base / "build"
        self.compilers = []
        for name, command in (("selected-cc", "cc"), ("selected-cxx", "c++")):
            compiler = shutil.which(command)
            if not compiler:
                self.skipTest(f"{command} is required")
            if os.uname().sysname == "Darwin":
                compiler = subprocess.check_output(["xcrun", "--find", command], text=True).strip()
            wrapper = self.base / name
            wrapper.write_text(f'#!/bin/sh\nexec {shlex.quote(compiler)} "$@"\n')
            wrapper.chmod(0o755)
            self.compilers.append(wrapper)
        self.env = {
            **os.environ, "CC": "/compiler-not-selected", "CXX": "/compiler-not-selected",
            "CCACHE_DISABLE": "1", "SDKROOT": "",
        }

    def configure_and_build(self, body):
        (self.source / "CMakeLists.txt").write_text(textwrap.dedent(f"""\
            cmake_minimum_required(VERSION 3.24)
            project(CompilerContract C CXX)
            set(MOONRAY_BUILDING_DIR "{REPO}/building")
            set(MOONRAY_WORK_ROOT "{self.base}/work")
            set(MOONRAY_PREFIX "{self.base}/install")
            set(MOONRAY_PROFILE test)
            set(MOONRAY_JOBS 2)
            set(MOONRAY_CXX_STANDARD 17)
            set(MOONRAY_OSX_DEPLOYMENT_TARGET 14.5)
            if(APPLE)
              include("{REPO}/building/cmake/checks.cmake")
            endif()
            include("{REPO}/building/cmake/MoonrayDep.cmake")
        """) + body)
        for command in (
            ["cmake", "-S", str(self.source), "-B", str(self.build), "-G", "Unix Makefiles",
             f"-DCMAKE_C_COMPILER={self.compilers[0]}",
             f"-DCMAKE_CXX_COMPILER={self.compilers[1]}"],
            ["cmake", "--build", str(self.build), "--parallel", "2"],
        ):
            result = subprocess.run(command, env=self.env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_selected_compilers_reach_cmake_and_make_children(self):
        payload = self.base / "payload"
        payload.mkdir()
        (payload / "CMakeLists.txt").write_text(textwrap.dedent("""\
            cmake_minimum_required(VERSION 3.24)
            project(Child C CXX)
            file(WRITE "${CMAKE_BINARY_DIR}/configured-compilers"
              "${CMAKE_C_COMPILER}\\n${CMAKE_CXX_COMPILER}\\n")
            add_library(example STATIC example.c example.cpp)
            install(TARGETS example DESTINATION lib)
        """))
        (payload / "example.c").write_text(
            '#include <stdio.h>\nint c_function(void) { return puts("test"); }\n'
        )
        (payload / "example.cpp").write_text(
            '#include <string>\nint cxx_function() { return std::string("test").size(); }\n'
        )
        (payload / "configure").write_text(
            '#!/bin/sh\nprintf "%s\\n%s\\n" "$CC" "$CXX" > configured-compilers\n'
        )
        (payload / "configure").chmod(0o755)
        (payload / "Makefile").write_text(
            "all:\n\t$(CC) -c example.c -o example-c.o\n"
            "\t$(CXX) -c example.cpp -o example-cxx.o\n"
            "install:\n\t@true\n"
        )
        archive = self.base / "source.tar.gz"
        with tarfile.open(archive, "w:gz") as output:
            output.add(payload, arcname="example")
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        self.configure_and_build(textwrap.dedent(f"""\
            moonray_cmake_dep(cmake_child URL "{archive.as_uri()}" SHA256 {digest})
            moonray_make_dep(make_child URL "{archive.as_uri()}" SHA256 {digest})
            # Like MoonRay, this child configures without MOONRAY_ENV.
            ExternalProject_Add(application
              URL "{archive.as_uri()}" URL_HASH SHA256={digest}
              DOWNLOAD_EXTRACT_TIMESTAMP ON
              BINARY_DIR "${{CMAKE_BINARY_DIR}}/application"
              CMAKE_ARGS ${{_moonray_common_args}})
        """))
        make_source = self.base / "work/src/test/make_child"
        for child in (self.build / "work/cmake_child", self.build / "application", make_source):
            self.assertEqual(
                (child / "configured-compilers").read_text().splitlines(),
                list(map(str, self.compilers)),
            )
        for artifact in ("example-c.o", "example-cxx.o"):
            self.assertTrue((make_source / artifact).is_file())

    def test_boost_and_lua_select_compilers_explicitly(self):
        lua_source = self.source / "lua"
        lua_source.mkdir()
        (lua_source / "example.c").write_text(
            '#include <stdio.h>\nint example(void) { return puts("test"); }\n'
        )
        (lua_source / "Makefile").write_text(
            "CC = /compiler-not-selected\n"
            "generic:\n\t$(CC) $(MYCFLAGS) -c example.c -o example.o\n"
        )
        self.configure_and_build(textwrap.dedent(f"""\
            function(moonray_make_dep name)
              cmake_parse_arguments(RECIPE "" "" "BUILD_COMMAND;INSTALL_COMMAND;ARTIFACTS" ${{ARGN}})
              string(REPLACE ";" "\\n" command "${{RECIPE_BUILD_COMMAND}}")
              file(WRITE "${{CMAKE_BINARY_DIR}}/${{name}}-command" "${{command}}")
              if(name STREQUAL "lua")
                add_custom_target(lua ALL
                  COMMAND ${{MOONRAY_ENV}} ${{RECIPE_BUILD_COMMAND}}
                  WORKING_DIRECTORY "${{CMAKE_CURRENT_SOURCE_DIR}}/lua")
              endif()
            endfunction()
            set(PYTHON_VERSION 3.11.0)
            set(BOOST_VERSION 1.88.0)
            set(LUA_VERSION 5.3.5)
            set(MOONRAY_PREFIX "${{CMAKE_BINARY_DIR}}/install with spaces")
            include("{REPO}/building/recipes/boost.cmake")
            include("{REPO}/building/recipes/lua.cmake")
            file(WRITE "${{CMAKE_BINARY_DIR}}/compiler-version" "${{CMAKE_CXX_COMPILER_VERSION}}")
        """))
        version = (self.build / "compiler-version").read_text()
        toolset = "clang" if os.uname().sysname == "Darwin" else "gcc"
        self.assertIn(
            f'using {toolset} : {version} : "{self.compilers[1]}" ;',
            (self.build / "boost-user-config.jam").read_text(),
        )
        self.assertIn(
            f"toolset={toolset}-{version}",
            (self.build / "boost-command").read_text().splitlines(),
        )
        prefix = self.build / "install with spaces"
        self.assertIn(
            f'using python : 3.11 : "{prefix}/bin/python3" : '
            f'"{prefix}/include/python3.11" : "{prefix}/lib" ;',
            (self.build / "boost-user-config.jam").read_text(),
        )
        self.assertTrue((lua_source / "example.o").is_file())

    def test_macos_sdk_resolution_and_child_environment(self):
        sdk = self.base / "macOS SDK"
        (sdk / "usr/include").mkdir(parents=True)
        versioned = self.base / "MacOSX26.5.sdk"
        versioned.symlink_to(sdk, target_is_directory=True)
        alias = self.base / "SDK-alias"
        alias.symlink_to(sdk, target_is_directory=True)
        log = self.base / "xcrun-args"
        xcrun = self.base / "xcrun"
        xcrun.write_text(
            '#!/bin/sh\nprintf "%s\\n" "$*" > "$TEST_XCRUN_LOG"\n'
            'if [ "${TEST_XCRUN_FAIL:-0}" = 1 ]; then echo "SDK lookup failed" >&2; exit 1; fi\n'
            'printf "%s\\n" "$TEST_SDK"\n'
        )
        xcrun.chmod(0o755)
        (self.source / "record.cmake").write_text('file(WRITE "${OUTPUT}" "$ENV{SDKROOT}")\n')
        (self.source / "record-xcode.cmake").write_text(
            'if(DEFINED ENV{CC} OR DEFINED ENV{CXX})\n'
            '  message(FATAL_ERROR "Compiler environment leaked into Xcode")\n'
            'endif()\nfile(WRITE "${OUTPUT}" "$ENV{SDKROOT}")\n'
        )
        child = self.source / "child"
        child.mkdir()
        (child / "CMakeLists.txt").write_text(
            'cmake_minimum_required(VERSION 3.24)\n'
            'set(CMAKE_SYSTEM_NAME Linux)\nproject(SDKChild NONE)\n'
            'file(WRITE "${CMAKE_BINARY_DIR}/sysroot" "${CMAKE_OSX_SYSROOT}")\n'
        )
        (self.source / "CMakeLists.txt").write_text(textwrap.dedent(f"""\
            cmake_minimum_required(VERSION 3.24)
            set(CMAKE_SYSTEM_NAME Linux)
            project(SDKContract NONE)
            set(APPLE TRUE)
            set(CMAKE_HOST_SYSTEM_PROCESSOR arm64)
            set(MOONRAY_PREFIX "${{CMAKE_BINARY_DIR}}/install")
            set(MOONRAY_OSX_DEPLOYMENT_TARGET 14.5)
            include("{REPO}/building/cmake/checks.cmake")
            include("{REPO}/building/cmake/MoonrayDep.cmake")
            execute_process(
              COMMAND ${{MOONRAY_ENV}} "${{CMAKE_COMMAND}}"
                "-DOUTPUT=${{CMAKE_BINARY_DIR}}/environment"
                -P "${{CMAKE_CURRENT_SOURCE_DIR}}/record.cmake"
              COMMAND_ERROR_IS_FATAL ANY)
            execute_process(
              COMMAND ${{MOONRAY_XCODE_ENV}} "${{CMAKE_COMMAND}}"
                "-DOUTPUT=${{CMAKE_BINARY_DIR}}/xcode-environment"
                -P "${{CMAKE_CURRENT_SOURCE_DIR}}/record-xcode.cmake"
              COMMAND_ERROR_IS_FATAL ANY)
            execute_process(
              COMMAND "${{CMAKE_COMMAND}}" -S "${{CMAKE_CURRENT_SOURCE_DIR}}/child"
                -B "${{CMAKE_BINARY_DIR}}/child" ${{_moonray_common_args}}
              COMMAND_ERROR_IS_FATAL ANY)
        """))
        for name, selection, error in (
            ("default", "", None),
            ("named", "macosx26.0", None),
            ("absolute", str(alias), None),
            ("missing", str(self.base / "missing.sdk"), "macOS SDK headers not found"),
            ("lookup-failure", "unavailable", "SDK lookup failed"),
        ):
            with self.subTest(selection=selection):
                if log.exists():
                    log.unlink()
                build = self.base / name
                result = subprocess.run(
                    ["cmake", "-S", str(self.source), "-B", str(build),
                     f"-DCMAKE_OSX_SYSROOT={selection}"],
                    env={
                        **self.env, "PATH": f"{self.base}:{self.env['PATH']}",
                        "TEST_SDK": str(versioned), "TEST_XCRUN_LOG": str(log),
                        "TEST_XCRUN_FAIL": "1" if name == "lookup-failure" else "0",
                    },
                    capture_output=True, text=True,
                )
                if error:
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(error, result.stderr)
                    self.assertFalse((build / "environment").exists())
                    continue
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                expected = str(alias if name == "absolute" else versioned)
                self.assertEqual((build / "environment").read_text(), expected)
                self.assertEqual((build / "xcode-environment").read_text(), expected)
                self.assertEqual((build / "child/sysroot").read_text(), expected)
                if name == "absolute":
                    self.assertFalse(log.exists())
                else:
                    self.assertEqual(
                        log.read_text().strip(), f"--sdk {selection or 'macosx'} --show-sdk-path"
                    )

    @unittest.skipUnless(os.uname().sysname == "Darwin", "requires Xcode")
    def test_xcode_custom_command_uses_macos_deployment_environment(self):
        # Xcode's configure-time compiler probes also read CC/CXX from the environment.
        self.env.pop("CC")
        self.env.pop("CXX")
        child = self.source / "xcode-child"
        child.mkdir()
        (child / "sample.c").write_text(
            '#include <stdio.h>\nint sample(void) { return puts("test"); }\n'
        )
        (child / "CMakeLists.txt").write_text(textwrap.dedent("""\
            cmake_minimum_required(VERSION 3.24)
            project(XcodeCommand C)
            # Match the renderer's binary-to-object custom command.
            add_custom_command(
              OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/sample.o"
              COMMAND cc -c "${CMAKE_CURRENT_SOURCE_DIR}/sample.c"
                -o "${CMAKE_CURRENT_BINARY_DIR}/sample.o"
              DEPENDS sample.c VERBATIM)
            add_custom_target(sample ALL DEPENDS "${CMAKE_CURRENT_BINARY_DIR}/sample.o")
        """))
        self.configure_and_build(textwrap.dedent(f"""\
            ExternalProject_Add(xcode_child
              SOURCE_DIR "{child}"
              DOWNLOAD_COMMAND ""
              BINARY_DIR "${{CMAKE_BINARY_DIR}}/xcode-child"
              CMAKE_GENERATOR Xcode
              CMAKE_ARGS ${{_moonray_common_args}}
              BUILD_COMMAND ${{MOONRAY_XCODE_ENV}} "${{CMAKE_COMMAND}}"
                --build <BINARY_DIR> --config Release --parallel 2
              INSTALL_COMMAND "")
        """))
        self.assertTrue((self.build / "xcode-child/sample.o").is_file())


class RegularValidationContracts(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        scripts = self.base / "building/scripts"
        scripts.mkdir(parents=True)
        shutil.copy2(
            REPO / "building/scripts/validate-regular-profile.sh",
            scripts / "validate-regular-profile.sh",
        )
        self.log = self.base / "commands"
        self.work = self.base / "work directory"
        for path, label in (
            (scripts / "check-leaks.sh", "leaks"),
            (scripts / "smoke-test.sh", "renders"),
            (self.base / "cmake", "cmake"),
        ):
            path.write_text(
                '#!/bin/bash\n'
                f'echo "{label}|$*" >> "$TEST_LOG"\n'
                f'if [[ "${{TEST_FAIL:-}}" == "{label}" ]]; then exit 42; fi\n'
            )
            path.chmod(0o755)

    def validate(self, *args, fail="", work_root=None):
        return subprocess.run(
            ["bash", str(self.base / "building/scripts/validate-regular-profile.sh"),
             *args],
            env={**os.environ, "PATH": f"{self.base}:{os.environ['PATH']}",
                 "MOONRAY_WORK_ROOT": str(self.work) if work_root is None else work_root,
                 "TEST_LOG": str(self.log), "TEST_FAIL": fail},
            cwd=self.base.parent, capture_output=True, text=True,
        )

    def test_full_validation_order_paths_and_modes(self):
        for profile, modes in (
            ("rocky9-vfx2025", "scalar vectorized auto"),
            ("rocky9-vfx2026", "scalar vectorized auto"),
            ("rocky9-vfx2025-xpu", "scalar vectorized auto xpu"),
            ("rocky9-vfx2026-xpu", "scalar vectorized auto xpu"),
            ("macos-vfx2025", "scalar vectorized auto xpu"),
            ("macos-vfx2026", "scalar vectorized auto xpu"),
        ):
            with self.subTest(profile=profile):
                self.log.unlink(missing_ok=True)
                result = self.validate(profile)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.log.read_text().splitlines(), [
                    f"leaks|{profile.split('-')[0]} {self.work}/install/{profile}-deps {self.work}/install/{profile}-moonray-release",
                    f"cmake|--preset {profile}-release -B {self.work}/build/{profile}-preset-check",
                    f"renders|{self.work}/install/{profile}-moonray-release renders {modes}",
                ])

    def test_partial_validation_checks_only_dependencies(self):
        for args in (
            ("rocky9-vfx2026", "--dependencies-only"),
            ("--dependencies-only", "rocky9-vfx2026"),
        ):
            with self.subTest(args=args):
                self.log.unlink(missing_ok=True)
                result = self.validate(*args)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.log.read_text().splitlines(), [
                    f"leaks|rocky9 {self.work}/install/rocky9-vfx2026-deps",
                ])

    def test_help_requires_no_build_environment_or_checks(self):
        result = self.validate("--help", work_root="")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Usage:", result.stdout)
        self.assertFalse(self.log.exists())

    def test_missing_work_root_fails_before_checks(self):
        result = self.validate("rocky9-vfx2026", work_root="")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("MOONRAY_WORK_ROOT", result.stderr)
        self.assertFalse(self.log.exists())

    def test_failures_stop_later_checks(self):
        for label, count in (("leaks", 1), ("cmake", 2), ("renders", 3)):
            self.log.unlink(missing_ok=True)
            result = self.validate("rocky9-vfx2026", fail=label)
            self.assertEqual(result.returncode, 42)
            self.assertEqual(len(self.log.read_text().splitlines()), count)

    def test_invalid_requests_fail_without_checks(self):
        for args in (
            (),
            ("--dependencies-only",),
            ("rocky9-../escape",),
            ("macos-vfx2025-houdini21",),
            ("other-profile",),
            ("rocky9-vfx2026", "--typo"),
            ("rocky9-vfx2026", "full", "scalar"),
            ("rocky9-vfx2026", "macos-vfx2026"),
        ):
            with self.subTest(args=args):
                result = self.validate(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("ERROR:", result.stderr)
        self.assertFalse(self.log.exists())


class LibraryContracts(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.prefix = self.base / "install"
        (self.prefix / "bin").mkdir(parents=True)
        self.binary = self.prefix / "bin/moonray_gui"
        self.binary.write_bytes(b"\x7fELF")
        self.report = self.base / "dependencies"
        self.report.touch()
        for name in ("readelf", "otool"):
            inspector = self.base / name
            inspector.write_text('#!/bin/bash\ncat "$TEST_DEPENDENCIES"\n')
            inspector.chmod(0o755)

    def check_libraries(self, *libraries):
        self.report.write_text("".join(
            f" 0x0000000000000001 (NEEDED) Shared library: [{library}]\n"
            for library in libraries
        ))
        return self.run_checker()

    def run_checker(self, platform="rocky9", prefixes=None, **environment):
        return subprocess.run(
            [shutil.which("bash"), str(REPO / "building/scripts/check-leaks.sh"), platform,
             *map(str, prefixes if prefixes is not None else [self.prefix])],
            env={
                **os.environ, "PATH": f"{self.base}:{os.environ['PATH']}",
                "TEST_DEPENDENCIES": str(self.report), **environment,
            },
            capture_output=True, text=True,
        )

    def test_missing_prefixes_and_empty_scans_fail(self):
        for prefixes in ([], [self.base / "missing"], [self.prefix, self.base / "missing"]):
            with self.subTest(prefixes=prefixes):
                result = self.run_checker(prefixes=prefixes)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("No host library leaks found", result.stdout)
        self.binary.unlink()
        (self.prefix / "bin/script").write_text("#!/bin/sh\nexit 0\n")
        result = self.run_checker()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("No native binaries found", result.stderr)

    def test_missing_inspector_and_inspection_errors_fail(self):
        for platform, inspector in (("rocky9", "readelf"), ("macos", "otool")):
            with self.subTest(platform=platform):
                result = self.run_checker(platform, PATH=str(self.base / "no-tools"))
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(f"Required library inspector not found: {inspector}", result.stderr)
                (self.base / inspector).write_text("#!/bin/bash\necho broken >&2\nexit 42\n")
                result = self.run_checker(platform)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("could not inspect", result.stderr)
                self.assertNotIn("No host library leaks found", result.stdout)

    def test_scan_failure_is_not_reported_as_success(self):
        find = self.base / "find"
        find.write_text('#!/bin/bash\necho "cannot traverse directory" >&2\nexit 1\n')
        find.chmod(0o755)
        result = self.run_checker()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("cannot traverse directory", result.stderr)
        self.assertNotIn("No host library leaks found", result.stdout)

    def test_scripts_and_linker_scripts_are_not_inspected(self):
        (self.prefix / "bin/script").write_text("#!/bin/sh\nexit 0\n")
        (self.prefix / "lib").mkdir()
        (self.prefix / "lib/liblinker.so").write_text("GROUP ( libc.so.6 )\n")
        (self.base / "readelf").write_text(
            '#!/bin/bash\ncase "$2" in */moonray_gui) cat "$TEST_DEPENDENCIES";; '
            '*) echo "unexpected inspection: $2" >&2; exit 1;; esac\n'
        )
        result = self.check_libraries("libc.so.6")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_macos_preserves_dependency_names_with_spaces(self):
        prefix = self.base / "install with spaces"
        self.prefix.rename(prefix)
        self.prefix = prefix
        self.binary = prefix / "bin/moonray_gui"
        self.binary.write_bytes(bytes.fromhex("cffaedfe"))
        dependencies = self.base / "dependency install"
        (dependencies / "lib").mkdir(parents=True)
        (dependencies / "lib/libprovided name.dylib").touch()
        inside = str(self.prefix / "lib/libinside name.dylib")
        allowed = [
            inside, str(dependencies / "lib/libother.dylib"), "@rpath/libprovided name.dylib",
            "/usr/lib/libSystem.B.dylib", "/System/Library/Frameworks/OpenGL.framework/OpenGL",
        ]
        outside = str(self.base / "outside prefix/libunwanted name.dylib")
        for extra in ([], [outside, "name.dylib"]):
            with self.subTest(extra=extra):
                self.report.write_text(f"{self.binary}:\n" + "".join(
                    f"\t{library} (compatibility version 1.0.0, current version 1.0.0)\n"
                    for library in allowed + extra
                ))
                result = self.run_checker("macos", prefixes=[self.prefix, dependencies])
                if extra:
                    self.assertNotEqual(result.returncode, 0)
                    for library in extra:
                        self.assertIn(f"moonray_gui -> {library}", result.stdout)
                    self.assertNotIn(f"moonray_gui -> {inside}", result.stdout)
                else:
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_gui_system_opengl_libraries_are_allowed(self):
        result = self.check_libraries("libGL.so.1", "libGLX.so.0", "libOpenGL.so.0")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Checking 1 files", result.stdout)

    def test_system_library_patterns_allow_unversioned_and_versioned_names(self):
        result = self.check_libraries(
            "libc.so.6", "libm.so.6", "libdl.so.2", "libpthread.so.0",
            "librt.so.1", "libutil.so.1", "libresolv.so.2", "libnsl.so.2",
            "libcrypt.so.2", "ld-linux-x86-64.so.2", "linux-vdso.so.1",
            "libgcc_s.so.1", "libstdc++.so.6", "libgomp.so.1", "libatomic.so.1",
            "libz.so", "libz.so.1.2.11", "libbz2.so.1", "liblzma.so.5",
            "libffi.so.8", "libreadline.so.8", "libsqlite3.so.0",
            "libncursesw.so.6", "libtinfo.so.6", "libpanelw.so.6",
            "libuuid.so.1", "libX11.so.6", "libXext.so.6",
            "libcuda.so.1", "libcudart.so.12",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_patterns_match_whole_names_and_literal_punctuation(self):
        for library in (
            "prefixlibz.so.1", "libz_custom.so.1", "libzXso.1", "libstdcc.so.6",
            "libGLX.so.0.extra", "libGLX.so.1", "libOpenGL.so.0.extra",
            "prefixlibOpenGL.so.0",
        ):
            with self.subTest(library=library):
                result = self.check_libraries(library)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(f"moonray_gui -> {library}", result.stdout)

    def test_profile_library_does_not_need_a_system_allowance(self):
        (self.prefix / "lib").mkdir()
        (self.prefix / "lib/libstudio.so.1").touch()
        result = self.check_libraries("libstudio.so.1")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_opengl_allowance_does_not_hide_unrelated_libraries(self):
        for library in ("libGLX_custom.so.0", "libOpenGL_custom.so.0", "libstudio.so"):
            with self.subTest(library=library):
                result = self.check_libraries("libGLX.so.0", "libOpenGL.so.0", library)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(f"moonray_gui -> {library}", result.stdout)


class RockyPrerequisiteContracts(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.log = self.base / "dnf.log"
        for name, contents in {
            "id": '#!/bin/bash\necho "$TEST_UID"\n',
            "dnf": (
                '#!/bin/bash\nprintf "%s\\n" "$*" >> "$TEST_DNF_LOG"\n'
                'if [[ "$*" == "${TEST_DNF_FAIL:-}" ]]; then exit 42; fi\n'
            ),
        }.items():
            path = self.base / name
            path.write_text(contents)
            path.chmod(0o755)

    def run_installer(self, **overrides):
        return subprocess.run(
            ["bash", str(REPO / "building/scripts/install-rocky9-prerequisites.sh")],
            env={
                **os.environ, "PATH": f"{self.base}:{os.environ['PATH']}",
                "TEST_UID": "0", "TEST_DNF_LOG": str(self.log), **overrides,
            },
            capture_output=True, text=True,
        )

    def test_explicit_package_installation(self):
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stderr)
        commands = self.log.read_text().splitlines()
        self.assertEqual(len(commands), 3)
        self.assertEqual(commands[:2], ["install -y epel-release", "config-manager --enable crb"])
        self.assertTrue(commands[2].startswith("install -y --allowerasing "))
        for package in (
            "gcc-toolset-14-gcc", "git-lfs", "cmake", "zlib-devel", "openssl-devel",
            "libglvnd-devel",
            "libXrandr-devel", "libXinerama-devel", "libXcursor-devel", "libXi-devel",
        ):
            self.assertIn(package, commands[2].split())

    def test_non_root_rejected_without_installing(self):
        result = self.run_installer(TEST_UID="1000")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Run this script as root", result.stderr)
        self.assertFalse(self.log.exists())

    def test_package_failure_stops_installation(self):
        result = self.run_installer(TEST_DNF_FAIL="config-manager --enable crb")
        self.assertEqual(result.returncode, 42)
        self.assertEqual(len(self.log.read_text().splitlines()), 2)


if __name__ == "__main__":
    unittest.main()
