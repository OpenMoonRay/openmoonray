"""Exercise configured and installed runtime scripts without MoonRay or an SDK."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[2]


class BashRuntimeSetupTests(unittest.TestCase):
    shell = "bash"

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.install = self.base / "moonray install"
        self.deps = self.base / "dependency install"
        self.deps.mkdir()
        (self.install / "shader_json").mkdir(parents=True)
        (self.install / "bin").mkdir()
        exporter = self.install / "bin/rdl2_json_exporter"
        exporter.write_text("#!/bin/sh\nexit 0\n")
        exporter.chmod(0o755)
        project = self.base / "project"
        project.mkdir()
        (project / "CMakeLists.txt").write_text(
            'cmake_minimum_required(VERSION 3.23.1)\n'
            'project(RuntimeSetup NONE)\n'
            f'add_subdirectory("{REPO / "scripts"}" scripts)\n'
        )
        build = self.base / "build"
        for command in (
            ["cmake", "-S", str(project), "-B", str(build),
             f"-DCMAKE_INSTALL_PREFIX={self.install}",
             f"-DMOONRAY_DEPENDENCY_PREFIX={self.deps}",
             "-DMOONRAY_DEPENDENCY_PROFILE=rocky9-vfx2025-houdini21"],
            ["cmake", "--install", str(build)],
        ):
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.environment = {
            key: value for key, value in os.environ.items()
            if key not in (
                "BASH_ENV", "ENV", "DEPS_PREFIX", "HFS", "HOUDINI_INSTALL_DIR",
                "HOUDINI_PATH", "MOONRAY_INSTALL_DIR", "PYTHONPATH", "PYTHONHOME",
                "PXR_PLUGINPATH_NAME", "PXR_PLUGIN_PATH",
                "DYLD_LIBRARY_PATH", "DYLD_FALLBACK_LIBRARY_PATH",
            )
        }
        self.setup = self.install / "scripts/setup.sh"
        self.houdini_setup = self.install / "scripts/macOS/setupHoudini.sh"
        self.rocky_houdini_setup = self.install / "scripts/Rocky9/setupHoudini.sh"

    def source(self, script=None, *, before="", after=""):
        flags = ["-f"] if self.shell == "zsh" else ["--noprofile", "--norc"]
        command = (
            before + '\nsource "$1" || exit $?\n' + after
            + '\n"$2" -c \'import json, os; print(json.dumps(dict(os.environ)))\''
        )
        return subprocess.run(
            [self.shell, *flags, "-c", command, "runtime-test",
             str(script or self.setup), sys.executable],
            cwd=self.base, env=self.environment, capture_output=True, text=True,
        )

    def runtime_environment(self, **kwargs):
        result = self.source(**kwargs)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout.splitlines()[-1])

    def prepare_houdini(self):
        sdk = self.base / "Houdini SDK"
        framework = sdk / "Frameworks/Houdini.framework"
        (framework / "Libraries").mkdir(parents=True)
        hfs = framework / "Versions/Current/Resources"
        hfs.mkdir(parents=True)
        self.environment["HOUDINI_INSTALL_DIR"] = str(sdk)
        (self.deps / "lib/python3.11/site-packages").mkdir(parents=True)
        return hfs

    def prepare_rocky_houdini(self):
        hfs = self.base / "Houdini Linux SDK"
        (hfs / "dsolib").mkdir(parents=True)
        (hfs / "toolkit/cmake").mkdir(parents=True)
        (hfs / "toolkit/cmake/HoudiniConfig.cmake").write_text('set(VERSION="21.0.762")\n')
        (hfs / "houdini_setup").write_text("echo 'Must not run vendor setup here' >&2\nexit 99\n")
        (self.install / "plugin/pxr/hd_moonray").mkdir(parents=True)
        (self.install / "plugin/hd_moonray.so").touch()
        (self.install / "plugin/pxr/plugInfo.json").write_text("{}\n")
        (self.install / "plugin/pxr/hd_moonray/plugInfo.json").write_text("{}\n")
        (self.install / "rdl2dso").mkdir()
        self.environment["HFS"] = str(hfs)
        return hfs

    def test_configured_install_paths_and_python_environment(self):
        site_packages = self.deps / "lib/python3.11/site-packages"
        site_packages.mkdir(parents=True)
        moonray_python = self.install / "python/lib/python3.11"
        moonray_python.mkdir(parents=True)
        self.environment.update(PYTHONPATH="/existing/python", PXR_PLUGINPATH_NAME="/existing/plugins")
        # The configured prefix, not the location of the sourced file, selects MoonRay.
        entrypoint = self.base / "entrypoint.sh"
        shutil.copyfile(self.setup, entrypoint)
        for script in (self.setup, self.houdini_setup):
            self.assertNotIn("BASH_SOURCE", script.read_text())
            self.assertNotIn("@CMAKE_INSTALL_PREFIX@", script.read_text())
        env = self.runtime_environment(script=entrypoint)
        self.assertEqual(env["REZ_MOONRAY_ROOT"], str(self.install))
        self.assertEqual(env["RDL2_DSO_PATH"], str(self.install / "rdl2dso"))
        self.assertEqual(env["MOONRAY_CLASS_PATH"], str(self.install / "shader_json"))
        self.assertEqual(env["ARRAS_SESSION_PATH"], str(self.install / "sessions"))
        self.assertEqual(
            env["PYTHONPATH"],
            f"{self.deps}/lib/python:{site_packages}:{moonray_python}:/existing/python",
        )
        self.assertEqual(env["PATH"].split(":")[:2], [str(self.install / "bin"), str(self.deps / "bin")])
        self.assertEqual(env["PXR_PLUGINPATH_NAME"], f"{self.install}/plugin/pxr:/existing/plugins")
        self.assertEqual(env["PXR_PLUGIN_PATH"], f"{self.install}/plugin/pxr")

    def test_lib64_and_missing_optional_python_directories(self):
        site_packages = self.deps / "lib64/python3.11/site-packages"
        site_packages.mkdir(parents=True)
        env = self.runtime_environment(
            before='deps_site_packages=/stale/dependencies\nomr_site_packages=/stale/moonray'
        )
        self.assertEqual(env["PYTHONPATH"], f"{self.deps}/lib/python:{site_packages}")

    def test_dependency_override(self):
        alternate = self.base / "alternate dependencies"
        site_packages = alternate / "lib/python3.11/site-packages"
        site_packages.mkdir(parents=True)
        self.environment["DEPS_PREFIX"] = str(alternate)
        env = self.runtime_environment()
        self.assertEqual(env["PYTHONPATH"], f"{alternate}/lib/python:{site_packages}")

    def test_missing_dependency_prefix_reports_error(self):
        self.environment["DEPS_PREFIX"] = str(self.base / "missing")
        result = self.source()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("dependencies prefix", result.stdout + result.stderr)

    def test_missing_python_packages_reports_error(self):
        result = self.source(before="deps_site_packages=/stale/dependencies")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("could not find python site-packages", result.stdout + result.stderr)

    def test_houdini_preserves_python_and_sets_shared_paths(self):
        hfs = self.prepare_houdini()
        self.environment.update(PYTHONPATH="/houdini/python", HOUDINI_PATH="/existing/houdini")
        env = self.runtime_environment(script=self.houdini_setup)
        self.assertEqual(env["HFS"], str(hfs))
        self.assertEqual(env["MOONRAY_INSTALL_DIR"], str(self.install))
        self.assertEqual(env["PYTHONPATH"], "/houdini/python")
        self.assertEqual(env["MOONRAY_CLASS_PATH"], str(self.install / "shader_json"))
        self.assertEqual(env["ARRAS_SESSION_PATH"], str(self.install / "sessions"))
        self.assertEqual(env["PXR_PLUGINPATH_NAME"], str(self.install / "plugin/pxr"))
        self.assertEqual(env["RDL2_DSO_PATH"], f"{self.install}/rdl2dso.proxy:{self.install}/rdl2dso")
        self.assertEqual(
            env["HOUDINI_PATH"],
            f"{hfs}/houdini:{self.install}/houdini:{self.install}/plugin/houdini:/existing/houdini",
        )
        self.assertNotIn("DYLD_LIBRARY_PATH", env)
        self.assertNotIn("DYLD_FALLBACK_LIBRARY_PATH", env)

    def test_houdini_rejects_loader_overrides(self):
        for variable in ("DYLD_LIBRARY_PATH", "DYLD_FALLBACK_LIBRARY_PATH"):
            with self.subTest(variable=variable):
                # macOS strips inherited DYLD_* variables when starting system shells.
                result = self.source(
                    script=self.houdini_setup,
                    before=f"export {variable}=/unwanted/libraries",
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("requires no DYLD_LIBRARY_PATH", result.stdout + result.stderr)

    def test_rocky_houdini_preserves_host_environment_and_adds_moonray(self):
        hfs = self.prepare_rocky_houdini()
        self.environment.update(
            PYTHONPATH="/houdini/python", PYTHONHOME="/houdini/python-home",
            LD_LIBRARY_PATH=f"{hfs}/dsolib", HOUDINI_PATH="/custom/houdini:&",
            PXR_PLUGINPATH_NAME="/custom/plugins", PXR_PLUGIN_PATH="/legacy/plugins",
        )
        # Inspect preserved Python variables before removing them for the test's Python process.
        env = self.runtime_environment(
            script=self.rocky_houdini_setup,
            after='[[ "$PYTHONHOME" == /houdini/python-home ]] || exit 1\nunset PYTHONHOME',
        )
        self.assertEqual(env["HFS"], str(hfs))
        self.assertEqual(env["PYTHONPATH"], "/houdini/python")
        self.assertEqual(env["LD_LIBRARY_PATH"], f"{hfs}/dsolib")
        self.assertEqual(env["PATH"], f"{self.install}/bin:{self.environment['PATH']}")
        self.assertEqual(env["MOONRAY_INSTALL_DIR"], str(self.install))
        self.assertEqual(env["REZ_MOONRAY_ROOT"], str(self.install))
        self.assertEqual(env["MOONRAY_CLASS_PATH"], str(self.install / "shader_json"))
        self.assertEqual(env["ARRAS_SESSION_PATH"], str(self.install / "sessions"))
        self.assertEqual(env["RDL2_DSO_PATH"], f"{self.install}/rdl2dso.proxy:{self.install}/rdl2dso")
        self.assertEqual(env["PXR_PLUGINPATH_NAME"], f"{self.install}/plugin/pxr:/custom/plugins")
        self.assertEqual(env["PXR_PLUGIN_PATH"], f"{self.install}/plugin/pxr:/legacy/plugins")
        self.assertEqual(
            env["HOUDINI_PATH"],
            f"{self.install}/houdini:{self.install}/plugin/houdini:/custom/houdini:&",
        )

    def test_rocky_houdini_keeps_default_paths_without_injecting_python_or_libraries(self):
        self.prepare_rocky_houdini()
        self.environment.pop("LD_LIBRARY_PATH", None)
        env = self.runtime_environment(script=self.rocky_houdini_setup)
        self.assertNotIn("PYTHONPATH", env)
        self.assertNotIn("LD_LIBRARY_PATH", env)
        self.assertEqual(
            env["HOUDINI_PATH"], f"{self.install}/houdini:{self.install}/plugin/houdini:&",
        )

    def test_rocky_houdini_requires_initialized_houdini21(self):
        result = self.source(script=self.rocky_houdini_setup)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Initialize Houdini first", result.stdout + result.stderr)
        hfs = self.prepare_rocky_houdini()
        (hfs / "toolkit/cmake/HoudiniConfig.cmake").write_text('set(VERSION="20.0.999")\n')
        result = self.source(script=self.rocky_houdini_setup)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Expected Houdini 21.0", result.stdout + result.stderr)

    def test_rocky_houdini_requires_complete_install_without_running_exporter(self):
        self.prepare_rocky_houdini()
        exporter = self.install / "bin/rdl2_json_exporter"
        exporter.write_text("#!/bin/sh\necho 'Unexpected exporter invocation' >&2\nexit 99\n")
        for path in (
            self.install / "plugin/hd_moonray.so",
            self.install / "plugin/pxr/hd_moonray/plugInfo.json",
            self.install / "shader_json",
        ):
            with self.subTest(path=path):
                saved = path.with_name(path.name + ".saved")
                path.rename(saved)
                try:
                    result = self.source(script=self.rocky_houdini_setup)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("Complete the Houdini-profile installation", result.stdout + result.stderr)
                    self.assertNotIn("Unexpected exporter invocation", result.stdout + result.stderr)
                finally:
                    saved.rename(path)

    def test_rocky_houdini_rejects_standalone_profile_build(self):
        standalone = self.base / "standalone install"
        for command in (
            ["cmake", "-S", str(self.base / "project"), "-B", str(self.base / "build"),
             f"-DCMAKE_INSTALL_PREFIX={standalone}",
             "-DMOONRAY_DEPENDENCY_PROFILE=rocky9-vfx2025"],
            ["cmake", "--install", str(self.base / "build")],
        ):
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        result = self.source(script=standalone / "scripts/Rocky9/setupHoudini.sh")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("requires a Rocky Houdini 21 profile build", result.stdout + result.stderr)


@unittest.skipUnless(shutil.which("zsh"), "Zsh is not available")
class ZshRuntimeSetupTests(BashRuntimeSetupTests):
    shell = "zsh"

    def test_preserves_caller_glob_options(self):
        (self.deps / "lib/python3.11/site-packages").mkdir(parents=True)
        for option in ("nomatch", "nonomatch"):
            with self.subTest(option=option):
                self.runtime_environment(
                    before=f"setopt {option}",
                    after=f"[[ -o {option} ]] || exit 1",
                )
