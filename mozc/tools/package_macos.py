"""stage_macos.sh の出力からローカル検証用の Apple Silicon 版を作る。"""

import argparse
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from check_macos_bundle import BUNDLE_ID, check_bundle

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
PACKAGE = "org.asteria.pkg.JapaneseInput"


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def add_licenses(src, res):
    for name in ("zenz", "tinyswallow", "third-party", "fast-collocations"):
        notice = f"NOTICE-{name}.txt"
        if (res / notice).read_bytes() != (src / "data/kotori" / notice).read_bytes():
            raise ValueError(notice)
    shutil.copyfile(ROOT / "LICENSE", res / "LICENSE-Asteria.txt")
    shutil.copyfile(ROOT / "docs/licenses.md", res / "licenses.md")
    for name in ("GPL-3.0", "LGPL-3.0"):
        shutil.copyfile(src / f"third_party/qt_src/LICENSES/{name}-only.txt",
                        res / f"LICENSE-{name}.txt")
    llama = ROOT / "third_party/llama.cpp/LICENSE"
    shutil.copyfile(llama, res / "LICENSE-llama.cpp.txt")
    dictionary = ROOT / "data/dict-src/mozc"
    with (res / "THIRD_PARTY_NOTICES.txt").open("wb") as out:
        run("cargo", "about", "generate", "--locked", "--target", "aarch64-apple-darwin",
            "--manifest-path", ROOT / "crates/asteria-engine-ffi/Cargo.toml",
            "about.hbs", cwd=ROOT, stdout=out)
        for file in (llama, dictionary / "LICENSE", dictionary / "README.txt"):
            out.write(f"\n\n{file.relative_to(ROOT)}\n\n".encode())
            out.write(file.read_bytes())


def build(src, staged, output, work):
    check_bundle(staged, src)
    installer = src / "mac/installer"
    library = work / "root/Library"
    app = library / "Input Methods/Asteria.app"
    app.parent.mkdir(parents=True)
    run("ditto", staged, app)
    res = app / "Contents/Resources"
    run("shasum", "-a", "256", "-c", TOOLS / "macos-data.sha256", cwd=res)
    add_licenses(src, res)
    engine = res / "libasteria_engine.dylib"
    run("install_name_tool", "-id", "@rpath/" + engine.name, engine)
    run("codesign", "--force", "--sign", "-", engine)
    run("codesign", "--force", "--sign", "-", app)
    check_bundle(app, src)

    agents = library / "LaunchAgents"
    agents.mkdir()
    for name in ("Converter", "Renderer"):
        file = f"{BUNDLE_ID}.{name}.plist"
        shutil.copyfile(installer / "LaunchAgents" / file, agents / file)
        (agents / file).chmod(0o644)

    # Mozc mac/build_package.py と同様に登録を保つ。別の場所の同名アプリを更新しない。
    plist = work / "component.plist"
    run("pkgbuild", "--analyze", "--root", work / "root", plist)
    components = plistlib.loads(plist.read_bytes())
    if [item["RootRelativeBundlePath"] for item in components] != [str(app.relative_to(work / "root"))]:
        raise ValueError("Unexpected package layout")
    for item in components:
        item["BundleOverwriteAction"] = ""
        item["BundleIsRelocatable"] = False
    plist.write_bytes(plistlib.dumps(components))
    version = (ROOT / "mozc/VERSION").read_text().strip()
    dist = ET.parse(installer / "distribution.xml")
    ref = dist.find(f"./pkg-ref[@id='{PACKAGE}'][@version]")
    if ref is None or ref.text != "Asteria.pkg":
        raise ValueError("Unexpected Mozc distribution")
    ref.set("version", version)
    ref.set("onConclusion", "RequireLogout")
    dist.find("./options[@hostArchitectures]").set("hostArchitectures", "arm64")
    ET.SubElement(dist.getroot(), "license", file="LICENSE-Asteria.txt")
    dist.write(work / "distribution.xml", encoding="utf-8")
    (work / "Resources").mkdir()
    shutil.copy(res / "LICENSE-Asteria.txt", work / "Resources")
    (work / "scripts").mkdir()
    shutil.copy(TOOLS / "macos/preinstall", work / "scripts")
    run("pkgbuild", "--root", "root", "--component-plist", plist, "--identifier",
        PACKAGE, "--version", version, "--scripts", "scripts", "Asteria.pkg", cwd=work)
    run("productbuild", "--distribution", "distribution.xml", "--resources", "Resources",
        "product.pkg", cwd=work)
    (work / "product.pkg").rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("src", type=Path)
    parser.add_argument("app", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists() or args.output.suffix != ".pkg":
        parser.error("新しい .pkg の出力先を指定してください")
    with tempfile.TemporaryDirectory(dir=args.output.resolve().parent) as tmp:
        build(args.src.resolve(), args.app.resolve(), args.output.resolve(), Path(tmp))
