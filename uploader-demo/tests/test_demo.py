import unittest
from datetime import timedelta
from demo import MOCK_CLOCK, MockQuota, build_plan
from scheduler import stamp

class DemoTests(unittest.TestCase):
    def test_approval_quality_duplicate_and_slot(self):
        def row(n, approved=True, qc='pass', fingerprint='same'):
            return dict(mock_clip=n, approved=approved, qc=qc, fingerprint=fingerprint, source_reference='demo-source')
        data = [row('a'), row('b'), row('c', False), row('d', qc='hold')]
        scheduled = [{'status': {'privacyStatus': 'private', 'publishAt': stamp(MOCK_CLOCK.replace(hour=17))}}]
        result = build_plan(data, scheduled, MOCK_CLOCK)
        self.assertEqual(len(result['planned']), 1)
        self.assertEqual(len(result['held']), 3)
        self.assertNotEqual(result['planned'][0]['mock_slot'], scheduled[0]['status']['publishAt'])
        self.assertTrue(result['existing_slots_preserved'])

    def test_reserve_boundary_single_use(self):
        q = MockQuota()
        q.reconcile(count=7, observed=MOCK_CLOCK, complete=True, evidence='fixture', now=MOCK_CLOCK)
        q.reserve(MOCK_CLOCK)
        with self.assertRaises(ValueError): q.reserve(MOCK_CLOCK)
        t = MOCK_CLOCK + timedelta(seconds=1)
        q.reconcile(count=8, observed=t, complete=True, evidence='fixture', now=t)
        with self.assertRaises(ValueError): q.reserve(t)

    def test_stale_and_incomplete_receipt(self):
        q = MockQuota()
        with self.assertRaises(ValueError):
            q.reconcile(count=0, observed=MOCK_CLOCK, complete=False, evidence='fixture', now=MOCK_CLOCK)
        q.reconcile(count=0, observed=MOCK_CLOCK, complete=True, evidence='fixture', now=MOCK_CLOCK)
        with self.assertRaises(ValueError): q.reserve(MOCK_CLOCK + timedelta(minutes=3))

    def test_count_decrease_guard(self):
        q = MockQuota()
        q.reconcile(count=7, observed=MOCK_CLOCK, complete=True, evidence='fixture', now=MOCK_CLOCK)
        q.reserve(MOCK_CLOCK)
        t = MOCK_CLOCK + timedelta(seconds=1)
        with self.assertRaises(ValueError):
            q.reconcile(count=1, observed=t, complete=True, evidence='fixture', now=t)

if __name__ == '__main__':
    unittest.main()
