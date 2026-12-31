# 0122. Mac の検証版はローカルで作る全ユーザー用 pkg にする

採用 (#10)。Mozc の LaunchAgents は /Library/Input Methods を参照する。
ユーザー別に同じ Mach サービスを重複登録しないよう、ユーザー専用版があれば導入を止める。
更新では Mozc の mac/build_package.py と同じく入力ソースの登録を保つために上書きする。
使用中の IME は強制終了せず、別の管理者で更新し、ログインし直して新しいジョブを読む。
更新確認は手動とし、通信や常駐プロセスは追加しない。

手元で作ったアプリにはアドホック署名を使い、pkg 自体は未署名とする。
外部配布する場合は入れ子の実行コードから Developer ID Application で署名し、
Hardened Runtime と時刻認証を有効にする。Developer ID Installer で pkg に署名し、
notarytool で公証後、stapler でチケットを付けて Gatekeeper と別の Mac で検証する。
公開前には同梱物の再配布条件と対応ソースも確認する。
