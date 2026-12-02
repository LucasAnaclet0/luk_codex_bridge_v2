"""Offline fixture contract for the LUK supervisor; never invokes real runners."""
import hashlib
import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import Mock

EXPECTED = 'd43a394452798e55a1c3ed345ad48b8b4da6709ba94d22099e9dd81ef5656be2'


def suite(source):
    class Contract(unittest.TestCase):
        def setUp(self):
            t = tempfile.TemporaryDirectory()
            self.addCleanup(t.cleanup)
            self.root = pathlib.Path(t.name)
            for name in ('research_cycle_dev', 'inbox', 'active', 'done'):
                (self.root / name).mkdir()
            self.state = self.root / 'research_cycle_dev/loop_progress.json'
            self.ns = {'__name__': 'offline_fixture'}
            exec(compile(source, 'supervisor_fixture', 'exec'), self.ns)
            self.clock = Mock(return_value=1000)
            self.a = Mock(return_value={'status': 'UNCHANGED'})
            self.b = Mock(return_value={'status': 'NO_NEW_SUPPORTED_REPAIR'})
            self.ns.update(R=self.root, gate=Mock(), research_task=self.a,
                           repair_task=self.b, inputs=lambda n: 'input1',
                           time=type('Clock', (), {'time': self.clock})())
            self.tick = self.ns['local_dev_cycle']
        def data(self):
            return json.loads(self.state.read_text())['tasks']
        def test_persistent_backoff(self):
            self.tick(); self.tick()
            self.a.assert_called_once(); self.b.assert_called_once()
            self.clock.return_value = 1120
            self.tick()
            self.assertEqual(self.data()['research']['until'], 1360)
            self.assertEqual(self.data()['research']['runs'], 2)
        def test_new_input(self):
            self.tick(); self.ns['inputs'] = lambda n: 'input2'; self.tick()
            self.assertEqual(self.a.call_count, 2)
            self.assertEqual(self.data()['research']['runs'], 1)
        def test_interrupted_retry(self):
            self.tick(); d = json.loads(self.state.read_text())
            d['tasks']['research']['status'] = 'RUNNING'
            self.state.write_text(json.dumps(d)); self.tick()
            self.assertEqual(self.data()['research']['status'], 'INTERRUPTED')
            self.clock.return_value = 1120; self.tick()
            self.assertEqual(self.a.call_count, 2)
        def test_independent_task_on_failure(self):
            self.a.side_effect = RuntimeError('fixture')
            self.tick(); self.b.assert_called_once()
            self.assertEqual(self.data()['research']['result']['status'], 'BLOCKED')
        def test_stop_between_tasks(self):
            def stop():
                (self.root / 'STOP').touch()
                return {'status': 'DONE'}
            self.a.side_effect = stop; self.tick(); self.b.assert_not_called()
        def test_corrupt_schema(self):
            self.state.write_text('{}')
            with self.assertRaises(ValueError): self.tick()
            self.a.assert_not_called(); self.b.assert_not_called()
        def test_blocked_active_mission(self):
            (self.root / 'active/pending').touch()
            self.ns['tick'](); self.a.assert_called_once(); self.b.assert_called_once()
            status = json.loads((self.root / 'status.json').read_text())
            self.assertEqual(status['status'], 'RECOVERY_REQUIRED')
            self.assertIs(status['promotion_allowed'], False)
    return unittest.defaultTestLoader.loadTestsFromTestCase(Contract)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('Usage: python3 -B validate_loop.py /path/to/DEV/supervisor.py')
    source = pathlib.Path(sys.argv[1]).read_bytes()
    if hashlib.sha256(source).hexdigest() != EXPECTED:
        sys.exit('Unexpected candidate SHA256; no execution')
    sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite(source)).wasSuccessful())
