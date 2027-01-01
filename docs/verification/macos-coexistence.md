# macOS の入力と本家 Mozc との共存 (#8)

## アプリでの入力

[#16 導入後の実機記録](https://github.com/kikutadev/Asteria-Japanese-IME/issues/8#issuecomment-8262440188)。
Asteria のひらがなを選び、テストウィンドウに `nihonn`、Space 2 回、Return を送った。候補順は学習で変わる。

| アプリ | 確認できた内容 |
| --- | --- |
| AppKit の NSTextView | にほん → 日本。確定後に未確定範囲が消えた |
| テキストエディット | 日本 → 🇯🇵。保存内容と一致 |
| Safari | ローカルの textarea で日本 → 🇯🇵。確定後も値を保持 |
| Terminal | read が「にほん」を受信 |
| Zed | 保存ファイルに「日本」 |
| VS Code | 未導入のため未確認 |

この時点で同居していたのは Google 日本語入力。本家 Mozc.app は未導入だった。

## 表示とキーの実装差分

- `renderer/mac/CandidateView.mm` は候補、選択行、ショートカット、接頭・接尾辞、説明、フッターを描く。
  Windows の `candidate_window.cc` が行う誤りと訂正の対表示、変更字の橙太字、区切り線はない。予測専用の表示は実機未確認。
- 選択文節は候補窓の外にある。`mac/mozc_imk_input_controller.mm` の
  `updateComposedString:` は HIGHLIGHT に InputMethodKit の選択済み変換スタイルを使う。
  Windows の背景色と文字色は `win32/tip/tip_display_attributes.cc` が指定する。
- [ADR 0121](../adr/0121-assign-keys.md) の割り当ては共通の `session/keymap.cc` が処理する。
  JIS かな・英数は Mac 側で個別に処理する。かなはひらがな、二度押しで再変換。
  英数は直接入力（入力途中は半角英数）、二度押しで原文確定。変換・無変換との単純な置換はできない。
- 共通セッションは MultiType の状態を返す。Mac クライアントには Windows の
  `win32/tip/asteria_multi_type.cc` に相当する連携がない。

## 共存テストの再現

本家は `a069a88d4cb5c011de0f9aebb6c149a1c808d904`。両ツリーで Qt 6.9.1 を用意し、
それぞれの src からビルドする。Asteria 側の辞書の準備は[開発の手引き](../DEVELOPMENT.md)を参照。

```sh
(cd "$mozc_src" && bazelisk build //mac:mozc_macos //session:session_handler_main --config release_build --jobs=6)
(cd "$asteria_src" && bazelisk build //mac:mozc_macos //session:session_handler_main --config release_build --define=asteria_short_lexicon=false --define=asteria_name_lexicon=true --jobs=3)
out=$(mktemp -d)
ditto -x -k "$mozc_src"/bazel-out/*/bin/mac/mozc_macos.zip "$out"
ditto -x -k "$asteria_src"/bazel-out/*/bin/mac/mozc_macos.zip "$out"
python3 mozc/tools/test_macos_coexistence.py "$out/Asteria.app" "$asteria_src" "$out/Mozc.app" "$mozc_src"
```

検査用の session_handler_main は終了時に設定と履歴を消す。上記のスクリプトは一時ホームだけに書き込みを許可し、
両方の終了前に設定と学習を複製して読み直す。通常のホームで直接起動しないこと。

## 2027-01-01 の結果（Apple Silicon）

- 両アプリの署名を検証。入力ソース各 5 個、アプリと同梱ヘルパー、InputMethodConnectionName、
  LaunchAgents の Mach サービスを合わせた各 17 個の識別子に重複なし。同じアプリを二度渡すと重複を検出した。
- 同じ一時ホームで両セッションを起動。Asteria で「日本」、本家で「東京」を候補から選択して確定した。
  それぞれ `Library/Application Support/Asteria` と `Library/Application Support/Mozc` の
  `.history.db` が更新され、相手側の全 DB はバイト単位で一致した。
- 再起動後にカンマとピリオドを入力。Asteria は「,」「。」、本家は「、」「．」になり、個別の設定が反映された。
- OSS 辞書での確認。Asteria の検証コマンドはシステム側の dylib を読み込めず、AI の選び直しは未検証。

## ユーザー領域への同時導入

本家 Mozc.app を Asteria.app と同じ ~/Library/Input Methods に導入し、ユーザーの LaunchAgents に
本家の Converter と Renderer を登録した。launchctl で両製品の計 4 サービスが同時に running になった。

本家の登録と有効化 API は成功を返したが、別プロセスから調べると親入力ソースは無効で、
ひらがなの選択は OSStatus -50。システム設定の追加画面でも Mozc を検索できなかった。
再ログイン後に有効な入力ソース一覧を再確認する。導入済みのアプリとサービスは再利用し、
登録済みのものを再インストールしない。実アプリでの相互切り替えは未確認。
