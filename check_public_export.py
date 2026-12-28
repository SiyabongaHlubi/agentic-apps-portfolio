"""Offline source-only release preflight for the already sanitized portfolio.
No source names/content or unknown paths printed. No network, packaging or publish.
"""
from pathlib import Path
import argparse,hashlib,json,os,re,stat,subprocess
BASE=set('''
.gitignore
LICENSE
README.md
client-studio-demo/.gitignore
client-studio-demo/README.md
client-studio-demo/demo.py
client-studio-demo/test_demo.py
clipper-demo/.gitignore
clipper-demo/README.md
clipper-demo/clipper_demo/__init__.py
clipper-demo/clipper_demo/__main__.py
clipper-demo/clipper_demo/demo.py
clipper-demo/clipper_demo/feedback_learning.py
clipper-demo/clipper_demo/index.html
clipper-demo/clipper_demo/outcome_stage.py
clipper-demo/tests/test_demo.py
compilation-demo/.gitignore
compilation-demo/README.md
compilation-demo/demo.py
compilation-demo/test_demo.py
invoice-demo/.gitignore
invoice-demo/Accounting.swift
invoice-demo/Bill.swift
invoice-demo/DemoStorage.swift
invoice-demo/Info.plist
invoice-demo/README.md
invoice-demo/Recovery.swift
invoice-demo/build.sh
invoice-demo/demo-safety-test.mjs
invoice-demo/index.html
invoice-demo/main.swift
invoice-demo/storage-safety-test.swift
invoice-demo/upgrade-test.mjs
run-tests.sh
uploader-demo/.gitignore
uploader-demo/README.md
uploader-demo/demo.py
uploader-demo/scheduler.py
uploader-demo/tests/test_demo.py
'''.split())
OPTIONAL={'check_public_export.py','test_public_export.py'}
CAP=1024*1024
def need(ok,msg):
 if not ok:raise ValueError(msg)
def sig(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def check_rows(root,rows):
 # Reject inventory drift before opening any files, never print unknown paths.
 names=[x[0] for x in rows]
 need(len(names)==len(set(names)) and BASE<=set(names)<=BASE|OPTIONAL,'tracked inventory differs from reviewed source-only allowlist')
 for name,mode,oid,stage in rows:
  need(mode in ('100644','100755') and stage=='0' and re.fullmatch('[0-9a-f]{40}',oid) is not None,'unsafe index entry')
  p=root/name;need(p.resolve(strict=True)==p and p.is_relative_to(root),'symlink/path alias refused')
  s=p.lstat();need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and 0<=s.st_size<=CAP,'unsafe size/type/link')
  with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW),'rb') as f:
   need(sig(os.fstat(f.fileno()))==sig(s),'opened identity changed');raw=f.read(CAP+1);need(sig(os.fstat(f.fileno()))==sig(s),'read identity changed')
  need(len(raw)==s.st_size and sig(p.lstat())==sig(s),'file changed')
  need(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==oid,'working source differs from staged index')
  need(b'\0' not in raw,'binary content refused')
  try:raw.decode('utf-8')
  except UnicodeError:raise ValueError('non-UTF8 content refused') from None
 return {'status':'pass','tracked_source_files':len(rows),'scope':'reviewed tracked source-only allowlist and clean index bytes; not a secret/content/history audit'}
def audit(root):
 root=Path(root).resolve(strict=True)
 actual=subprocess.check_output(['git','-C',str(root),'rev-parse','--show-toplevel'],text=True).strip()
 need(Path(actual).resolve()==root,'not exact repo root')
 raw=subprocess.check_output(['git','-C',str(root),'ls-files','--stage','-z'])
 rows=[]
 for x in raw.split(b'\0'):
  if not x:continue
  head,name=x.split(b'\t',1);mode,oid,stage=head.decode().split(' ');rows.append((name.decode(),mode,oid,stage))
 return check_rows(root,rows)
def audit_commit(root,commit):
 """Inspect an exact committed tree without reading cloud-synced working files."""
 root=Path(root).resolve(strict=True);need(re.fullmatch('[0-9a-f]{40}',commit) is not None,'exact commit required')
 git=['git','--no-replace-objects','-C',str(root)]
 need(subprocess.check_output(git+['cat-file','-t',commit],text=True,timeout=10).strip()=='commit','object is not a commit')
 raw=subprocess.check_output(git+['ls-tree','-rz',commit],timeout=10);rows=[]
 for x in raw.split(b'\0'):
  if not x:continue
  head,name=x.split(b'\t',1);mode,typ,oid=head.decode().split(' ');rows.append((name.decode(),mode,typ,oid))
 names=[r[0] for r in rows];need(len(names)==len(set(names)) and BASE<=set(names)<=BASE|OPTIONAL,'committed source inventory differs')
 oids=[]
 for name,mode,typ,oid in rows:
  need(mode in ('100644','100755') and typ=='blob' and re.fullmatch('[0-9a-f]{40}',oid) is not None,'unsafe committed object');oids.append(oid)
 request=('\n'.join(oids)+'\n').encode()
 meta=subprocess.check_output(git+['cat-file','--batch-check'],input=request,timeout=20).decode().splitlines()
 need(len(meta)==len(oids),'committed batch metadata count')
 sizes=[]
 for oid,line in zip(oids,meta):
  fields=line.split();need(len(fields)==3 and fields[0]==oid and fields[1]=='blob' and fields[2].isdecimal(),'committed blob metadata')
  size=int(fields[2]);need(0<=size<=CAP,'committed source oversized');sizes.append(size)
 raw=subprocess.check_output(git+['cat-file','--batch'],input=request,timeout=20)
 offset=0
 for oid,size in zip(oids,sizes):
  end=raw.index(b'\n',offset);need(raw[offset:end]==f'{oid} blob {size}'.encode(),'committed batch header')
  b=raw[end+1:end+1+size];offset=end+1+size+1
  need(len(b)==size and raw[offset-1:offset]==b'\n' and hashlib.sha1(b'blob '+str(size).encode()+b'\0'+b).hexdigest()==oid and b'\0' not in b,'committed source blob mismatch')
  try:b.decode('utf-8')
  except UnicodeError:raise ValueError('non-UTF8 committed source') from None
 need(offset==len(raw),'unexpected committed batch tail')
 return {'status':'pass','commit':commit,'tracked_source_files':len(rows),'scope':'exact committed source-only allowlist; not a secret/content/history audit'}
def main():
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--commit');a=p.parse_args()
 try:print(json.dumps(audit_commit(a.root,a.commit) if a.commit else audit(a.root)))
 except (ValueError,OSError,subprocess.SubprocessError):raise SystemExit('HOLD: source-only release gate failed; inspect locally without exposing unknown data')
if __name__=='__main__':main()
