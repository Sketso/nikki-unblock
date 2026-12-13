#!/usr/bin/env python3
"""Exercise only preset CGI functions against a disposable, offline rule table."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

CGI = Path(sys.argv[1] if len(sys.argv)>1 else 'luci-app-nikki-unblock/root/www/cgi-bin/nikki-unblock')
src = CGI.read_text()
names = ['preset_apply_run','do_preset_sync','rule_idx_of','snap_refresh','rule_exists','add_rule',
         'rule_tag','z2_exclude_domains','z2_origin_get','z2_origin_set','sync_all','youtube_retarget']
functions = []
for name in names:
    match = re.search(r'^'+name+r'\(\) \{.*?^\}',src,re.M|re.S)
    if not match and name=='youtube_retarget':
        continue
    assert match, name
    functions.append(match[0].replace('/tmp/', './').replace('/etc/init.d/zapret2 reload','record_reload'))
code = '\n'.join(functions)
assert '/etc/init.d/' not in code
mock = r'''#!/usr/bin/env python3
import sys,json,re
args=sys.argv[1:]
if args[0]=='-q': args.pop(0)
a=args[0]
rows=json.load(open("rules"))
if a=="show":
    for i,r in enumerate(rows):
        for k,v in r.items():print(f"nikki.@rule[{i}].{k}='{v}'")
elif a=="add": rows.append({})
elif a=="commit":
    open("events","a").write("commit\n")
else:
    m=re.fullmatch(r'nikki\.@rule\[(-?\d+)\](?:\.(\w+))?(?:=(.*))?',args[1])
    i,k,v=m.groups()
    if int(i)>=len(rows):sys.exit(1)
    r=rows[int(i)]
    if a=="get":
        if k and k not in r:sys.exit(1)
        print(r[k] if k else 'rule')
    elif a=="set": r[k]=v
    else: raise ValueError(a)
if a in ("set","add"):json.dump(rows,open("rules","w"))
'''
harness=r'''
PATH="$PWD:$PATH"; export PATH
TYPE_DEFAULT=DOMAIN-SUFFIX; EXIT_GROUP=UNBLOCK; NODE_DEFAULT=UNBLOCK
Z2_HOSTX=exclude; Z2_AUTO=auto; Z2_ORIGIN=origin; PRESET_CACHE=cache
record_reload(){ echo reload >>events; }
_pop_write(){ :; }
apply_nikki_rules(){ echo apply >>events; }
pgrep(){ return 0; }
applist_index(){ echo fixture; }
preset_index_of(){ echo 0; }
preset_raw_at(){ PR_Z2X=$flag; }
preset_fields_at(){ PF_LISTS=$list; PF_Z2X=$flag; PF_NODE=UNBLOCK; }
preset_applied(){ return 0; }
preset_node_hint(){ echo UNBLOCK; }
facet_claimed(){ :; }
presets_adopt_all(){ snap_refresh; }
jsonfilter(){ case "$2" in '@[0].id') echo "$list";; esac; }
logger(){ :; }
fetch_list(){ cp domains "$2"; }
applist_domains(){ cat domains; }
zapret2_present(){ return 0; }
snap_done(){ SNAP=""; }
'''
hosts=['youtubei.googleapis.com','youtubei-att.googleapis.com','suggestqueries.google.com']
def row(host,owner='youtube-app',target='DIRECT',enabled='1',kind='DOMAIN-SUFFIX'):
    return dict(type=kind,matcher=host,src=owner,node=target,enabled=enabled)
def run(rows,action,exclude=(),auto=(),owner='youtube-app',domains=hosts):
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        for k,v in dict(uci=mock,rules=json.dumps(rows),events='',domains=''.join(x+'\n' for x in domains),
                        exclude=''.join(x+'\n' for x in exclude),auto=''.join(x+'\n' for x in auto)).items():
            (d/k).write_text(v)
        (d/'uci').chmod(0o700)
        script=code+'\n'+harness+'\nlist='+owner+'; flag='+('true' if owner=='youtube-app' else 'false')+'\n'+action
        res=subprocess.run(['busybox','ash','-c',script],cwd=d,capture_output=True,text=True,timeout=20)
        assert not res.returncode and not res.stderr, (res.returncode,res.stderr)
        return (json.loads((d/'rules').read_text()),(d/'events').read_text().split(),(d/'exclude').read_text().split())
full='preset_apply_run youtube 1 youtube "" "" UNBLOCK "" youtube ""'
app='preset_apply_run "$list" 1 "" "" "" UNBLOCK "$list" app ""'
old=[row(h) for h in hosts]
vpn=[dict(r,node='UNBLOCK') for r in old]
category=row('youtube','youtube','UNBLOCK',kind='GEOSITE')
assert run(old,full)==(vpn+[category],['commit','apply'],[])
assert run(old+[category],full)==(vpn+[category],['commit','apply'],[])
assert run(vpn+[category],full)==(vpn+[category],[],[])
assert run(old,app)==(vpn,['reload','commit','apply'],hosts)
assert run(vpn,app,hosts)==(vpn,[],hosts)
assert run(old,'sync_all')==(old,[],[])
assert run(vpn,'sync_all',hosts)==(vpn,[],hosts)
assert run(vpn,'sync_all',hosts,['sub.'+hosts[0]])==(vpn,['reload'],hosts)
assert run(vpn,'sync_all',hosts,['not'+hosts[0]])==(vpn,[],hosts)
protected=[row(hosts[0],''),row(hosts[1],enabled='0'),row(hosts[2],'youtube-app other')]
assert run(protected,app)==(protected,[],[])
assert run(protected,full)==(protected+[category],['commit','apply'],[])
assert run(protected,'sync_all')==(protected,[],[])
assert run([row(hosts[0],kind='DOMAIN')],app,domains=hosts[:1])==(
    [row(hosts[0],kind='DOMAIN',target='UNBLOCK')],['reload','commit','apply'],hosts[:1])
assert run([row(hosts[0],target='REJECT')],app,domains=hosts[:1])==(
    [row(hosts[0],target='REJECT')],[],[])
ordinary=[row('example.test','ordinary')]
assert run(ordinary,app,owner='ordinary',domains=['example.test'])==(ordinary,[],[])
assert run([],app,owner='ordinary',domains=['example.test'])==(
    [row('example.test','ordinary','UNBLOCK')],['commit','apply'],[])
print('16 preset regression cases passed')
