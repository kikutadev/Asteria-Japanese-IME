# Apple Silicon の変換精度と Space の待ち時間（2027-01-01）

## 第一候補の正解率（Acc@1）

| 評価セット | Mac・AI なし | Mac・Asteria | Windows・Asteria（既存値） |
| --- | ---: | ---: | ---: |
| AJIMEE-Bench | 103/200（51.5%） | 191/200（95.5%） | 190/200（95.0%） |
| 日常 | 69/81（85.2%） | 81/81（100%） | 81/81（100%） |

Mac は同じ converter_main に前文を渡し、AI なしでは eval_all.sh と同じくモデルを空にし、
Rust エンジンも無効にした。辞書や Asteria のパッチは共通で、上流 Mozc の素のビルドとは異なる。
AI ありでは全 281 問でエンジンの成功ログ（ai=0）を確認した。
AJIMEE は 90 問改善、2 問悪化（index 1657、2030）、7 問は両方で不正解。日常は 12 問改善、悪化なし。

[Windows の記録（節 1・4）](space-latency-20261221.md)は v5.12.1、Ryzen 7 5700X、
RTX 3060、32 GB。版と機器が違うため、1 問差から OS による優劣は判断できない。

## Space から候補まで

日常の先頭 40 問を session_handler_main にローマ字で 80 ms 間隔で入力し、直後に Space を送った。
AI が llm 状態で Apple M1 Max を認識したことを確認した。実アプリの描画時間は含まない。
Windows の記録に合わせて 12 問を慣らしとし、13〜40 問目の 28 問を比べる。

| 機器 | 中央値 | p90 | p95 | 最大 |
| --- | ---: | ---: | ---: | ---: |
| Mac・単独で再測定 | 380 ms | 581 ms | 723 ms | 792 ms |
| Windows・既存 2 回 | 172 / 171 ms | 219 / 203 ms | 未記録 | 234 / 250 ms |

中央値は既存の session_eval.py に合わせ、中央 2 件の大きい方を採用した（Mac の中央 2 件の平均は 371 ms）。
p90・p95 は昇順で 26・27 件目。Mac の中央値は Windows の記録の約 2.2 倍だった。
初回の測定中に別の converter_main が動いたため、表では別プロセスとの重複が観測されなかった再測定を使った。

**初回変換は要調査。** 慣らしを含む 40 問では 39 問正解。2 回とも最初の d01
「あしたのかいぎはじゅうじからです」が読みのまま残り、計測ツールが約 10 秒で待機を打ち切った。
再測定では 249 回取り直した。10 秒は候補が届いた時間ではない。2 問目以降は全問正解。

追加の切り分けでは、順番を d02 → d01 → d02 に変えると d01 が 1,075 ms で正解した。
同順で --timeline と KOTORI_LM_DEBUG=1 を有効にすると 575 ms、同じログ設定で
d01 → d02 の 2 問だけを送ると先頭の d01 も 339 ms で正解した。初回に必ず起きるとは言えない。
原因は未特定。次は通常の 40 問で、最初の Space 後に取り直しが続く間の要求と完了通知を調べる。

## 入力中の予測

asteria-predict の 29 問を 150 ms 間隔で入力し、1 秒後に suggest を再要求した。
上位 3 件に通常変換より長く正解の先頭に一致する候補があったのは 4/29（13.8%）、
全文一致は 2/29。節約は合計 10 文字で、通常変換より長い候補のうち 28/32 が外れた。
Tab を押したときの予測とは別の指標。

## 長文・記号・絵文字の負荷試験

stress_test.py の固定シードで 127 入力 × 3 操作を完走した。終了コード 0、異常終了、
20 秒超の停止、5 秒以上の応答はいずれも 0 件。最長は 120 文字の変換で 3.52 秒。
この試験は converter_main を直接使うので、セッション初回の問題は別に扱う。

| 操作 | p50 | p95 | 最大 |
| --- | ---: | ---: | ---: |
| 入力中の候補 | 5 ms | 9 ms | 28 ms |
| 変換 | 190 ms | 1,638 ms | 3,522 ms |
| Tab 予測 | 4 ms | 7 ms | 483 ms |

## 実行条件

Apple M1 Max、32 GB、macOS 27.2。Asteria 5.21.0 ベースの非公開フォーク（4e56e13）、
Mozc a069a88d、Bazel 9.0.2、Python 3.12。実測はアプリ用の固有名詞辞書を有効にした
release_build と、Asteria.app の Resources にある Rust エンジン、辞書、GGUF 3 本を使う。
[固定ハッシュ](../../mozc/tools/macos-data.sha256)を照合し、利用者の入力履歴は読み込まない。

実測バイナリの SHA-256 先頭 16 桁は converter_main が `2aa818eff3974d06`、
session_handler_main が `509f4b9bfaba5109`、libasteria_engine.dylib が `81c8050b55e39e59`。
実行前後で 3 本とも一致した。予測の実行中に集計処理を追記したためシェルが途中終了し、
負荷試験と末尾の照合は同条件で個別に実行した。追加の集計処理は保存した 40 問の結果で検証した。

## ビルドと単体テスト

[ワークフロー](../../.github/workflows/mozc-macos.yml)の実行スクリプトを、
パッチ基点から新規に作った作業ツリーで実行した。変換器とサーバーのビルドに成功し、
診断、llama.cpp、LM リライター、セッション、キー対応、InputMethodKit、候補表示の受信処理が
**7 対象中 7 対象合格**。依存取得、単漢字・連語生成を含めて約 8 分。
CI では Qt、追加の固有名詞・短文辞書、推論モデル、MSI、Actions キャッシュを使わない。
フォークの Actions は無効。GitHub ホストの macOS 15 ランナーでの実行は未確認。

## 再現手順

本体のルートで実行する。CI 用には変更のない Mozc を別途用意する。
Python の証明書ストアが未設定の実機では、システムの CA ファイルを指定した。

```bash
git clone ../mozc-base.git target/ci-mozc
git -C target/ci-mozc checkout a069a88d4cb5c011de0f9aebb6c149a1c808d904
SSL_CERT_FILE=/etc/ssl/cert.pem bash mozc/tools/ci_macos.sh target/ci-mozc
```

精度・速度は[モデル入りアプリの作成手順](../DEVELOPMENT.md)で用意した Mozc で測る。
他の評価やビルドが終わってから、新規の結果ディレクトリを指定する。
結果には入力文やローカルパスが含まれるので、集計値だけを共有する。

```bash
src="$(cd ../mozc-asteria/src && pwd)"
(cd "$src" && bazelisk build //converter:converter_main //session:session_handler_main \
  --config release_build --define=asteria_short_lexicon=false --define=asteria_name_lexicon=true --jobs=4)
bash mozc/tools/eval_macos.sh "$src" target/macos/Asteria.app target/eval-macos
```
