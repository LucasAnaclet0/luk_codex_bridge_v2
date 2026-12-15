"""DEV scheduler recovery: unresolved state must never authorize replay."""
import json
import tempfile
import unittest
from pathlib import Path
from evidence import eligible, save


class RecoveryEligibilityTests(unittest.TestCase):
    def task(self, state, **kwargs):
        t = dict(state=state, fingerprint='old', dependencies=[])
        t.update(kwargs)
        return t

    def test_running_never_reeligible(self):
        for fp in ('old', 'new'):
            with self.subTest(fingerprint=fp):
                self.assertFalse(eligible(self.task('running'), {}, fp, 1000))

    def test_uncertain_and_interrupted_never_reeligible(self):
        for state in ('uncertain', 'interrupted', 'RUNNING', 'INTERRUPTED'):
            for fp in ('old', 'new'):
                with self.subTest(state=state, fingerprint=fp):
                    self.assertFalse(eligible(self.task(state), {}, fp, 1000))

    def test_unrecognized_and_pending_readback_fail_closed(self):
        for state in ('published_pending_integration',
                      'tested_published_pending_readback',
                      'local_verified_pending_integration', 'unknown', None):
            with self.subTest(state=state):
                self.assertFalse(eligible(self.task(state), {}, 'new', 1000))

    def test_persisted_unresolved_state_after_reload(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'progress.json'
            save(p, {'tasks': {'a': self.task('uncertain')}})
            tasks = json.loads(p.read_text())['tasks']
            self.assertFalse(eligible(tasks['a'], tasks, 'new', 1000))
            # Only an explicitly reconciled state is eligible for a new attempt.
            tasks['a']['state'] = 'pending'
            save(p, {'tasks': tasks})
            tasks = json.loads(p.read_text())['tasks']
            self.assertTrue(eligible(tasks['a'], tasks, 'new', 1000))

    def test_allowed_state_contract_preserved(self):
        self.assertFalse(eligible(self.task('pending', retry_after=200), {}, 'old', 199))
        self.assertTrue(eligible(self.task('pending', retry_after=200), {}, 'old', 200))
        self.assertTrue(eligible(self.task('failed'), {}, 'old', 1000))
        for state in ('verified', 'blocked'):
            self.assertFalse(eligible(self.task(state), {}, 'old', 1000))
            self.assertTrue(eligible(self.task(state), {}, 'new', 1000))
        self.assertFalse(eligible(self.task('pending', dependencies=['x']), {}, 'new', 1000))


if __name__ == '__main__':
    unittest.main()
