#!/usr/bin/env bash
# Apple Silicon の配布用。モデル・辞書の準備は docs/DEVELOPMENT.md を参照。
set -euo pipefail
src=$(cd "${1:?Mozc の src を指定}" && pwd)
out=${2:?新規の出力先を指定}
[[ $(uname -sm) == "Darwin arm64" ]]
xcrun metal -v
test ! -e "$out/Asteria.app" || { echo "出力先に Asteria.app があります" >&2; exit 1; }
mkdir -p "$out"
out=$(cd "$out" && pwd)
cd "$(dirname "$0")/../.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
# 同じ llama.cpp の Metal ライブラリを Rust と Mozc で共有する。
# 古いビルドの成果物を拾わないよう、今回 Cargo が選んだ出力先だけを使う。
ASTERIA_PRECOMPILE_METAL=1 cargo build --release --locked -p asteria-engine-ffi -p asteria-dictc \
  --message-format=json-render-diagnostics > "$work/cargo.jsonl"
metal=$(python3 - "$work/cargo.jsonl" <<'PY'
import json
from pathlib import Path
import sys

with open(sys.argv[1], encoding="utf-8") as f:
    (directory,) = (Path(msg["out_dir"]) / "bin" for msg in map(json.loads, f)
                    if msg["reason"] == "build-script-executed"
                    and "/asteria-lm#" in msg["package_id"])
print(directory)
PY
)
test -s "$metal/default.metallib"
flags=(--config release_build --jobs=4 --define=asteria_precompile_metal=true
       --define=asteria_short_lexicon=false --define=asteria_name_lexicon=true)
(cd "$src" && bazelisk build "${flags[@]}" //mac:mozc_macos //converter:converter_main \
  //session:session_handler_main //server:mozc_server)
# アプリは CLI と異なる構成の bazel-out に置かれる。
archive=$(cd "$src" && bazelisk cquery "${flags[@]}" --output=files //mac:mozc_macos |
  grep '/mac/mozc_macos[.]zip$')
bash mozc/tools/stage_macos.sh "$src" "$src/$archive" "$out" "$metal"
