import tempfile, unittest
from pathlib import Path
from evidence_guard import digest, fingerprint, verify, compare_and_save
class GuardTests(unittest.TestCase):
    def test_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a'; p.write_bytes(b'good')
            m=[dict(id='a',path='a',sha256=digest(b'good'))]
            pin=fingerprint(m,{})
            self.assertTrue(verify(d,m,m,pin))
            p.write_bytes(b'bad')
            with self.assertRaises(ValueError): verify(d,m,m,pin)
            forged=[dict(id='a',path='a',sha256=digest(b'bad'))]
            with self.assertRaises(ValueError): verify(d,forged,forged,pin)
    def test_cas(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'state'; old=compare_and_save(p,None,{'n':0})
            new=compare_and_save(p,old,{'n':1})
            with self.assertRaises(ValueError): compare_and_save(p,old,{'n':2})
            self.assertEqual(digest(p.read_bytes()),new)
    def test_dependencies(self):
        self.assertNotEqual(fingerprint('x',{'a':'1'}),fingerprint('x',{'a':'2'}))
