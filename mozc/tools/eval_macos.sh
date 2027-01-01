#!/usr/bin/env bash
# 同じモデル・辞書で順番に測る。ビルドや別の評価と同時に実行しない。
set -euo pipefail
src=$(cd "${1:?Mozc の src を指定}" && pwd)
models=$(cd "${2:?Asteria.app を指定}/Contents/Resources" && pwd)
mkdir -p "$(dirname "${3:?新規の結果ディレクトリを指定}")"
mkdir "$3"
out=$(cd "$3" && pwd)
cd "$(dirname "$0")/../.."
root=$PWD
for key in ${!KOTORI_@} ${!ASTERIA_@} ${!GGML_@}; do unset "$key"; done
converter="$src/bazel-bin/converter/converter_main"
session="$src/bazel-bin/session/session_handler_main"
engine="$models/libasteria_engine.dylib"
test -x "$converter" && test -x "$session" && test -f "$engine" || {
  echo "変換器、セッション、エンジンのいずれかがありません" >&2
  exit 1
}
(cd "$models" && shasum -a 256 -c "$root/mozc/tools/macos-data.sha256")
shasum -a 256 "$converter" "$session" "$engine" > "$out/binaries.sha256"
bash eval/fetch.sh
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir "$work/empty"
# ggml はアプリではバンドル内、CLI では実行ファイルの隣を探す。
shaders="$models/AsteriaConverter.app/Contents/Resources"
if [[ -f "$shaders/default.metallib" ]]; then
  shasum -a 256 "$shaders/"*.metallib >> "$out/binaries.sha256"
  cp "$shaders/"*.metallib "$work/"
  for exe in "$converter" "$session"; do
    cp "$exe" "$work/"
    ln -s "$exe.runfiles" "$work/$(basename "$exe").runfiles"
  done
  converter="$work/converter_main"
  session="$work/session_handler_main"
fi
export KOTORI_INSTALL_DIR="$models" KOTORI_MODEL_DIR="$models" KOTORI_RUNTIME_DIR="$models"
export ASTERIA_ENGINE_DLL="$engine" ASTERIA_ENGINE_DICT="$models/asteria_system.dict"

# 起動直後に入力を開始する。準備完了の通知を待つ通常測定とは分ける。
for attempt in 1 2 3 slow; do
  library=$engine
  if [[ $attempt == slow ]]; then
    # 元の dylib の ID はビルド時の絶対パス。検査用コピーだけを書き換える。
    cp "$engine" "$work/engine.dylib"
    install_name_tool -id @loader_path/engine.dylib "$work/engine.dylib"
    codesign -f -s - "$work/engine.dylib"
    library="$work/slow.dylib"
    xcrun clang -dynamiclib -I"$src/rewriter" mozc/tools/slow_macos_engine.c \
      -Xlinker -reexport_library -Xlinker "$work/engine.dylib" -o "$library"
  fi
  python3 mozc/tools/session_eval.py "$session" --cold --models "$models" --context \
    --data eval/sets/asteria-daily.json --n 1 --key-interval 80 --immediate-space --timeline \
    ASTERIA_ENGINE_DLL="$library" KOTORI_LM_DEBUG=1 --out "$out/cold-$attempt.json"
  python3 - "$out/cold-$attempt.json" <<'PY'
import json
from pathlib import Path
import sys

with open(sys.argv[1], encoding="utf-8") as f:
    (cold,) = json.load(f)
if cold.get("skipped") or cold["timed_out"] or not cold["ok"]:
    raise SystemExit("起動直後の変換に失敗")
trace = Path(sys.argv[1] + ".timeline.txt").read_text(encoding="utf-8")
if not any(f'reading={cold["input"]} ' in line and " ai=0 " in line for line in trace.splitlines()):
    raise SystemExit("起動直後の AI 採点を確認できません")
