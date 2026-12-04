import unittest, tempfile, hashlib, json
from pathlib import Path
from evidence import validate, eligible, retry_after, save

class EvidenceTests(unittest.TestCase):
    def test_integrity(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'proof'; p.write_bytes(b'proof')
            r = dict(id='proof', path='proof', sha256=hashlib.sha256(b'proof').hexdigest())
            self.assertTrue(validate(d,[r],['proof']))
            for records, required in [([],['proof']),([r],[]),([r],['missing']),([r,r],['proof']),([dict(r,path='../outside')],['proof']),([dict(r,sha256='0'*64)],['proof'])]:
                with self.assertRaises(ValueError): validate(d,records,required)
            p.write_bytes(b'tampered')
            with self.assertRaises(ValueError): validate(d,[r],['proof'])
    def test_dependencies(self):
        t=dict(dependencies=['a'],fingerprint='old',state='pending')
        self.assertFalse(eligible(t,{},'new',100))
        self.assertTrue(eligible(t,{'a':{'state':'verified'}},'new',100))
    def test_retry(self):
        t=dict(dependencies=[],fingerprint='old',state='blocked')
        self.assertFalse(eligible(t,{},'old',100))
        self.assertTrue(eligible(t,{},'new',100))
        t.update(state='pending',retry_after=200)
        self.assertFalse(eligible(t,{},'old',199))
        self.assertTrue(eligible(t,{},'old',200))
        self.assertEqual(retry_after(100,1),160)
        self.assertEqual(retry_after(100,100),3700)
    def test_persistence(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'state.json'; save(p,{'state':'pending'})
            with self.assertRaises(ValueError): save(p,{'bad':float('nan')})
            self.assertEqual(json.loads(p.read_text()),{'state':'pending'})
            self.assertEqual(list(Path(d).iterdir()),[p])

if __name__ == '__main__': unittest.main()
