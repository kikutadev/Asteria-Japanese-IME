# 0124. Apple Silicon 版も Mozc のクライアントと Rust の変換器を使う

非公開フォークで採用。上流への投稿、保守担当、一般配布は未決定。

[ADR 0093](0093-mozc-shell-rust-engine.md) の分担を Mac にも適用する。
実機で確認できる arm64 に絞り、Intel Mac と Universal Binary は今回の対象から外す。
入力と候補表示には Mozc の InputMethodKit クライアントと renderer を使う。
本家との共存のために識別子、サービス名、設定・学習先を分ける。

## 推論

macOS arm64 では Mozc と Rust がそれぞれ使う llama.cpp に Metal と BLAS を静的リンクする。
外部の ggml ライブラリを利用者が用意する必要がなく、ビルド時の版を固定できる。
Rust エンジン自体は dylib として読み込む。両側にコードを持つため、初期化と終了の検査が
両方に必要になる。[片側だけの失敗も含む実測](../verification/macos-metal-fallback.md)を参照。
モデル入りアプリは Metal Toolchain でシェーダーを事前コンパイルする。
実行時にソースからコンパイルする構成では、初回の Space から 10 秒経ってもモデルの準備が
終わらない例があった。Swift や別の推論実装は追加せず、同じ llama.cpp のライブラリを
変換サーバー内に一組だけ置き、Mozc と Rust から共用する。作成側には追加のツールが必要になる。
モデルなしの開発用ビルドはソース埋め込みのままにする。
[初回変換の測定](../verification/macos-evaluation-20270101.md)を参照。

## 設定と配布

既存の HTML と設定処理を WKWebView から使う。Mac 専用の設定画面を一から作ると、
キー割り当てやモデル選択の保存処理が二重になる。WebView の初期化に失敗した場合は
[従来の Qt 画面に戻す](../verification/macos-settings/README.md)。

開発時はローカルで作ったアプリを使う。全ユーザー用 pkg は別工程で検証し、
同じサービスをユーザー領域とシステム領域の両方に登録しない。
更新は手動とし、外部配布は署名・公証、第三者の権利、導入・更新・削除の確認後に改めて判断する。
