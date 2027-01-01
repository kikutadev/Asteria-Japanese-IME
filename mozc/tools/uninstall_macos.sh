#!/bin/bash
# 全ユーザー版のみ。各ユーザーの辞書、学習、設定には触れない。
set -euo pipefail
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
receipt=org.asteria.pkg.JapaneseInput
id=org.asteria.inputmethod.Japanese
app="/Library/Input Methods/Asteria.app"
pkgutil --pkg-info "$receipt" >/dev/null
if [[ -L "$app" || "$(plutil -extract CFBundleIdentifier raw "$app/Contents/Info.plist")" != "$id" ]]; then
  echo "削除対象の Asteria.app を確認できません。" >&2
  exit 1
fi
if pgrep -f '^/Library/Input Methods/Asteria[.]app/' >/dev/null; then
  echo "Asteria を使用中です。利用者をログアウトしてください。" >&2
  exit 1
fi
for job in Converter Renderer; do
  file="/Library/LaunchAgents/$id.$job.plist"
  [[ ! -L "$file" && "$(plutil -extract Label raw "$file")" == "$id.$job" ]]
done
if [[ $# == 0 ]]; then
  pkgutil --files "$receipt" | grep -E '^Library/(Input Methods/Asteria.app$|LaunchAgents/.*plist$)'
  exit 0
fi
[[ $# == 1 && "$1" == --remove && $EUID == 0 ]] || exit 2
# ほかの利用者はログアウト済み。操作中の管理者の GUI セッションも解除する。
uid=$(stat -f %u /dev/console)
for job in Converter Renderer; do
  service="gui/$uid/$id.$job"
  if launchctl print "$service" >/dev/null 2>&1; then
    launchctl bootout "$service"
  fi
done
rm -f "/Library/LaunchAgents/$id."{Converter,Renderer}.plist
rm -rf "$app"
pkgutil --forget "$receipt"
