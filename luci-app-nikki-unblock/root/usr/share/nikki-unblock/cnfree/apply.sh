set -eu
test "$(uci -q get nikki.mixin.mixin_file_content)" = 1
mix=/etc/nikki/mixin.yaml
runtime=/etc/nikki/run/config.yaml
test "$(grep -c 'nipret-cnfree-' /etc/nikki/ucode/mixin.uc)" = 1
test "$(grep -c 'RULE-SET,nipret-cnfree-' "$runtime")" = 7
if grep -qiE 'GEOSITE,|geosite:' "$runtime"; then exit 31; fi
umask 077
td=$(mktemp -d /tmp/nipret-cnfree-sync.XXXXXX)
cleanup() { rm -f "$td/new.json" "$td/providers.json" "$td/current.json" "$td/config.yaml" "$td/mixin.yaml" "$td/Country.mmdb" "$td/test.log"; rmdir "$td" 2>/dev/null || :; }
trap cleanup EXIT
before=$(sha256sum "$mix")
cat > "$td/new.json"
test "$(wc -c < "$td/new.json")" -lt 240000
test "$(yq -p=json -o=yaml '."rule-providers" | keys | length' "$td/new.json")" = 7
for g in category-ads-all github twitter facebook tiktok 'category-ai-!cn' telegram; do
  key="nipret-cnfree-$g"
  NAME="$key" yq -p=json -o=yaml -e '."rule-providers"[strenv(NAME)].payload | length > 0' "$td/new.json" >/dev/null
  NAME="$key" yq -e '."rule-providers"[strenv(NAME)].payload | length > 0' "$mix" >/dev/null
done
# Same property order for all packs, even if YAML formatting differs.
yq -o=json -I=0 '."rule-providers" | with_entries(select(.key | test("^nipret-cnfree-"))) | sort_keys(..)' "$mix" > "$td/current.json"
if yq -p=json -o=json -I=0 '."rule-providers" | sort_keys(..)' "$td/new.json" | cmp -s "$td/current.json" - ; then
 printf 'Unchanged: seven groups already current; no restart\n'
 exit 0
fi
cat "$td/new.json" > "$td/providers.json"
PROV="$td/providers.json" yq '."rule-providers" += load(strenv(PROV))."rule-providers"' "$mix" > "$td/mixin.yaml"
PROV="$td/providers.json" yq '."rule-providers" += load(strenv(PROV))."rule-providers"' "$runtime" > "$td/config.yaml"
rm "$td/providers.json"
ln -s /etc/nikki/run/Country.mmdb "$td/Country.mmdb"
GOMAXPROCS=1 GOMEMLIMIT=24MiB /usr/bin/mihomo -d "$td" -t > "$td/test.log" 2>&1 &
tpid=$!; count=0; stopped=0
while kill -0 "$tpid" 2>/dev/null; do
 if [ "$count" -ge 10 ] || [ "$(awk '/^MemAvailable:/{print $2}' /proc/meminfo)" -lt 22528 ]; then kill "$tpid" 2>/dev/null || :; stopped=1; break; fi
 count=$((count+1)); sleep 1
done
test_rc=0; wait "$tpid" || test_rc=$?
test "$stopped:$test_rc" = 0:0
test ! -e "$td/GeoSite.dat"
grep -q 'test is successful' "$td/test.log"
if grep -qi 'parse classical rule' "$td/test.log"; then echo 'Candidate has rejected classical rules'; exit 33; fi
if [ "$1" = check ]; then echo 'Candidate validated; no changes'; exit 0; fi
test "$1" = apply
oldpid=$(pidof mihomo)
bk=/root/nipret-cnfree-sync
mkdir -p "$bk"
# A pending rollback owns the backup until it commits or times out.
lock=/tmp/nipret-cnfree-apply.lock
mkdir "$lock"
stage=/etc/nikki/.mixin.cnfree.new
trap 'cleanup; rm -f "$stage" "$lock/ready"; rmdir "$lock"' EXIT
test "$before" = "$(sha256sum "$mix")"
cp -fp "$mix" "$bk/mixin.previous.yaml"
cp -p "$mix" "$stage"
cat "$td/mixin.yaml" > "$stage"
candidate=$(sha256sum "$stage" | cut -d ' ' -f1)
rm -f "$bk/commit"
# BusyBox builds without nohup/stat. Arm the independent watchdog first.
(
 trap '' HUP
 trap 'rm -f "$lock/ready"; rmdir "$lock"' EXIT
 touch "$lock/ready"
 count=0
 while [ "$count" -lt 100 ]; do
   [ ! -f "$bk/commit" ] || exit 0
   sleep 1
   count=$((count+1))
 done
 if [ ! -f "$bk/commit" ] && [ "$candidate" = "$(sha256sum "$mix" | cut -d ' ' -f1)" ]; then
   cp -p "$bk/mixin.previous.yaml" "$stage"
   mv "$stage" "$mix"
   /etc/init.d/nikki restart
 fi
) </dev/null > "$bk/rollback.log" 2>&1 &
watchdog=$!
trap cleanup EXIT
sleep 1
test -f "$lock/ready"
kill -0 "$watchdog"
test "$before" = "$(sha256sum "$mix")"
mv "$stage" "$mix"
/etc/init.d/nikki restart
count=0; newpid=
while [ "$count" -lt 30 ]; do
 newpid=$(pidof mihomo || :)
 if [ -n "$newpid" ] && [ "$newpid" != "$oldpid" ]; then break; fi
 count=$((count+1)); sleep 1
done
test -n "$newpid"; test "$newpid" != "$oldpid"
sleep 3
test "$(pidof mihomo)" = "$newpid"
test "$(grep -c 'RULE-SET,nipret-cnfree-' "$runtime")" = 7
if grep -qiE 'GEOSITE,|geosite:' "$runtime"; then exit 32; fi
wget -T 8 -q -O /dev/null https://www.youtube.com/generate_204
test "$(pidof mihomo)" = "$newpid"
touch "$bk/commit"
echo 'Updated: seven local groups, no cn; Mihomo healthy'
