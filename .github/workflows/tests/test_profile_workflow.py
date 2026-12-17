"""Internal workflow contracts; run with unittest discover -s .github/workflows/tests."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import textwrap
import unittest
from unittest.mock import patch


REPO = Path(__file__).resolve().parents[3]


def presets(path):
    return json.loads((REPO / path).read_text())


class ProfileWorkflowContracts(unittest.TestCase):
    def test_community_workflows_do_not_use_studio_checkout(self):
        text = (REPO / ".github/workflows/validate_community_profiles.yml").read_text()
        self.assertNotIn("actions/checkout@", text)
        self.assertNotIn("github.workspace", "\n".join(
            line for line in text.splitlines() if not line.lstrip().startswith("#")
        ))
        self.assertNotIn("find . -mindepth 1 -delete", text)
        self.assertIn("prepare-ci-workspace.py?ref=$GITHUB_SHA", text)
        self.assertIn("--checkout --clean", text)

    def test_profile_checkboxes_and_defaults_agree_across_entrypoints(self):
        workflow = (REPO / ".github/workflows/validate_community_profiles.yml").read_text()
        expected = {
            item["name"].replace("-", "_"): "false" if "-houdini" in item["name"] else "true"
            for item in presets("building/CMakePresets.json")["configurePresets"]
            if not item.get("hidden")
        }
        expected["clean"] = "true"
        blocks = re.findall(
            r"(?ms)^  workflow_(?:call|dispatch):\n    inputs:\n(.*?)(?=^    secrets:|^  \w|^\S|\Z)",
            workflow,
        )
        self.assertEqual(len(blocks), 2)
        for block in blocks:
            defaults = dict(re.findall(
                r"(?m)^      (\w+):\n(?:        [^\n]*\n)*?        default: (true|false)\n        type: boolean",
                block,
            ))
            self.assertEqual(defaults, expected)

    def run_profile_plan(self, selected):
        workflow = (REPO / ".github/workflows/validate_community_profiles.yml").read_text()
        # Execute the actual inline planner, not a second implementation of its matrix.
        script = textwrap.dedent(re.search(
            r"(?m)^          items=\(\)\n.*?^          echo \"houdini_linux=[^\n]*$",
            workflow, re.S,
        ).group())
        inputs = {
            item["name"].replace("-", "_"): "true" if item["name"] in selected else "false"
            for item in presets("building/CMakePresets.json")["configurePresets"]
            if not item.get("hidden")
        }
        script = re.sub(r"\$\{\{ inputs\.(\w+) \}\}", lambda match: inputs[match[1]], script)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "output"
            result = subprocess.run(
                ["bash", "-e", "-o", "pipefail", "-c", script],
                env={**os.environ, "GITHUB_OUTPUT": str(output)}, capture_output=True, text=True,
            )
            plan = dict(line.split("=", 1) for line in output.read_text().splitlines()) if output.exists() else {}
        return result, plan

    def test_ci_plan_runs_exactly_the_selected_profiles(self):
        available = {
            item["name"] for item in presets("building/CMakePresets.json")["configurePresets"]
            if not item.get("hidden")
        }
        selections = [{name} for name in sorted(available)] + [
            available,
            {name for name in available if "-houdini" not in name},
            {name for name in available if "-houdini" in name},
            {"rocky9-vfx2026", "macos-vfx2025-houdini21"},
        ]
        for selected in selections:
            with self.subTest(selected=sorted(selected)):
                result, plan = self.run_profile_plan(selected)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                profiles = []
                for item in json.loads(plan["matrix"])["include"]:
                    platform = "macos" if item["os"] == "macOS" else "rocky9"
                    profiles.append(f'{platform}-{item["year"]}' + ("-xpu" if item["xpu"] else ""))
                profiles.extend(
                    f'rocky9-{item["year"]}'
                    for item in json.loads(plan["container_matrix"])["include"]
                )
                for platform, output in (("macos", "houdini_macos"), ("rocky9", "houdini_linux")):
                    if plan[output] == "true":
                        profiles.append(f"{platform}-vfx2025-houdini21")
                self.assertEqual(set(profiles), selected)
                self.assertEqual(len(profiles), len(set(profiles)))

    def test_ci_plan_rejects_empty_selection(self):
        result, plan = self.run_profile_plan(set())
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Select at least one profile", result.stdout)
        self.assertEqual(plan, {})

    def test_linux_probes_automatically_and_renders_only_when_licensed(self):
        workflow = (REPO / ".github/workflows/validate_community_profiles.yml").read_text()
        linux = workflow.split("  houdini-linux:\n", 1)[1]
        steps = re.split(r"(?m)^      - ", linux)[1:]
        probe = next(step for step in steps if "probe_houdini_license.py" in step)
        render = next(step for step in steps if "bash building/scripts/smoke-test-houdini.sh" in step)
        self.assertIn("        id: houdini_license\n", probe)
        self.assertNotIn("        if:", probe)
        self.assertLess(linux.index("probe_houdini_license.py"), linux.index("cmake --preset"))
        self.assertIn("        if: ${{ steps.houdini_license.outputs.status == 'available' }}\n", render)
        for step in (probe, render):
            self.assertRegex(step, r"(?m)^        timeout-minutes: \d+$")
            self.assertNotIn("continue-on-error:", step)
        self.assertIn("scalar vectorized auto \\", render)
        self.assertNotIn("auto xpu", render)

        summary = next(step for step in steps if "Summarize Houdini validation" in step)
        # Default success gating must not claim the build passed after a failed step.
        self.assertNotIn("        if:", summary)
        script = textwrap.dedent(summary.split("        run: |\n", 1)[1])
        for status, expected in (
            ("unavailable", "Build passed; Houdini runtime validation skipped - no license available."),
            ("available", "Build and Houdini runtime validation passed."),
        ):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "summary"
                result = subprocess.run(
                    ["bash", "-e", "-o", "pipefail", "-c", script],
                    env={**os.environ, "GITHUB_STEP_SUMMARY": str(path), "LICENSE_STATUS": status},
                    capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(path.read_text().strip(), expected)


class HoudiniLicenseProbeContracts(unittest.TestCase):
    NO_LICENSE_OUTPUT = (
        "The Houdini 21.0.762 environment has been initialized.\n"
        "No licenses could be found to run this application.\n"
        "\tPlease check for a valid license server host\n"
    )
    AVAILABLE_OUTPUT = "Houdini: 21.0.762\nLicense: Commercial\nMOONRAY_HOUDINI_LICENSE_AVAILABLE\n"

    def setUp(self):
        spec = importlib.util.spec_from_file_location(
            "houdini_license_probe", REPO / ".github/workflows/scripts/probe_houdini_license.py",
        )
        self.probe = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.probe)

    def run_probe(self, returncode, output):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "logs/license.log"
            github_output = Path(directory) / "output"
            with patch.object(
                self.probe.subprocess, "run",
                return_value=subprocess.CompletedProcess([], returncode, output),
            ) as process, patch(
                "sys.argv", ["probe_houdini_license.py", "--log", str(log)],
            ), patch.dict(os.environ, {
                "GITHUB_OUTPUT": str(github_output),
            }), contextlib.redirect_stdout(io.StringIO()) as stdout:
                status = self.probe.main()
            self.assertEqual(process.call_args.args[0][:4],
                             ["timeout", "--kill-after=10s", "60s", "bash"])
            self.assertEqual(process.call_args.args[0][-1], "--check-license")
            self.assertEqual(process.call_args.kwargs["stderr"], subprocess.STDOUT)
            self.assertIn(f"Probe exit status: {returncode}", log.read_text())
            self.assertIn(output, log.read_text())
            return status, github_output.read_text(), stdout.getvalue()

    def test_license_exit_code_skips_regardless_of_diagnostic_text(self):
        for text in (self.NO_LICENSE_OUTPUT, "License expired.\n", "", self.AVAILABLE_OUTPUT):
            with self.subTest(text=text):
                status, output, report = self.run_probe(3, text)
                self.assertEqual(status, 0)
                self.assertEqual(output, "status=unavailable\n")
                self.assertIn("::warning::", report)

    def test_confirmed_success_enables_rendering(self):
        for text in (self.AVAILABLE_OUTPUT, self.NO_LICENSE_OUTPUT + self.AVAILABLE_OUTPUT):
            with self.subTest(text=text):
                status, output, report = self.run_probe(0, text)
                self.assertEqual(status, 0)
                self.assertEqual(output, "status=available\n")
                self.assertNotIn("::warning::", report)

    def test_other_failures_and_timeouts_are_not_mistaken_for_no_license(self):
        for returncode, text in (
            (0, ""), (0, self.NO_LICENSE_OUTPUT),
            (1, self.NO_LICENSE_OUTPUT), (1, "ImportError: missing hou\n"),
            (4, self.NO_LICENSE_OUTPUT), (64, self.NO_LICENSE_OUTPUT),
            (124, self.NO_LICENSE_OUTPUT), (137, self.NO_LICENSE_OUTPUT),
            (1, self.AVAILABLE_OUTPUT),
        ):
            with self.subTest(returncode=returncode, text=text):
                status, output, report = self.run_probe(returncode, text)
                self.assertNotEqual(status, 0)
                self.assertEqual(output, "status=error\n")
                self.assertIn("::error::", report)


if __name__ == "__main__":
    unittest.main()
