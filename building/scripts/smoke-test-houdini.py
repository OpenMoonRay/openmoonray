"""Load hdMoonray and render a small USD scene using Houdini's Python/USD."""
# B039: see building/MAINTAINERS.md#b039 (no fallback renderer or stale images).
import argparse
import importlib.util
from pathlib import Path

import hou
import pxr
from pxr import Plug, Usd, UsdAppUtils, UsdGeom


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene")
    parser.add_argument("image")
    parser.add_argument("--loader-diagnostics-dir")
    args = parser.parse_args()

    print(f"Houdini: {hou.applicationVersionString()}", flush=True)
    print(f"USD: {Usd.GetVersion()} ({list(pxr.__path__)})", flush=True)

    plugin = Plug.Registry().GetPluginWithName("hd_moonray")
    if not plugin:
        raise RuntimeError("Houdini USD did not discover the hd_moonray plugin")
    print(f"hd_moonray: {plugin.path}", flush=True)
    if not plugin.Load():
        raise RuntimeError("Houdini USD could not load the hd_moonray plugin")

    stage = Usd.Stage.Open(args.scene)
    if not stage:
        raise RuntimeError(f"Could not open smoke scene: {args.scene}")
    camera = UsdGeom.Camera(stage.GetPrimAtPath("/shot_cam"))
    if not camera:
        raise RuntimeError("Smoke scene has no /shot_cam camera")

    renderer = "HdMoonrayRendererPlugin"
    recorder = UsdAppUtils.FrameRecorder(renderer, False)
    if recorder.GetCurrentRendererId() != renderer:
        raise RuntimeError("FrameRecorder did not select Moonray; refusing a fallback render")
    recorder.SetImageWidth(256)
    recorder.SetCameraLightEnabled(False)
    recorder.SetColorCorrectionMode("disabled")
    if not recorder.Record(stage, camera, Usd.TimeCode.Default(), args.image):
        raise RuntimeError(f"FrameRecorder failed to render: {args.image}")
    image = Path(args.image)
    if not image.is_file() or image.stat().st_size == 0:
        raise RuntimeError(f"Render did not produce a nonempty image: {image}")
    print(f"Rendered: {image}", flush=True)
    if args.loader_diagnostics_dir:
        spec = importlib.util.spec_from_file_location(
            "houdini_loader_probe", Path(__file__).with_name("probe-houdini-loader.py")
        )
        probe = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(probe)
        probe.record_runtime(args.loader_diagnostics_dir)


if __name__ == "__main__":
    main()
