#!/usr/bin/env bash
# 同梱データを検証し、Bazel の出力からローカル確認用の署名済みアプリを作る。
set -euo pipefail
if [[ $# != 3 && $# != 4 ]]; then
  echo "Usage: $0 <Mozc src> <one mozc_macos.zip> <output directory> [Metal library directory]" >&2
  exit 2
fi
src="$(cd "${1:?patched Mozc src}" && pwd)"
archive="${2:?mozc_macos.zip}"
out="${3:?output directory}"
root="$(cd "$(dirname "$0")/../.." && pwd)"
data="$src/data/kotori"
mkdir -p "$out"
if [[ -e "$out/Asteria.app" || -L "$out/Asteria.app" ]]; then
  echo "Asteria.app already exists in $out" >&2
  exit 1
fi
work="$(mktemp -d "$out/.stage.XXXXXX")"
trap 'rm -rf "$work"' EXIT

ditto -x -k "$archive" "$work"
app="$work/Asteria.app"
res="$app/Contents/Resources"
python3 "$root/mozc/tools/check_macos_bundle.py" "$app" "$src"
bash "$root/data/dict-src/fetch.sh"
mkdir "$work/dict"
while read -r _ file; do
  cp "$root/data/dict-src/mozc/$file" "$work/dict/"
done < "$root/data/dict-src/mozc.sha256"
cp "$data/name_lexicon.tsv" "$work/dict/"
"$root/target/release/asteria-dictc" "$work/dict" "$res/asteria_system.dict"
cp "$root/target/release/libasteria_engine_ffi.dylib" "$res/libasteria_engine.dylib"
cp "$root/target/kotori/"{zenz-v2.5-small-q8_0,genmai-310M-q8_0,tinyswallow-1.5b-q5_k_m}.gguf "$res/"
cp "$data/"NOTICE-{zenz,tinyswallow,third-party,fast-collocations}.txt "$res/"
(cd "$res" && shasum -a 256 -c "$root/mozc/tools/macos-data.sha256")
if [[ $# == 4 ]]; then
  helper="$res/AsteriaConverter.app"
  shaders="$helper/Contents/Resources"
  mkdir -p "$shaders"
  cp "$4/default.metallib" "$shaders/"
  if [[ -f "$4/ggml-tensor.metallib" ]]; then cp "$4/ggml-tensor.metallib" "$shaders/"; fi
  # Rust の dylib は親アプリにあり、bundleForClass で変換サーバーの
  # Resources を見つけられない。ggml のもう一つの探索先からも同じ実体を読む。
  for shader in "$shaders/"*.metallib; do
    ln -s "../Resources/$(basename "$shader")" "$helper/Contents/MacOS/"
  done
  codesign --force --sign - "$helper"
fi
codesign --force --sign - "$res/libasteria_engine.dylib"
codesign --force --sign - "$app"
python3 "$root/mozc/tools/check_macos_bundle.py" "$app" "$src"
mv "$app" "$out/"
