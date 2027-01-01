"""Exercise the converter in a disposable copy of the staged macOS bundle."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time


def run(src, app, profile):
    profile.mkdir()
    exe = app / "Contents/Resources/AsteriaConverter.app/Contents/MacOS/AsteriaConverter"
    env = {k: v for k, v in os.environ.items() if not k.startswith(("KOTORI_", "ASTERIA_"))}
    env["KOTORI_LM_DEBUG"] = "1"
    cwd = src / "bazel-bin/converter/converter_main.runfiles/_main"
    with (profile / "output").open("w+") as output, subprocess.Popen(
        [exe, f"--user_profile_dir={profile}"], cwd=cwd, env=env,
        stdin=subprocess.PIPE, stdout=output, stderr=subprocess.STDOUT, text=True,
    ) as proc:
        try:
            for _ in range(60):
                proc.stdin.write("start きょうはいいてんきです\n")
                proc.stdin.flush()
                time.sleep(2)
                log = (profile / "output").read_text()
                status = profile / "kotori_ai_status.txt"
                if status.exists() and ("ai=0 " in log or "state=error" in status.read_text()):
                    break
            proc.communicate("start あおにしき\n", timeout=60)
            if proc.returncode:
                raise RuntimeError(f"converter exited with {proc.returncode}")
        finally:
            if proc.poll() is None:
                proc.kill()
    return (profile / "output").read_text(), status.read_text()


def check(app, src, work):
    # Keep the actual helper's bundle ID and path, without registering a Mach service.
    copy = work / "Asteria.app"
    subprocess.run(["cp", "-cR", app, copy], check=True)
    resources = copy / "Contents/Resources"
    helper = resources / "AsteriaConverter.app"
    exe = helper / "Contents/MacOS/AsteriaConverter"
    shaders = helper / "Contents/Resources"
    for shader in shaders.glob("*.metallib"):
        assert (exe.parent / shader.name).samefile(shader), shader.name
    exe.unlink()
    shutil.copy2(src / "bazel-bin/converter/converter_main", exe)
    subprocess.run(["codesign", "-f", "-s", "-", helper], check=True)
    log, status = run(src, copy, work / "full")
    print(status, flush=True)
    print(*[line for line in log.splitlines() if "asteria-engine" in line][:6], sep="\n")
    assert str(resources / "asteria_system.dict") in log
    assert "ai=0 " in log and "安青錦" in log
    for model in resources.glob("*.gguf"):
        model.unlink()
    log, status = run(src, copy, work / "empty")
    print(status, flush=True)
    assert "state=error" in status and "今日は" in log and "安青錦" in log
    assert "ai=0 " not in log


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    parser.add_argument("src", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="入力 test ") as tmp:
        check(args.app.resolve(), args.src.resolve(), Path(tmp))
