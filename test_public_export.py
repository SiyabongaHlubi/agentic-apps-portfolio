import hashlib,tempfile,unittest,pathlib,subprocess
import check_public_export as g
class Tests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.r=pathlib.Path(self.t.name).resolve();self.rows=[]
  for n in g.BASE:
   p=self.r/n;p.parent.mkdir(parents=True,exist_ok=True);b=b'fictional fixture';p.write_bytes(b);self.rows.append((n,'100644',hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),'0'))
 def test_base(self):self.assertEqual(g.check_rows(self.r,self.rows)['tracked_source_files'],39)
 def test_unknown_before_read(self):
  with self.assertRaisesRegex(ValueError,'inventory'):g.check_rows(self.r,self.rows+[('tenant-private.db','100644','0'*40,'0')])
 def test_workflow_remains_out_of_scope(self):
  with self.assertRaisesRegex(ValueError,'inventory'):g.check_rows(self.r,self.rows+[('.github/workflows/portable.yml','100644','0'*40,'0')])
 def test_modified(self):
  (self.r/'README.md').write_text('changed fictional record')
  with self.assertRaisesRegex(ValueError,'differs'):g.check_rows(self.r,self.rows)
 def test_alias(self):
  p=self.r/'README.md';p.unlink();p.symlink_to(self.r/'LICENSE')
  with self.assertRaisesRegex(ValueError,'alias'):g.check_rows(self.r,self.rows)
 def test_exact_synthetic_commit(self):
  subprocess.run(['git','-C',str(self.r),'init','-q'],check=True)
  subprocess.run(['git','-C',str(self.r),'add','-f','.'],check=True)
  subprocess.run(['git','-C',str(self.r),'-c','user.name=Fictional Fixture','-c','user.email=fixture@example.invalid','commit','-qm','synthetic'],check=True)
  commit=subprocess.check_output(['git','-C',str(self.r),'rev-parse','HEAD'],text=True).strip()
  self.assertEqual(g.audit_commit(self.r,commit)['tracked_source_files'],39)
  for ref in ('HEAD^{tree}','HEAD:README.md'):
   noncommit=subprocess.check_output(['git','-C',str(self.r),'rev-parse',ref],text=True).strip()
   with self.assertRaisesRegex(ValueError,'not a commit'):g.audit_commit(self.r,noncommit)
  # A local replacement ref must never alter the exact committed-tree proof.
  (self.r/'unexpected.txt').write_text('fictional unrelated fixture')
  subprocess.run(['git','-C',str(self.r),'add','unexpected.txt'],check=True)
  subprocess.run(['git','-C',str(self.r),'-c','user.name=Fictional Fixture','-c','user.email=fixture@example.invalid','commit','-qm','replacement fixture'],check=True)
  replacement=subprocess.check_output(['git','-C',str(self.r),'rev-parse','HEAD'],text=True).strip()
  subprocess.run(['git','-C',str(self.r),'replace',commit,replacement],check=True)
  self.assertEqual(g.audit_commit(self.r,commit)['tracked_source_files'],39)
  with self.assertRaisesRegex(ValueError,'inventory'):g.audit_commit(self.r,replacement)
if __name__=='__main__':unittest.main()
