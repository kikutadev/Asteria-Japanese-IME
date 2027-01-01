"""展開済みの pkg を検査する。登録、起動、管理者権限は不要。"""

import argparse
import os
from pathlib import Path
import xml.etree.ElementTree as ET

from package_macos import BUNDLE_ID, PACKAGE, ROOT, TOOLS, check_bundle, run


def check(expanded, src):
    version = (ROOT / "mozc/VERSION").read_text().strip()
    dist = ET.parse(expanded / "Distribution")
    assert dist.find("./options[@hostArchitectures]").get("hostArchitectures") == "arm64"
    assert dist.find(f"./pkg-ref[@id='{PACKAGE}'][@onConclusion='RequireLogout']") is not None
    component = expanded / "Asteria.pkg"
    info = ET.parse(component / "PackageInfo").getroot()
    assert info.get("identifier") == PACKAGE and info.get("version") == version
    assert info.get("install-location", "/") == "/"
    assert not info.findall("./relocate/bundle")
    assert not info.findall("./upgrade-bundle/bundle")
    script = component / "Scripts/preinstall"
    assert os.access(script, os.X_OK)
    assert script.read_bytes() == (TOOLS / "macos/preinstall").read_bytes()
    payload = component / "Payload"
    app = payload / "Library/Input Methods/Asteria.app"
    agents = payload / "Library/LaunchAgents"
    expected = {agents / f"{BUNDLE_ID}.{name}.plist" for name in ("Converter", "Renderer")}
    for file in expected:
        assert file.read_bytes() == (src / "mac/installer/LaunchAgents" / file.name).read_bytes()
        assert file.stat().st_mode & 0o022 == 0
    for file in payload.rglob("*"):
        if file.is_symlink() or file.is_file():
            assert file in expected or app in file.resolve().parents, file
    check_bundle(app, src)
    res = app / "Contents/Resources"
    for name in ("LICENSE-Asteria.txt", "LICENSE-GPL-3.0.txt", "LICENSE-LGPL-3.0.txt",
                 "THIRD_PARTY_NOTICES.txt", "credits_en.html", "licenses.md",
                 "NOTICE-zenz.txt", "NOTICE-fast-collocations.txt", "NOTICE-third-party.txt",
                 "NOTICE-tinyswallow.txt", "libasteria_engine.dylib"):
        assert (res / name).stat().st_size > 0, name
    run("shasum", "-a", "256", "-c", TOOLS / "macos-data.sha256", cwd=res)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("expanded", type=Path)
    parser.add_argument("src", type=Path)
    args = parser.parse_args()
    check(args.expanded.resolve(), args.src.resolve())
