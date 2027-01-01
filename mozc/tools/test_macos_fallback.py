"""Apple Silicon の converter_main で Metal、CPU、辞書の連続変換を検査する。"""

import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

MODEL = "zenz-v2.5-small-q8_0.gguf"
READINGS = ("きょうはいいてんきです", "あしたはあめです", "きょうはいいてんきです")
EXPECTED = ["今日はいい天気です", "明日は雨です", "今日はいい天気です"]


def verify(mode, output, log):
    # 文節の数が変わっても、各入力の第一候補を一文に戻して比べる。
    blocks = re.split(r"^---------- Segment 0/", output, flags=re.M)[1:]
    tops = ["".join(re.findall(r"^  0/\d+ (.+)$", block, re.M)) for block in blocks]
    if tops != EXPECTED:
        raise RuntimeError(f"{mode}: 第一候補 {tops!r}")

    # 転送後に推論が失敗することがある。最後の同一入力はキャッシュに当たりうる。
    gpu = re.search(r"offloaded [1-9]\d*/\d+ layers to GPU", log)
    ai = re.findall(r"^\[asteria-engine\] reading=(\S+) .* ai=0 ", log, re.M)
    if mode == "metal":
        ok = gpu and set(ai) == set(READINGS)
    else:
        scorer = int(mode != "broken")
        selected = re.findall(
            rf"^\[kotori\] select reading=(\S+) background=0 scorer={scorer} llm=0$",
            log, re.M,
        )
        ok = not gpu and not ai and tuple(selected) in (READINGS[:2], READINGS)
        if scorer:
            ok = ok and " zenz=-" in log
    if not ok:
        raise RuntimeError(f"{mode}: 想定外の変換経路\n{log[-2000:]}")
    print(mode, *tops, flush=True)


def run(exe, resources, mode, overrides):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("KOTORI_", "ASTERIA_", "GGML_"))}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "profile").mkdir()
        if mode == "broken":
            (root / MODEL).write_bytes(b"invalid")
        else:
            (root / MODEL).symlink_to(resources / MODEL)
        env.update(
            KOTORI_MODEL_DIR=tmp, KOTORI_RUNTIME_DIR=str(resources),
            ASTERIA_ENGINE_DLL=str(resources / "libasteria_engine.dylib"),
            ASTERIA_ENGINE_DICT=str(resources / "asteria_system.dict"),
            KOTORI_LM_DEBUG="1", KOTORI_LM_PRELOAD="0", ASTERIA_ENGINE_WAIT_LOADING="1",
            **overrides,
        )
        proc = subprocess.run(
            [exe, f"--user_profile_dir={root / 'profile'}", "--max_candidates_to_show=1"],
            cwd=Path(str(exe) + ".runfiles") / "_main", env=env,
            input="".join(f"s {r}\n" for r in READINGS),
            capture_output=True, encoding="utf-8", timeout=180,
        )
        if proc.returncode:
            raise RuntimeError(f"{mode}: exit {proc.returncode}\n{proc.stderr[-2000:]}")
        verify(mode, proc.stdout, proc.stderr)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("converter_main", type=Path)
    parser.add_argument("app", type=Path)
    args = parser.parse_args()
    for name, options in [
        ("metal", {}), ("cpu", {"KOTORI_LM_DEVICE": "cpu"}),
        ("no-metal", {"GGML_METAL_DEVICES": "0"}), ("broken", {}),
    ]:
        run(args.converter_main.absolute(), args.app.resolve() / "Contents/Resources", name, options)
