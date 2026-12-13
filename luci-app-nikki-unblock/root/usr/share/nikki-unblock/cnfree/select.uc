import { open, stat } from 'fs';
const path = ARGV[0], sz = stat(path)?.size;
const fp = open(path, 'r');
const baseline = { 'category-ads-all': 918, github: 66, twitter: 24, facebook: 397, tiktok: 40, 'category-ai-!cn': 238, telegram: 21 };
const names = keys(baseline), kinds = [ 'DOMAIN-KEYWORD', 'DOMAIN-REGEX', 'DOMAIN-SUFFIX', 'DOMAIN' ];
let pos = 0, out = {};
function bad() { die("Invalid GeoSite data\n"); }
function bytes(n, end) {
 if (n < 0 || pos+n > end) bad();
 if (!n) return '';
 const v = fp.read(n);
 if (v == null || length(v) != n) bad();
 pos += n;
 return v;
}
function varint(end) {
 let n = 0;
 for (let shift=0; shift < 35; shift+=7) {
  const b = ord(bytes(1,end));
  n += (b & 127) * (1 << shift);
  if (b < 128) return n;
 }
 bad();
}
function jump(end) { if (!fp.seek(end,0)) bad(); pos=end; }
function fieldend(end) {
 const n=varint(end);
 if (n<0 || pos+n>end) bad();
 return pos+n;
}
if (!fp || sz < 100000 || sz > 9000000) bad();
while (pos < sz) {
 if (varint(sz) != 10) bad();
 const groupEnd = fieldend(sz);
 if (varint(groupEnd) != 10) bad();
 const name = lc(bytes(varint(groupEnd), groupEnd));
 if (index(names,name) < 0) { jump(groupEnd); continue; }
 if (out[name] != null) bad();
 let payload = [];
 while (pos < groupEnd) {
  if (varint(groupEnd) != 18) bad();
  const entryEnd=fieldend(groupEnd);
  let kind=0, value=null;
  while (pos<entryEnd) {
   const tag=varint(entryEnd);
   if (tag==8) kind=varint(entryEnd);
   else if (tag==18) value=bytes(varint(entryEnd),entryEnd);
   else if (tag==26) jump(fieldend(entryEnd));
   else bad();
  }
  if (kind<0 || kind>3 || !value || length(value)>500 || (kind!=1 && index(value, ',')>=0)) bad();
  for (let i=0; i<length(value); i++) if (ord(value,i)<32 || ord(value,i)==127) bad();
  push(payload, kinds[kind]+','+value);
  if (length(payload)>baseline[name]*3+30) bad();
 }
 if (length(payload)<baseline[name]/2) bad();
 out[name] = { type: 'inline', behavior: 'classical', format: 'text', payload };
}
fp.close();
let result={ 'rule-providers': {} };
for (let name in names) {
 if (out[name] == null) bad();
 result['rule-providers']['nipret-cnfree-'+name] = out[name];
}
printf('%J\n', result);
