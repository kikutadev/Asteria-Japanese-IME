"""Check a built Asteria.app against the LaunchAgents in the patched Mozc tree."""

import argparse
from pathlib import Path
import plistlib
import subprocess


BUNDLE_ID = "org.asteria.inputmethod.Japanese"


def check_bundle(app: Path, src: Path) -> None:
    subprocess.run(["codesign", "--verify", "--deep", "--strict", app], check=True)
    contents = app / "Contents"
    resources = contents / "Resources"
    info = plistlib.loads((contents / "Info.plist").read_bytes())
    if (app.name, info["CFBundleIdentifier"], info["CFBundleExecutable"]) != (
        "Asteria.app", BUNDLE_ID, "Asteria"
    ):
        raise ValueError("Unexpected input method identity")
    modes = info["ComponentInputModeDict"]["tsInputModeListKey"]
    ids = {mode["TISInputSourceID"] for mode in modes.values()}
    expected = {"base", "Katakana", "HalfWidthKana", "FullWidthRoman", "Roman"}
    if ids != {f"{BUNDLE_ID}.{name}" for name in expected}:
        raise ValueError(f"Unexpected input modes: {ids}")
    if (resources / info["tsInputMethodIconFileKey"]).read_bytes() != (
        src / "data/images/mac/asteria/product_icon.icns"
    ).read_bytes():
        raise ValueError("Input source icon differs from the Asteria icon")
    for helper in resources.glob("*.app"):
        bundle = plistlib.loads((helper / "Contents/Info.plist").read_bytes())
        if not bundle["CFBundleIdentifier"].startswith(BUNDLE_ID + "."):
            raise ValueError(f"Foreign bundle identifier in {helper}")
    for name, endpoint in (("Converter", "session"), ("Renderer", "renderer")):
        label = f"{BUNDLE_ID}.{name}"
        agent = src / "mac/installer/LaunchAgents" / f"{label}.plist"
        job = plistlib.loads(agent.read_bytes())
        if job["Label"] != label or job["MachServices"] != {f"{label}.{endpoint}": True}:
            raise ValueError(f"Unexpected Mach service in {agent}")
        relative = Path(job["Program"]).relative_to("/Library/Input Methods/Asteria.app")
        executable = app / relative
        if not executable.is_file() or executable.name != f"Asteria{name}":
            raise ValueError(f"Missing or misnamed helper: {executable}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    parser.add_argument("src", type=Path, help="patched Mozc src directory")
    args = parser.parse_args()
    check_bundle(args.app, args.src)
