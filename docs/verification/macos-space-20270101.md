# #28 Space の定常待ちと Mac の再取得

#27 f55bae1 の M1 Max、Metal、release_build、genmai-310M Q8_0 と TinySwallow-1.5B Q5_K_M。
session_handler_main の隣に同ビルドの metallib 2つと runfiles を配置し、#27 の release dylib と pkg-stage の辞書・モデルを指定。
新規プロファイル、state=llm、gpu_usable=1。ビルドとは直列で実行した。

```sh
ASTERIA_ENGINE_TIME=1 KOTORI_LM_DEBUG=1 python3 mozc/tools/session_eval.py "$session" \
  --models "$models" --context --data eval/sets/asteria-daily.json --n 40 \
  --warm 15 --key-interval 80 --immediate-space --timeline --out "$out/base.json"
```

CLI 1走。40/40正解、タイムアウト0。全40件で最終読みと第一候補を ai=0 のログと照合（疑問符の全半角を正規化）。
13〜40問目の昇順15番目は219.1ms、27番目は269.6ms、最大296.0ms。目標との差は69.1ms、69.6ms。
Space後の再取得は中央値9回、最大12回。最長打鍵18.1ms。
同28件で最終読みの直前の rank-time を対応させた平均の概算は生成96.8ms、genmai採点18.7ms、LLM採点81.3ms。
生成とLLM採点だけで平均178.1ms。次はビーム幅と採点対象を維持し、生成と採点で重複する処理を計測する。

## 変更の検証範囲

- 既存CLIはサーバー指定の遅延を待つ。IMK変更の効果はこの値からは分からない。
  追加した --timeline の requests は問開始からの送受信時刻（μs）と応答の指定遅延（ms）を記録する。
  別途2問で293要求の順序とSpace 2回を確認。RustログとのIDによる対応付けは未実装。
- Macの同期再帰をメインループの単発予約に変更。各IPCは同期のまま。
  //mac:mozc_macos ビルド成功。//mac:mozc_imk_input_controller_test で再予約、Esc、セッション不一致、非アクティブ化と確定を確認。
  //session:session_test はキャッシュ成功。パッチ3本の適用成功。
- 実アプリの表示時刻・IPC占有時間と連打、アプリ切替は未確認。インストール済みIMEは変更していない。
  複数走の比較、AJIMEE 200問・日常81問・CPU回帰は未実施。#28 と #11 は継続。

## #28 Apple Silicon の採点並列化（9bf4a47）

llama_context から各行を呼び出しスレッドで取得し、4行以上の共有接頭辞バッチで
log-sum-exp を dispatch_apply_f で並列計算する。行内の計算順、候補ごとの加算順、
モデル、ビーム幅、候補数は同じ。上記 CLI で ASTERIA_ENGINE_DLL を差し替えた。
以下は各40問の13〜40問、昇順15番目と27番目。単位 ms。工程は最終読みと第一候補で
ログを照合した平均。打鍵は定常28問の SEND_KEY 698件の送受信差の p95。
計測順は走2で採点→従来、今回の追加分で両方3→従来3→両方4→採点4。走間の負荷差を含む。

| 版・走 | 中央値 | p95 | 生成 | genmai採点 | LLM採点 | 打鍵p95 |
|---|---:|---:|---:|---:|---:|---:|
| 従来2 |225.9|269.4|100.4|19.8|82.5|8.0|
| 採点2 |198.8|235.1|100.6|19.2|53.9|9.2|
| 従来3 |189.8|249.6|87.4|17.3|64.9|3.4|
| 採点4 |167.6|202.4|85.0|16.6|45.8|2.6|
| 採点と生成3 |175.9|231.2|92.7|17.8|49.3|5.2|
| 採点と生成4 |200.0|262.5|102.9|19.6|53.6|10.6|

全走40/40、タイムアウト0、第一候補差0。打鍵間隔中央値84〜87ms。
別の走1は間隔中央値181〜184msで比較条件外。従来311.8/408.5、採点320.5/462.9、
採点の最大1279.4ms。高負荷時の悪化がないとは言えない。
生成のtop-k並列化（ローカル e4a7f82）は生成短縮が再現せず採用しない。
採点だけでも打鍵p95は走2で1.2ms増えており、打鍵非悪化は未確定。

mozc/eval_baseline.py converter_main --context で採点版、両方とも AJIMEE 191/200、
日常81/81。#11 solo の基準出力と全281問で第一候補一致。heldout 未使用。
ASTERIA_PRECOMPILE_METAL=1 の release で asteria-lm --lib 39成功、1無視、Clippy --lib --tests -D warnings 成功。
再ビルドと採点版 dylib の SHA-256 はともに 872a4d8647d2f59332a6c3b8b6cb0545bb94e3ffcb96ca3e41ed1cbdde7e5915。

最速走でも目標まで17.6/2.4ms。採点4のSpace後再取得は中央値8回、15ms要求から
次の送信まで中央値20.1ms。推論と重なるので差を単純に8倍して短縮可能とは扱わない。
次は結果準備から次の取得までの時間と前の読みの残存処理を分離する。
実IMK表示、CPUフォールバック、長文・記号・絵文字は今回未検証。
