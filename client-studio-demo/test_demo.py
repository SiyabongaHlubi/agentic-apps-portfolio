import unittest,tempfile
from pathlib import Path
import demo
class TestClientStudio(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.s=demo.Store(Path(self.tmp.name))
        self.cid,self.pid,self.p=demo.fixture(self.s)
    def test_requires_approval(self):
        with self.assertRaises(ValueError): self.s.export(self.p)
    def test_approval_hash(self):
        self.s.decision(self.p,"fixture-1","approved","","")
        self.assertEqual(self.s.export(self.p)["count"],1)
        (self.p/"exports/synthetic.mp4").write_bytes(b"CHANGED FIXTURE")
        with self.assertRaises(ValueError): self.s.export(self.p)
    def test_rejection_reason(self):
        with self.assertRaises(ValueError): self.s.decision(self.p,"fixture-1","rejected","","")
    def test_cross_client(self):
        other=self.s.add_client("Other synthetic client")["id"]
        with self.assertRaises((ValueError,OSError)): self.s.project(other,self.pid)
