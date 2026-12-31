# macOS 設定画面の確認（2027-01-01、#9）

Apple M1 Max、Qt 6.9.1。ローカルで署名した Asteria.app 内の ConfigDialog.app と、導入済みの AsteriaConverter を使った。公開・インストール先の上書きはしていない。

| 操作 | 確認結果 |
| --- | --- |
| 明暗の切り替え | 本文、タイトルバー、キー編集の表に反映 |
| AI 変換を無効化 | GetConfig で有効から無効に変化 |
| 高精度から軽量に変更 | サーバーの状態が llm / Apple M1 Max から zenz / CPU へ変化。元に戻すと llm / Apple M1 Max |
| 句読点を変更 | 専用セッションで a,. の結果が「あ,。」から「あ、。」へ変化 |
| ことえりのキー編集で確定 | session_keymap が 3 から 0（カスタム）に変化 |
| ローマ字表で - の出力を q に変更 | a- の変換結果が「あq」 |
| 変更直後に ⌘W または赤い閉じるボタン | 260 ms の保存待ち時間内に閉じても、設定を再取得すると変更が残った |
| ⌘F と日本語入力、⌘A、⌘Z | 編集画面から戻って検索でき、全選択後の置換と取り消しが動作 |
| 状態応答を破棄する検証専用ビルド | 初回描画後、約15秒で従来の Qt 画面に復帰。障害注入は製品に含めていない |

検証前の設定を復元し、前後の protobuf の差が最終更新時刻だけであることを確認した。
Windows と Linux での実行は未確認。WebView2 の通信経路と Linux の従来画面を維持した。

## 実画面

![ホームの実行機器表示](home.png)

![明るい配色で軽量モデルを選択](model.png)

![暗い配色でのキー編集](keymap.png)

## ビルドとテスト

Mozc の src で bazelisk build と test に共通して次の引数を渡した。

```
--config release_build --define=asteria_short_lexicon=false --define=asteria_name_lexicon=true --jobs=4
```

- build は //mac:mozc_macos と //gui/config_dialog:config_dialog_macos が成功。stage_macos.sh でバンドルの署名とデータを確認した。
- test は //gui/config_dialog:kotori_settings_bridge_test が31件、//gui/config_dialog:kotori_dashboard_test が9件成功。手元の Qt に合わせて次の追加引数を使った。

```bash
q="$PWD/third_party/qt"
bazelisk test --config release_build --define=asteria_short_lexicon=false \
  --define=asteria_name_lexicon=true --jobs=4 \
  --linkopt="-F$q/lib" --linkopt="-Wl,-rpath,$q/lib" \
  --linkopt=-Wl,-framework,QtCore,-framework,QtGui,-framework,QtWidgets,-framework,QtPrintSupport \
  --test_env=QT_QPA_PLATFORM=offscreen --test_env=QT_PLUGIN_PATH="$q/plugins" \
  //gui/config_dialog:kotori_settings_bridge_test //gui/config_dialog:kotori_dashboard_test
```

core.abbrev=9 で make_patches.sh を実行し、a069a88d から 0001〜0003 を順に適用できた。変更は 0002 のみ。
