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
