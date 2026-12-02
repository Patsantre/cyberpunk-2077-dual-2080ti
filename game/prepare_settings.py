"""Write the tested Cyberpunk 2077 graphics settings to a new UserSettings.json copy."""
import argparse
import json
from pathlib import Path

resolutions = ("3840x2160", "2560x1440", "2304x1296", "2048x1152",
               "1920x1080", "1600x900", "1280x720", "960x540")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("input", type=Path, help="existing Cyberpunk 2077 v2.5 UserSettings.json")
parser.add_argument("output", type=Path, help="new file for a test prefix")
parser.add_argument("--cap", type=int, choices=(0, 30), required=True, help="0 disables the game limiter")
parser.add_argument("--resolution", choices=resolutions, default="2560x1440")
parser.add_argument("--windowed", action="store_true", help="select the windowed diagnostic path")
args = parser.parse_args()
source = json.loads(args.input.read_bytes())
# These controls get their option lists from the current display and renderer.
dynamic = {
    "QuickPresets": ("Low", 1),
    "ResolutionScaling": ("Off", 0),
    "HDRModes": ("None", 0),
    "DLSS": ("Off", 0),
    "Resolution": (args.resolution, 0),
}
if args.windowed:
    dynamic["WindowMode"] = ("Windowed", 0)
fixed = {
    "TextureQuality": "Low", "CrowdDensity": "Low",
    "RayTracing": False, "RayTracedReflections": False, "RayTracedSunShadows": False,
    "RayTracedLocalShadows": False, "RayTracedPathTracing": False,
    "MaximumFPS_OnOff": bool(args.cap), "MaximumFPS_Value": args.cap or 60,
    "DLSSFrameGen": False, "FSR3_FrameGeneration": False, "DynamicResolutionScaling": False,
    "FilmGrain": False, "ChromaticAberration": False, "DepthOfField": False,
    "LensFlares": False, "MotionBlur": "Off", "Vignette": False,
}
for group in source["data"]:
    for option in group["options"]:
        name = option["name"]
        if name in dynamic:
            option["value"], option["index"] = dynamic[name]
        elif name in fixed:
            option["value"] = fixed[name]
            if "values" in option:
                option["index"] = option["values"].index(option["value"])
        elif group["group_name"] == "/graphics/advanced":
            if option["type"] == "bool":
                option["value"] = False
            elif option.get("values"):
                option["index"] = 0
                option["value"] = option["values"][0]
with args.output.open("x", encoding="utf-8") as output:
    json.dump(source, output, ensure_ascii=False, indent=4)
    output.write("\n")
