#!/usr/bin/env bash
# Apple Silicon 用。新規にチェックアウトした Mozc に一度だけ適用する。
set -euo pipefail
cd "$(dirname "$0")/../.."
tree=$(cd "${1:?新規の Mozc チェックアウトを指定}" && pwd)
src="$tree/src"
[[ $(uname -sm) == "Darwin arm64" ]] || exit 1
git -C "$tree" diff --quiet HEAD || { echo "Mozc に変更があります" >&2; exit 1; }
for patch in "$PWD"/mozc/patches/*.patch; do
  git -C "$tree" apply --whitespace=nowarn "$patch"
done
(cd "$src" && python3 build_tools/update_deps.py --noqt --nondk)
python3 mozc/tools/gen_single_kanji_extra.py --mozc-src "$src"
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
python3 training/collocations/stage.py \
  --baseline "$src/data/dictionary_oss/collocation.txt" --out "$out/data"
cp "$out"/data/{fast_collocations.txt,fast_collocations.json,NOTICE-fast-collocations.txt} "$src/data/kotori/"
cd "$src"
flags=(--config release_build --define=asteria_short_lexicon=false --jobs=4)
bazelisk build "${flags[@]}" //converter:converter_main //server:mozc_server
bazelisk test "${flags[@]}" --test_output=errors \
  //base:kotori_diagnostics_test //rewriter:lm_rewriter_test //rewriter:llama_runtime_test \
  //session:session_test //mac:keycode_map_test //mac:mozc_imk_input_controller_test \
  //mac:renderer_receiver_test
