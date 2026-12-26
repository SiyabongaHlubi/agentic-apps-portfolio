import unittest
import demo
class TestCompilation(unittest.TestCase):
    def test_plan(self):
        rows=demo.example()
        self.assertEqual(len(rows),3)
        self.assertEqual(rows[0][0]["end"]-rows[0][0]["start"],2.5)
        self.assertFalse(rows[0][1])
    def test_payoff_outside_cut(self):
        with self.assertRaises(ValueError):
            demo.validate({"title":"Demo","scenes":[{"id":"scene-a","start":0,"end":3,"payoff":4,"approved":True}]},render=True)
    def test_unapproved(self):
        with self.assertRaises(ValueError):
            demo.validate({"title":"Demo","scenes":[{"id":"scene-a","start":0,"end":4,"payoff":2,"approved":False}]},render=True)
    def test_duplicate(self):
        a={"id":"scene-a","start":0,"end":4,"payoff":2,"approved":True}
        with self.assertRaises(ValueError): demo.validate({"title":"Demo","scenes":[a,a]})
