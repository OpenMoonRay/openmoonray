"""Prepare a readable, branch-isolated CI workspace and optionally clean one profile."""
# B030: see building/MAINTAINERS.md#b030 (runner workspace isolation).
import argparse
import base64
import os
from pathlib import Path
import re
import shutil
import subprocess


def branch_directory(ref):
    prefix = ""
    if ref.startswith("refs/heads/"):
        name = ref.removeprefix("refs/heads/")
    else:
        name = ref
        prefix = "_ref-"
    # Keep paths compatible with Boost.Build rules and generated C++ binary symbols.
    # Escape underscores too so literal escape-like branch names cannot collide.
    return prefix + "".join(
        chr(byte) if byte in b"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-" else f"_{byte:02X}"
        for byte in name.encode("utf-8")
    )


def prepare(profile, clean, checkout=False):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", profile):
        raise ValueError(f"Unsafe CI profile directory name: {profile!r}")
    ref = os.environ["GITHUB_REF"]
    branch = branch_directory(ref)
    if not branch:
        raise ValueError("Empty branch directory")
    if len(branch) > 240:
        raise ValueError("Encoded branch name exceeds the CI directory name limit (240 bytes)")
    base = Path(os.environ["RUNNER_TEMP"]).resolve().parent / "build-recipe-validation"
    if base.is_symlink():
        raise RuntimeError(f"Workspace base must not be a symlink: {base}")
    base.mkdir(exist_ok=True)
    root = base / branch
    if root.is_symlink():
        raise RuntimeError(f"Workspace must not be a symlink: {root}")
    root.mkdir(exist_ok=True)
    marker = root / ".repository"
    if marker.is_symlink():
        raise RuntimeError(f"Repository marker must not be a symlink: {marker}")
    repository = os.environ["GITHUB_REPOSITORY"]
    if marker.exists() and marker.read_text().strip() != repository:
        raise RuntimeError(f"Workspace belongs to another repository: {root}")
    ref_marker = root / ".ref"
    if ref_marker.is_symlink():
        raise RuntimeError(f"Ref marker must not be a symlink: {ref_marker}")
    if ref_marker.exists() and ref_marker.read_text().strip() != ref:
        raise RuntimeError(f"Workspace ref collision (possibly case-only branch names): {root}")
    marker.write_text(repository + "\n")
    ref_marker.write_text(ref + "\n")
    action_workspace = Path(os.environ["GITHUB_WORKSPACE"])
    if action_workspace.is_symlink():
        raise RuntimeError(f"Actions workspace must not be a symlink: {action_workspace}")
    if action_workspace.exists() and not action_workspace.is_dir():
        raise RuntimeError(f"Actions workspace is not a directory: {action_workspace}")
    action_workspace.mkdir(parents=True, exist_ok=True)
    source = root / "checkout"
    if checkout:
        token = os.environ["GH_TOKEN"]
        revision = os.environ["GITHUB_SHA"]
        if source.is_symlink():
            raise RuntimeError(f"Checkout must not be a symlink: {source}")
        if source.exists():
            shutil.rmtree(source)
        authorization = base64.b64encode(
            ("x-access-token:" + token).encode()
        ).decode()
        environment = os.environ.copy()
        index = int(environment.get("GIT_CONFIG_COUNT", "0"))
        environment.update({
            "GIT_CONFIG_COUNT": str(index + 1),
            f"GIT_CONFIG_KEY_{index}": "http.https://github.com/.extraheader",
            f"GIT_CONFIG_VALUE_{index}": f"AUTHORIZATION: basic {authorization}",
        })
        git = ["git"]
        subprocess.run(
            git + ["clone", "--no-checkout",
                   f"https://github.com/{repository}.git", str(source)], check=True, env=environment,
        )
        subprocess.run(git + ["-C", str(source), "lfs", "install", "--local"], check=True, env=environment)
        subprocess.run(
            git + ["-C", str(source), "checkout", "--detach", revision],
            check=True, env=environment,
        )
        subprocess.run(
            git + ["-C", str(source), "submodule", "update", "--init", "--recursive"],
            check=True, env=environment,
        )
    if clean:
        for folder, name in (
            ("build", profile), ("build-moonray", profile + "-release"),
            ("build", profile + "-preset-check"),
            ("install", profile + "-deps"), ("install", profile + "-moonray-release"),
            ("context", profile), ("logs", profile),
        ):
            parent = root / folder
            if parent.is_symlink():
                raise RuntimeError(f"Workspace directory must not be a symlink: {parent}")
            target = parent / name
            if target.is_symlink():
                raise RuntimeError(f"Clean target must not be a symlink: {target}")
            if target.exists():
                shutil.rmtree(target)
    with open(os.environ["GITHUB_ENV"], "a") as output:
        output.write(
            f"MOONRAY_WORK_ROOT={root}\nMOONRAY_CI_PROFILE={profile}\nMOONRAY_CHECKOUT={source}\n"
        )
    print(f"Build workspace: {root}", flush=True)
    print(f"Profile: {profile} (clean={clean})", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile")
    parser.add_argument("--clean", choices=("true", "false"), default="false")
    parser.add_argument("--checkout", action="store_true", help="Clone this run's exact commit into the isolated checkout")
    args = parser.parse_args()
    prepare(args.profile, args.clean == "true", args.checkout)


if __name__ == "__main__":
    main()
