"""macOS の本家 Mozc と Asteria を同じ一時ホームで検査する。"""

import argparse
import os
import plistlib
import shutil
import signal
import subprocess
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory


def identifiers(app, src):
    def plist(path):
        return plistlib.loads(path.read_bytes())

    info = plist(app / "Contents/Info.plist")
    prefix = info["CFBundleIdentifier"]
    modes = info["ComponentInputModeDict"]["tsInputModeListKey"]
    sources = {mode["TISInputSourceID"] for mode in modes.values()}
    if len(sources) != 5 or prefix + ".base" not in sources:
        raise ValueError(f"{app}: {sources}")
    ids = {prefix, info["InputMethodConnectionName"], *sources}
    for helper in (app / "Contents/Resources").glob("*.app"):
        ids.add(plist(helper / "Contents/Info.plist")["CFBundleIdentifier"])
    for role in ("Converter", "Renderer"):
        label = f"{prefix}.{role}"
        job = plist(src / "mac/installer/LaunchAgents" / (label + ".plist"))
        if job["Label"] != label or label not in ids or not job["MachServices"]:
            raise ValueError(f"{app}: {label}")
        ids.update(job["MachServices"])
    return ids


@contextmanager
def session(src, home):
    # session_handler_main は終了時に設定と学習を消す。ホームの変更が
    # 反映されない OS でも利用者のファイルを変更できないようにする。
    policy = (
        "(version 1)(allow default)(deny file-write*)"
        '(allow file-write* (subpath (param "ROOT")) (literal "/dev/null"))'
    )
    env = {
        k: v for k, v in os.environ.items() if not k.startswith(("KOTORI_", "ASTERIA_"))
    }
    env.update(HOME=str(home), CFFIXED_USER_HOME=str(home), KOTORI_MODEL_DIR=str(home))
    exe = src / "bazel-bin/session/session_handler_main"
    with subprocess.Popen(
        [
            "/usr/bin/sandbox-exec",
            "-D",
            f"ROOT={home}",
            "-p",
            policy,
            exe,
            "--dictionary=oss",
        ],
        cwd=home,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as proc:
        try:
            yield proc
            proc.stdin.close()
            if proc.wait(timeout=30):
                raise RuntimeError(f"{exe}: {proc.returncode}")
        finally:
            if proc.poll() is None:
                proc.kill()


def send(proc, commands):
    # RESET_CONTEXT が直前の確定を同期する。SHOW の空の読みを応答の末尾にする。
    proc.stdin.write(commands + "\nRESET_CONTEXT\nSHOW\n")
    proc.stdin.flush()
    signal.alarm(45)
    try:
        line = proc.stdout.readline()
    finally:
        signal.alarm(0)
    if line.strip() != "(0)":
        raise RuntimeError(f"{commands}: {line!r}")


def commit(proc, reading, word):
    send(
        proc,
        f"SEND_KEYS\t{reading}\nSUBMIT_CANDIDATE_BY_VALUE\t{word}\nEXPECT_RESULT\t{word}",
    )


def snapshot(profile):
    return {p.name: p.read_bytes() for p in profile.glob("*.db")}


def check_profiles(asteria, mozc, root):
    home = root / "home"
    support = home / "Library/Application Support"
    support.mkdir(parents=True)
    a, m = support / "Asteria", support / "Mozc"
    with session(asteria, home) as first, session(mozc, home) as second:
        send(first, "SEND_KEY\tON\nSET_CONFIG\tpunctuation_method\tCOMMA_KUTEN")
        config_a = (a / "config1.db").read_bytes()
        send(second, "SEND_KEY\tON\nSET_CONFIG\tpunctuation_method\tTOUTEN_PERIOD")
        before_a, before_m = snapshot(a), snapshot(m)
        if before_a["config1.db"] != config_a or config_a == before_m["config1.db"]:
            raise ValueError("句読点の設定を別々に保存できない")
        commit(first, "nihonn", "日本")
        after_a = snapshot(a)
        if snapshot(m) != before_m:
            raise ValueError("Asteria の確定で Mozc の DB が変化")
        commit(second, "toukyou", "東京")
        after_m = snapshot(m)
        if snapshot(a) != after_a:
            raise ValueError("Mozc の確定で Asteria の DB が変化")
        for name, old, new in (
            ("Asteria", before_a, after_a),
            ("Mozc", before_m, after_m),
        ):
            changed = [
                db
                for db in (".history.db", "segment.db", "boundary.db")
                if new.get(db) and new[db] != old.get(db)
            ]
            if ".history.db" not in changed or not new["config1.db"]:
                raise ValueError(f"{name}: 設定または学習の書き込みを確認できない")
            print(name, changed)
        saved = root / "saved"
        shutil.copytree(home, saved)
    for src, comma, period in ((asteria, ",", "。"), (mozc, "、", "．")):
        with session(src, saved) as proc:
            send(proc, f"SEND_KEY\tON\nSEND_KEY\t,\nEXPECT_PREEDIT\t{comma}")
            send(proc, f"SEND_KEY\t.\nEXPECT_PREEDIT\t{period}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("asteria_app", "asteria_src", "mozc_app", "mozc_src"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    common = identifiers(args.asteria_app, args.asteria_src) & identifiers(
        args.mozc_app, args.mozc_src
    )
    if common:
        raise ValueError(f"識別子の重複: {common}")

    def timeout(signum, frame):
        raise TimeoutError("入力セッションが応答しません")

    signal.signal(signal.SIGALRM, timeout)
    with TemporaryDirectory() as tmp:
        check_profiles(
            args.asteria_src.resolve(), args.mozc_src.resolve(), Path(tmp).resolve()
        )
    print("OK")
