"""DEV-only process interruption checks; not executor or host certification."""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from progress_store import ProgressStore
import evidence

CHILD = """
import os, sys
from pathlib import Path
from progress_store import ProgressStore
import evidence
p, mode = sys.argv[1:]
s = ProgressStore(p)
state, token = s.read()
state['tasks']['first'] = 'verified'
replace = evidence.os.replace
def interrupt(src, dst):
    if mode == 'after':
        replace(src, dst)
    os._exit(73)
evidence.os.replace = interrupt
s.write(state, token)
"""


class RecoveryTests(unittest.TestCase):
    def crash(self, path, mode):
        result = subprocess.run([sys.executable, '-B', '-c', CHILD,
                                 str(path), mode], cwd=Path(__file__).parent,
                                env={'PATH': os.defpath}, timeout=10)
        self.assertEqual(result.returncode, 73)

    def test_before_replace_restart(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'progress.json'
            p.write_text('{"tasks":{"first":"pending"}}')
            before = ProgressStore(p).read()
            self.crash(p, 'before')
            store = ProgressStore(p)
            self.assertEqual(store.read(), before)
            store.write({'tasks':{'first':'verified'}}, before[1])
            self.assertEqual(ProgressStore(p).read()[0]['tasks']['first'], 'verified')

    def test_after_replace_restart_stale_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'progress.json'
            p.write_text('{"tasks":{"first":"pending"}}')
            before = ProgressStore(p).read()
            self.crash(p, 'after')
            store = ProgressStore(p)
            state, token = store.read()
            self.assertEqual(state['tasks']['first'], 'verified')
            with self.assertRaisesRegex(ValueError, 'stale state'):
                store.write(before[0], before[1])
            state['tasks']['second'] = 'verified'
            store.write(state, token)
            self.assertEqual(ProgressStore(p).read()[0], state)

    def test_file_sync_precedes_replace_and_directory_sync(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'progress.json'
            calls = []
            sync, replace = os.fsync, os.replace
            def observe_sync(fd):
                calls.append('directory' if stat.S_ISDIR(os.fstat(fd).st_mode) else 'file')
                sync(fd)
            def observe_replace(src, dst):
                calls.append('replace')
                replace(src, dst)
            with patch.object(evidence.os, 'fsync', observe_sync), patch.object(evidence.os, 'replace', observe_replace):
                evidence.save(p, {'tasks': {}})
            self.assertEqual(calls, ['file', 'replace', 'directory'])

    def test_directory_sync_failure_requires_readback(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'progress.json'
            p.write_text('{"tasks":{}}')
            store = ProgressStore(p)
            old, token = store.read()
            sync = os.fsync
            def fail_dir(fd):
                if stat.S_ISDIR(os.fstat(fd).st_mode):
                    raise OSError('directory sync failed')
                sync(fd)
            with patch.object(evidence.os, 'fsync', fail_dir):
                with self.assertRaises(OSError):
                    store.write({'tasks':{'first':'verified'}}, token)
            state, fresh = ProgressStore(p).read()
            self.assertEqual(state, {'tasks':{'first':'verified'}})
            self.assertNotEqual(fresh, token)
            with self.assertRaisesRegex(ValueError, 'stale state'):
                store.write(old, token)


if __name__ == '__main__':
    unittest.main()
