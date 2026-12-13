#!/bin/sh
set -eu
audit=${1:-/usr/bin/nikki-unblock-geo-audit}
check() {
    rc=0
    result=$(printf '%s\n' "$2" | "$audit" --stdin) || rc=$?
    test "$rc" = "$1" && test "${result##* }" = action=none || {
        echo "failed case $3" >&2
        exit 1
    }
    echo "$3 OK"
}
base='geodata-mode: false
rules: ["MATCH,DIRECT"]'
plain="$base
dns: {}"
check 0 "$plain" clean
check 2 "$base
dns: {fallback: [example.invalid]}" implicit-fallback
check 0 "$base
dns: {fallback: [example.invalid], fallback-filter: {geoip: false}}" explicit-off
check 2 "$plain
sniffer: {skip-src-address: ['geoip:us']}" sniffer
check 2 "$plain
rule-providers: {a: {type: http}}" remote
check 2 "$plain
rule-providers: {a: {type: file}}" file
check 2 "$plain
rule-providers: {a: {type: inline, behavior: classical, payload: ['SRC-GEOIP,US']}}" inline
check 2 "$plain
sub-rules: {test: ['GEOIP,US,DIRECT']}" subrules
check 2 'geodata-mode: false
dns: {}
rules: ["AND,((NETWORK,TCP),(GEOIP,US)),DIRECT"]' nested
check 2 'geodata-mode: true
dns: {}
rules: ["MATCH,DIRECT"]' dat
check 2 "$plain
---
$plain" multidoc
check 2 'broken: [' malformed
