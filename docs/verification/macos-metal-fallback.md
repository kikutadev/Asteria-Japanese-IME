# Apple Silicon で Metal のコンパイルに失敗したときの変換 (#5)

2027-01-01、Apple M1 Max。非公開フォークの #17 と #18 で導入した経路を確認した。
GPU が列挙される状態で、埋め込んだシェーダーを意図的にコンパイルできなくした。
Mozc と Rust はそれぞれ独立した llama.cpp を持つため、片側だけ失敗する場合も試した。

| 失敗させた側 | 実際に使われた経路 | ログ |
| --- | --- | --- |
| なし | Rust で AI 変換 | 13/13 層、ai=0 |
| Mozc のみ | Rust で AI 変換 | 13/13 層、ai=0 |
| Rust のみ | Mozc の zenz 採点 | scorer=1、zenz のスコアあり |
| 両方 | 辞書変換 | 3 回とも scorer=0、llm=0 |
| Mozc、Rust dylib なし | 辞書変換 | 3 回とも scorer=0、llm=0 |

各プロセスで「きょうはいいてんきです」「あしたはあめです」「きょうはいいてんきです」を順に変換。
全 5 条件で各文節の先頭をつなぐと「今日はいい天気です」「明日は雨です」「今日はいい天気です」。終了コードはすべて 0。
両方が失敗してもモデル転送の 13/13 層は記録された。転送だけでは推論成功を判定できない。

## 再現方法

1. [開発手順](../DEVELOPMENT.md) の arm64 版 converter_main、libasteria_engine.dylib、system.dict と zenz-v2.5-small Q8_0 だけを入れたモデルディレクトリを用意する。
2. 失敗させるバイナリごとに次の処理で一時ディレクトリにコピーを作る。元ファイルと出力先は別にする。固定版 b11259 の埋め込みソースに依存する。最初の 1 か所だけを同じ長さのコンパイルエラーに置換する。

```sh
python3 - "$original" "$copy" <<'PY'
from pathlib import Path
import sys
src, dst = map(Path, sys.argv[1:])
data = src.read_bytes()
marker = b'#ifndef GGML_METAL_IMPL\n'
assert marker in data
with dst.open('xb') as f:
    f.write(data.replace(marker, b'#error ime5'.ljust(len(marker)-1) + b'\n', 1))
PY
chmod +x "$copy"
codesign -fs - "$copy"
```

3. 元の converter_main.runfiles/_main から実行する。B と ASTERIA_ENGINE_DLL は表の条件に応じて元ファイルかコピーの絶対パスを指定する。最後の行では dylib を読み込めないことをログで確認する。ASTERIA_ENGINE_DICT と KOTORI_MODEL_DIR も絶対パスで export する。GPU 選択と時間上限は既定のまま。

```sh
export KOTORI_LM_DEBUG=1 KOTORI_LM_PRELOAD=0 ASTERIA_ENGINE_WAIT_LOADING=1
printf 's きょうはいいてんきです\ns あしたはあめです\ns きょうはいいてんきです\n' |
  "$B" --user_profile_dir="$(mktemp -d)" --max_candidates_to_show=2
```

## 時間上限と範囲

#17 の準備完了後の Metal 採点 40 回は中央値 65.18 ms、最大 200.42 ms。
今回は他のテストと並行した正常系で 2572.6 ms、455.6 ms と記録され、いずれも AI 変換が完了した。
2 秒を超える例があるため GPU の既定 5000 ms を維持する。同期評価の正常系はプロセス全体で 48.94 秒かかった。
この上限は初期化を含む起動時間を保証しない。通常の非同期起動時の画面上の待ち時間は今回測っていない。

Bazelisk で --config release_build --define=asteria_short_lexicon=false --jobs=4 --nocache_test_results を指定し、
//rewriter:llama_runtime_test、//rewriter:lm_rewriter_test、//base:kotori_diagnostics_test、//session:session_test がすべて成功した。
