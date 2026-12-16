"""Targeted characterization of hash-pinned supervisor source excerpts.
No production imports, no external runners or network operations.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

# Exact excerpts returned by approved Terminal V2 plan 86f262d7... .
SOURCE = '''def save(p,v):
 with tempfile.NamedTemporaryFile(mode='w',dir=p.parent,delete=False) as f:
  json.dump(v,f);f.flush();os.fsync(f.fileno())
 os.replace(f.name,p);fd=os.open(p.parent,os.O_DIRECTORY);os.fsync(fd);os.close(fd)
def local_dev_cycle():
 p=R/'research_cycle_dev/loop_progress.json'
 if p.is_symlink():raise ValueError('STATE_SYMLINK')
 d=json.loads(p.read_text()) if p.exists() else {'schema':1,'tasks':{}}
 if d.get('schema')!=1 or not isinstance(d.get('tasks'),dict):raise ValueError('STATE_SCHEMA')
 out={}
 for name,fn in [('research',research_task),('repair',repair_task)]:
  label=name+'_cycle';now=int(time.time());key=inputs(name);v=d['tasks'].get(name,{})
  if (R/'STOP').exists():out[label]={'status':'STOPPED'};continue
  if v.get('status')=='RUNNING':
   v.update(status='INTERRUPTED',at=now,until=now+120);save(p,d)
  same=v.get('key')==key
  if same and v.get('at',0)<=now<v.get('until',0):
   out[label]={'status':'DEFERRED','previous':v['status']};continue
  v=dict(key=key,status='RUNNING',at=now,runs=(v.get('runs',0)+1 if same else 1))
  d['tasks'][name]=v;save(p,d)
  try:
   res=fn()
   if res.get('status') not in ('DONE','UNCHANGED','REPAIRS_GENERATED','NO_NEW_SUPPORTED_REPAIR','BLOCKED'):raise ValueError()
  except Exception as e:res={'status':'BLOCKED','reason':type(e).__name__}
  end=int(time.time());v.update(status=res['status'],at=end,until=end+min(3600,120*2**min(5,v['runs']-1)),result=res);save(p,d);out[label]=res
 return out
'''
# Child exits after a durable synthetic effect but before the completion record.
# The simulated effect is intentionally non-idempotent to show the policy's
# limitation, not to claim the real research/repair functions have this effect.
CHILD = '''import json, os, sys, tempfile
from pathlib import Path
from types import SimpleNamespace
root, key, now, crash = sys.argv[1:]
R = Path(root)
time = SimpleNamespace(time=lambda: int(now))
def inputs(name): return key if name == 'research' else 'repair-fixed'
def research_task():
 with (R/'synthetic_effects').open('a') as f:
  f.write('effect\\n'); f.flush(); os.fsync(f.fileno())
 if crash == '1': os._exit(73)
 return {'status':'DONE'}
def repair_task(): return {'status':'UNCHANGED'}
''' + SOURCE + '\nprint(json.dumps(local_dev_cycle()))\n'

class Contract(unittest.TestCase):
    def invoke(self, root, key, now, crash=False):
        return subprocess.run([sys.executable, '-I', '-B', '-c', CHILD,
                               str(root), key, str(now), str(int(crash))],
                              env={'PATH': os.defpath}, cwd=root,
                              capture_output=True, text=True, timeout=10)

    def interrupted(self, root):
        (root/'research_cycle_dev').mkdir()
        result = self.invoke(root, 'old', 1000, True)
        self.assertEqual(result.returncode, 73, result.stderr)
        state = json.loads((root/'research_cycle_dev/loop_progress.json').read_text())
        self.assertEqual(state['tasks']['research']['status'], 'RUNNING')
        self.assertEqual((root/'synthetic_effects').read_text(), 'effect\n')

    def test_same_fingerprint_is_deferred_after_crash(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.interrupted(root)
            result = self.invoke(root, 'old', 1001)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)['research_cycle']['status'], 'DEFERRED')
            self.assertEqual((root/'synthetic_effects').read_text(), 'effect\n')
            state = json.loads((root/'research_cycle_dev/loop_progress.json').read_text())
            self.assertEqual(state['tasks']['research']['status'], 'INTERRUPTED')
            self.assertEqual(state['tasks']['research']['until'], 1121)

    def test_changed_fingerprint_characterizes_immediate_retry(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.interrupted(root)
            result = self.invoke(root, 'new', 1001)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)['research_cycle']['status'], 'DONE')
            self.assertEqual((root/'synthetic_effects').read_text(), 'effect\neffect\n')

if __name__ == '__main__':
    unittest.main(verbosity=2)
