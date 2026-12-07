import json, tempfile, unittest, multiprocessing
from pathlib import Path
from progress_store import ProgressStore

def writer(path, token, value, barrier, queue):
    barrier.wait(timeout=5)
    try:
        ProgressStore(path).write({'tasks': {'winner': value}}, token)
        queue.put('ok')
    except ValueError as exc:
        queue.put(str(exc))

class Tests(unittest.TestCase):
    def test_concurrent(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'progress.json'
            p.write_text('{"tasks":{}}')
            store = ProgressStore(p)
            _, token = store.read()
            ctx = multiprocessing.get_context('fork')
            barrier, queue = ctx.Barrier(2), ctx.Queue()
            workers = [ctx.Process(target=writer,args=(p,token,i,barrier,queue)) for i in range(2)]
            for w in workers: w.start()
            for w in workers:
                w.join(8)
                self.assertEqual(w.exitcode,0)
            self.assertEqual(sorted(queue.get(timeout=2) for _ in workers), ['ok','stale state'])
            state, new = store.read()
            self.assertIn(state['tasks']['winner'], [0,1])
            self.assertNotEqual(token,new)
            with self.assertRaises(ValueError): store.write({'tasks':{}},token)
            self.assertEqual(store.read(),(state,new))
            store.write({'tasks':{'next':True}},new)
            self.assertEqual(store.read()[0],{'tasks':{'next':True}})
    def test_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'progress.json'; p.write_text('{"tasks":{}}')
            s=ProgressStore(p); before=s.read()
            with self.assertRaises(ValueError): s.write({},before[1])
            self.assertEqual(s.read(),before)
