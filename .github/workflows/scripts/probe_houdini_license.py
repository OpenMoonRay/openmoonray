"""Probe Linux Houdini licensing without hiding unrelated startup failures."""
import argparse
import os
from pathlib import Path
import subprocess


REPO = Path(__file__).resolve().parents[3]
AVAILABLE = "MOONRAY_HOUDINI_LICENSE_AVAILABLE"


def classify(returncode, output):
    lines = {line.strip() for line in output.splitlines()}
    if returncode == 0 and AVAILABLE in lines:
        return "available"
    # SideFX UT_Exit::EXIT_LICENSE_ERROR; see building/MAINTAINERS.md#b040.
    if returncode == 3:
        return "unavailable"
    return "error"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", required=True, type=Path)
    args = parser.parse_args()
    args.log.parent.mkdir(parents=True, exist_ok=True)

    result = subprocess.run(
        ["timeout", "--kill-after=10s", "60s", "bash",
         str(REPO / "building/scripts/smoke-test-houdini.sh"), "--check-license"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    report = result.stdout + f"\nProbe exit status: {result.returncode}\n"
    args.log.write_text(report)
    print(report, end="", flush=True)

    status = classify(result.returncode, result.stdout)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            output.write(f"status={status}\n")
    if status == "unavailable":
        print("::warning::Houdini runtime validation will be skipped: no license available.")
    elif status == "error":
        print("::error::Houdini license probe failed unexpectedly; refusing to skip runtime validation.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
