
import csv
import hashlib
import io
import unittest
from pipeline.loading.load_s01 import COLS, validate

class LoadingTests(unittest.TestCase):
    def fixture(self, duplicate=False):
        row = ['x','1','Lian','m','Model','i','Issue','started','2026-08-27T19:29:47','s','full','0','0','0','4','','Model','model_x']
        out = io.StringIO(); writer = csv.writer(out); writer.writerow(COLS); writer.writerow(row)
        if duplicate: writer.writerow(row)
        raw = out.getvalue().encode(); return raw, hashlib.sha256(raw).hexdigest()
    def test_valid(self):
        raw, digest = self.fixture(); self.assertEqual(len(validate(raw,digest,1)),1)
    def test_bad_hash(self):
        raw, _ = self.fixture(); self.assertRaises(ValueError,validate,raw,'bad',1)
    def test_count(self):
        raw,digest = self.fixture(); self.assertRaises(ValueError,validate,raw,digest,2)
    def test_duplicate(self):
        raw,digest = self.fixture(True); self.assertRaises(ValueError,validate,raw,digest,2)
    def test_schema(self):
        raw=b'id\nx\n'; self.assertRaises(ValueError,validate,raw,hashlib.sha256(raw).hexdigest(),1)
