#!/bin/sh
set -eu
test "$(id -u)" = 0
cr=/etc/crontabs/root
tag='# nipret-cnfree-schedule-v1'
case "$1" in
 enable)
   test "$(grep -c 'RULE-SET,nipret-cnfree-' /etc/nikki/run/config.yaml)" = 7 ||
     { echo 'This helper requires the seven CN-free rule providers to be configured first' >&2; exit 2; }
   /usr/bin/nikki-unblock-cnfree check
   if grep -Fq "$tag" "$cr" 2>/dev/null; then exit 0; fi;;
 disable)
   if ! grep -Fq "$tag" "$cr" 2>/dev/null; then exit 0; fi;;
 *) exit 2;;
esac
umask 077
tmp=$(mktemp /etc/crontabs/.nipret.XXXXXX)
trap 'rm -f "$tmp"' EXIT
if [ -f "$cr" ]; then awk -v t="$tag" 'substr($0,length($0)-length(t)+1)!=t' "$cr" > "$tmp"; fi
if [ "$1" = enable ]; then
 printf '45 4 * * * /usr/bin/nikki-unblock-cnfree refresh 2>&1 | logger -t nipret-cnfree %s\n' "$tag" >> "$tmp"
fi
chmod 600 "$tmp"
mv "$tmp" "$cr"
/etc/init.d/cron restart
