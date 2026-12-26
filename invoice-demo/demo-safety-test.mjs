import fs from 'node:fs';
import assert from 'node:assert/strict';
import vm from 'node:vm';
const html=fs.readFileSync('index.html','utf8');
const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
new vm.Script(script,{filename:'index.html:inline'});
const defaults=JSON.parse(script.match(/^const company=(\{.*\});$/m)[1]);
assert.equal(defaults.email,'invoices@example.invalid');
assert.equal(defaults.account,'NOT-A-REAL-ACCOUNT');
assert.match(defaults.bank,/DO NOT PAY/);
assert.match(html,/FICTIONAL DEMO — NOT A PAYMENT REQUEST/);
assert.match(html,/Sample Apartment A/);
assert.match(html,/Sample Apartment B/);
assert.match(html,/connect-src 'none'/);
const native=fs.readFileSync('main.swift','utf8'), recovery=fs.readFileSync('Recovery.swift','utf8');
assert.match(native,/appendingPathComponent\("Invoice Portfolio Demo"\)/);
assert.match(native,/draft\.json/);
assert.doesNotMatch(native,/NSAppleScript|tell application "Mail"|executeAndReturnError/);
assert.match(native,/decisionHandler\(navigationAction.request.url == allowed \? \.allow : \.cancel\)/);
assert.match(recovery,/local.appendingPathComponent\("LocalSnapshots"\)/);
assert.doesNotMatch(recovery,/Mobile Documents|ubiquityIdentityToken/);
for(const name of ['index.html','main.swift','Recovery.swift','Info.plist']){
 const source=fs.readFileSync(name,'utf8');
 assert.doesNotMatch(source,/\/Users\/[A-Za-z0-9_-]+\/|[A-Za-z0-9._%+-]+@(?!example\.(?:org|invalid)\b)[A-Za-z0-9.-]+\.[A-Za-z]{2,}/);
}
console.log('PASS: fictional defaults, explicit demo invoice, local-only drafts/snapshots, navigation and network restrictions, JS syntax');
import os from 'node:os';
import path from 'node:path';
const form=html.match(/<form id=editor>([\s\S]*?)<\/form>/)[1];
const fields=Object.fromEntries([...form.matchAll(/<(input|select)\b[^>]*\bid=([\w]+)[^>]*>/g)].map(m=>[m[2],m[0].match(/\bvalue="([^"]*)"/)?.[1]??(m[1]==='select'?'Evergreen':'')]));
const model={...fields,...defaults,issued:'2027-01-01',paid:'0'};
const context=vm.createContext({keys:Object.keys(fields)});
const oneLine=name=>script.match(new RegExp('^function '+name+'\\([^\\n]+$', 'm'))[0];
const seed=script.slice(script.indexOf('function demoSeed('),script.indexOf('function start(s,test)'));
vm.runInContext("const today=()=> '2027-01-01',id=x=>x.prefix+'-'+x.month,cents=x=>Math.round(+x*100),total=x=>cents(x.rent)+cents(x.power),balance=x=>total(x)-cents(x.paid);\n"+['fresh','billingDue','valid'].map(oneLine).join('\n')+'\n'+seed+'\nglobalThis.test={demoSeed,valid}',context);
const temp=fs.mkdtempSync(path.join(os.tmpdir(),'invoice-portfolio-test-'));
try {
 const database=context.test.demoSeed(model); assert.equal(database.items.length,2); assert.ok(context.test.valid(database));
 const dataPath=path.join(temp,'Invoices.json');fs.writeFileSync(dataPath,JSON.stringify(database),{flag:'wx',mode:0o600});
 assert.ok(context.test.valid(JSON.parse(fs.readFileSync(dataPath,'utf8'))));
 console.log('PASS: actual default seed, two fictional invoice records, schema and isolated temporary persistence');
} finally {fs.rmSync(temp,{recursive:true,force:true})}

const storage=fs.readFileSync('DemoStorage.swift','utf8'), bill=fs.readFileSync('Bill.swift','utf8'), build=fs.readFileSync('build.sh','utf8');
assert.match(native,/Native self-test path mode is disabled/);
assert.doesNotMatch(native,/CommandLine.arguments.last/);
assert.match(storage,/lstat\(current.path,&info\)/);
assert.match(storage,/lstat\(url.path,&info\)/);
assert.match(storage,/O_NOFOLLOW/);
assert.match(storage,/st_nlink==1/);
assert.match(native,/checkedLock\(lock\)/);
assert.match(recovery,/checkedLock\(lock\)/);
assert.match(recovery,/try checkedNewFile\(target\)/);
assert.match(bill,/FICTIONAL DEMO — NOT A REAL PAYMENT RECEIPT/);
assert.match(native,/FICTIONAL DEMO - Invoice backup.json/);
assert.match(build,/\[ -e .build \] \|\| \[ -L .build \]/);
assert.doesNotMatch(html,/>Open in Mail<|>Mail all</);
console.log('PASS: path-safety and explicit demo export labels are present');
