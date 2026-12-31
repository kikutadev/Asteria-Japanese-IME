# Mac に Asteria を入れる（ローカル検証用）

Apple Silicon の専用 Mac で、自分でビルドした未署名の pkg を使う。
この手順は全ユーザーに影響する。既存のユーザー専用版がある Mac では導入を止める。
ユーザー専用版から移す場合は、各利用者が先に入力ソースから Asteria を外し、
`~/Library/Input Methods/Asteria.app` と `~/Library/LaunchAgents/` の
`org.asteria.inputmethod.Japanese.Converter.plist`、`org.asteria.inputmethod.Japanese.Renderer.plist`
を Library の外に退避し、ログアウトする。標準以外のホームは手動で確認する。

## 作成と検査

[開発手順](DEVELOPMENT.md)の stage_macos.sh まで進め、同じ src と出力を使う。
Qt のソース（third_party/qt_src）、llama.cpp サブモジュール、cargo-about が必要。
展開先には新しいディレクトリ名を指定する。

```bash
cargo install cargo-about --version 0.9.3 --features cli --locked
pkg="target/Asteria-$(cat mozc/VERSION)-arm64.pkg"
python3 mozc/tools/package_macos.py "$src" target/macos/Asteria.app "$pkg"
pkgutil --expand-full "$pkg" target/pkg-expanded
python3 mozc/tools/test_macos_package.py target/pkg-expanded "$src"
python3 mozc/tools/test_macos_data.py "target/pkg-expanded/Asteria.pkg/Payload/Library/Input Methods/Asteria.app" "$src"
```

## 導入・更新

1. 他の利用者をログアウトし、Asteria を使っていない管理者で pkg を開く。使用許諾を確認し、インストール後にログインし直す。
2. システム設定 → キーボード → 入力ソースの編集 → ＋ → 日本語から Asteria を追加する。
3. テキストエディットで「きょうはいいてんきです」を入力し、Space で候補を表示して「今日はいい天気です」を確定する。
4. 更新は手動。入力を確定して設定画面を閉じ、利用者をログアウトする。別の管理者で新しい pkg を入れ、再ログイン後に再追加せず同じ変換を試す。更新前後で下記の版とジョブを比較する。使用中なら導入を中止する。

```bash
pkgutil --pkg-info org.asteria.pkg.JapaneseInput
for job in Converter Renderer; do
  launchctl print "gui/$(id -u)/org.asteria.inputmethod.Japanese.$job"
done
codesign --verify --strict --deep "/Library/Input Methods/Asteria.app"
```

ライセンスと NOTICE はアプリの「パッケージの内容を表示」→ Contents → Resources にある。
署名と更新の方針は [ADR 0122](adr/0122-macos-package.md) を参照。

## 削除

各利用者がほかの入力ソースに切り替え、Asteria を入力ソースから削除してログアウトする。
管理者で次の1行目を実行し、アプリと2つの plist を確認してから2行目で削除する。

```bash
bash mozc/tools/uninstall_macos.sh
sudo bash mozc/tools/uninstall_macos.sh --remove
```

再ログインし、上の版とジョブが見つからず、アプリと2つの plist が消えたことを確認する。
辞書や学習履歴は保持する。完全に消す場合のみ、各利用者が必要な辞書を退避してから
`~/Library/Application Support/Asteria` をゴミ箱に移す。
