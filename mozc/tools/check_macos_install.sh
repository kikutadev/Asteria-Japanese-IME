#!/bin/bash
# 専用 Mac で初回と更新後の変換を試した直後、または削除・再ログイン後に実行する。
# bash mozc/tools/check_macos_install.sh installed target/pkg-expanded
# bash mozc/tools/check_macos_install.sh removed
set -euo pipefail
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
receipt=org.asteria.pkg.JapaneseInput
id=org.asteria.inputmethod.Japanese
app="/Library/Input Methods/Asteria.app"
domain="gui/$(id -u)"

fail() { echo "$*" >&2; exit 1; }
absent() {
  [[ ! -e "$1" && ! -L "$1" ]] || fail "削除後も残っています: $1"
}

launchctl print "$domain" >/dev/null || fail "ログイン中の利用者で実行してください"
case "${1:-}" in
  removed)
    [[ $# == 1 ]] || fail "removed に引数は不要です"
    receipts=$(pkgutil --pkgs)
    if grep -Fxq "$receipt" <<< "$receipts"; then fail "レシートが残っています"; fi
    absent "$app"
    if pgrep -f '^/Library/Input Methods/Asteria[.]app/' >/dev/null; then
      fail "Asteria のプロセスが残っています"
    fi
    ;;
  installed)
    [[ $# == 2 ]] || fail "展開先を一つ指定してください"
    component="$2/Asteria.pkg"
    version=$(xmllint --xpath 'string(/pkg-info/@version)' "$component/PackageInfo")
    info=$(pkgutil --pkg-info-plist "$receipt")
    actual=$(plutil -extract pkg-version raw - <<< "$info")
    [[ -n "$version" && "$version" == "$actual" ]] || fail "版が異なります: $actual / $version"
    codesign --verify --strict --deep "$app"
    # 上書き更新で廃止したファイルが残っていないことも確認する。
    diff --no-dereference -qr "$component/Payload$app" "$app"
    ;;
  *) fail "installed <pkgutil --expand-full の展開先> または removed を指定してください" ;;
esac

for job in Converter Renderer; do
  label="$id.$job"
  file="/Library/LaunchAgents/$label.plist"
  if [[ "$1" == removed ]]; then
    absent "$file"
    if launchctl print "$domain/$label" >/dev/null 2>&1; then fail "登録が残っています: $label"; fi
    continue
  fi
  cmp "$component/Payload$file" "$file"
  program=$(plutil -extract Program raw "$file")
  status=$(launchctl print "$domain/$label")
  grep -Fqx $'\t'"path = $file" <<< "$status" || fail "別の plist が登録されています: $label"
  grep -Fqx $'\t'"program = $program" <<< "$status" || fail "起動先が異なります: $label"
  grep -Eq '^[[:space:]]*runs = [1-9][0-9]*$' <<< "$status" || fail "起動実績なし: $label"
done
echo "OK: $1"