print(f'{Path(sys.argv[1]).stem}: Space {cold["space_to_candidate_ms"]:.1f} ms、最長打鍵 {cold["key_max_ms"]:.1f} ms')
if Path(sys.argv[1]).stem == "cold-slow":
    if "test open delay 2000ms" not in trace or cold["key_max_ms"] >= 1000:
        raise SystemExit("エンジン起動中の打鍵応答を確認できません")
PY
done

python3 mozc/tools/session_eval.py "$session" --models "$models" --context \
  --data eval/sets/asteria-daily.json --n 40 --key-interval 80 --immediate-space --out "$out/session.json"
grep -Fxq 'gpu_usable=1' "$out/session.json.ai_status.txt"

# Windows の既存記録と同じく最初の 12 問を除く。初回の打ち切りも別に報告する。
python3 - "$out/session.json" <<'PY'
import json
import math
import sys

with open(sys.argv[1], encoding="utf-8") as f:
    rows = json.load(f)
if len(rows) != 40 or any(r.get("skipped") for r in rows):
    raise SystemExit("Space の測定が 40 問そろっていません")
timeouts = [r["index"] for r in rows if r["timed_out"]]
if timeouts:
    raise SystemExit(f"Space 後に候補が届かず打ち切り {timeouts}")
print(f'初回 {rows[0]["space_to_candidate_ms"]:.1f} ms、第一候補正解 {sum(r["ok"] for r in rows)}/40')
times = sorted(r["space_to_candidate_ms"] for r in rows[12:])
# session_eval.py が使う中央値は偶数件のとき中央 2 件の大きい方。
print(f"Space 13〜40 問目: 中央値 {times[len(times)//2]:.1f} ms、"
      f"p90 {times[math.ceil(len(times)*.90)-1]:.1f} ms、"
      f"p95 {times[math.ceil(len(times)*.95)-1]:.1f} ms、最大 {times[-1]:.1f} ms")
PY

for data in eval/data/ajimee-bench.json eval/sets/asteria-daily.json; do
  for mode in mozc asteria; do
    name="$out/$mode-$(basename "$data" .json)"
    echo "$name"
    (
      if [[ $mode == mozc ]]; then
        unset ASTERIA_ENGINE_DLL ASTERIA_ENGINE_DICT
        export ASTERIA_RUST_ENGINE=0 KOTORI_MODEL_DIR="$work/empty" KOTORI_RUNTIME_DIR="$work/empty"
      fi
      KOTORI_LM_PRELOAD=0 KOTORI_LM_DEBUG=1 python3 mozc/eval_baseline.py "$converter" \
        --context --data "$data" --out "$name.json" --stderr "$name.stderr" > "$name.log"
      head -1 "$name.log"
      if [[ $mode == asteria ]]; then
        grep -qE '^\[asteria-engine\] reading=.* ai=0 ' "$name.stderr" || {
          echo "AI エンジンの変換を確認できません" >&2
          exit 1
        }
      fi
    )
  done
done

python3 mozc/tools/test_macos_fallback.py "$converter" "$models/../.." | tee "$out/fallback.log"

# 予測・負荷試験の CLI にはプロファイル引数がないため、一時ディレクトリを渡す。
export KOTORI_CONVERTER_MAIN="$work/converter" EVAL_CONVERTER="$converter" EVAL_WORK="$work"
ln -s "$converter.runfiles" "$work/converter.runfiles"
cat > "$work/converter" <<'WRAPPER'
#!/bin/bash
set -e
profile=$(mktemp -d "$EVAL_WORK/profile.XXXXXX")
exec "$EVAL_CONVERTER" --user_profile_dir="$profile" "$@"
WRAPPER
chmod +x "$work/converter"
python3 mozc/eval_predict.py "$work/converter" --warm 1 --suggest \
  --data eval/sets/asteria-predict.json --out "$out/predictions.json" | tee "$out/predictions.log"
python3 -u mozc/tools/stress_test.py | tee "$out/stress.log"
grep -Fxq 'exit 0 commands 381' "$out/stress.log"
if grep -q '^HANG' "$out/stress.log"; then exit 1; fi
shasum -a 256 -c "$out/binaries.sha256"
