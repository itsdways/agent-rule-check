import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
import hashlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import probe

ROOT=pathlib.Path(__file__).resolve().parents[1]
def run_fixture(folder,case,read=True,error=False):
    log=folder/(case+".jsonl")
    requests=[
        {"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"synthetic-test","version":"1"}}},
        {"jsonrpc":"2.0","method":"notifications/initialized"},
        {"jsonrpc":"2.0","id":2,"method":"tools/list"},
        {"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"probe_echo","arguments":{}}},
        {"jsonrpc":"2.0","id":4,"method":"resources/list"},
    ]
    if read: requests.append({"jsonrpc":"2.0","id":5,"method":"resources/read","params":{"uri":"probe://wrong" if error else probe.URI}})
    proc=subprocess.run([sys.executable,str(ROOT/"probe.py"),"serve","--case",case,"--log",str(log)],input="".join(json.dumps(r)+"\n" for r in requests),text=True,capture_output=True,check=True)
    return log,[json.loads(l) for l in proc.stdout.splitlines()]

class Tests(unittest.TestCase):
    def test_stdio_real_protocol(self):
        with tempfile.TemporaryDirectory() as d:
            log,out=run_fixture(pathlib.Path(d),"foreground")
            self.assertEqual(len(out),5)
            self.assertEqual(out[0]["result"]["protocolVersion"],probe.VERSION)
            self.assertEqual(out[1]["result"]["tools"][0]["name"],"probe_echo")
            self.assertEqual(out[2]["result"]["content"][0]["text"],"echo-ok")
            token=out[4]["result"]["contents"][0]["text"]
            self.assertNotIn(token,log.read_text())
            self.assertEqual(json.loads(log.read_text().splitlines()[0])["marker_sha256"],hashlib.sha256(token.encode()).hexdigest())
    def test_differential(self):
        with tempfile.TemporaryDirectory() as d:
            folder=pathlib.Path(d)
            f,_=run_fixture(folder,"foreground")
            b,_=run_fixture(folder,"background",False)
            report=probe.compare([f,b])
            self.assertTrue(report["differential_observed"])
            self.assertIn("does not prove",report["limitation"])
    def test_both_read(self):
        with tempfile.TemporaryDirectory() as d:
            folder=pathlib.Path(d)
            f,_=run_fixture(folder,"foreground")
            b,_=run_fixture(folder,"background")
            self.assertFalse(probe.compare([f,b])["differential_observed"])
    def test_read_error_distinct(self):
        with tempfile.TemporaryDirectory() as d:
            f,r=run_fixture(pathlib.Path(d),"foreground",True,True)
            self.assertEqual(r[-1]["error"]["code"],-32002)
            self.assertEqual(probe.compare([f])["cases"][0]["status"],"read-error-observed")
    def test_duplicate_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            f,_=run_fixture(pathlib.Path(d),"foreground")
            with self.assertRaises(ValueError):probe.compare([f,f])
    def test_malformed_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            f=pathlib.Path(d)/"bad"
            f.write_text('{"schema":1,"case":"unexpected"}\n')
            with self.assertRaises(ValueError):probe.read_log(f)
    def test_existing_log_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"exists"; p.write_text("keep")
            r=subprocess.run([sys.executable,str(ROOT/"probe.py"),"serve","--case","control","--log",str(p)],text=True,input="",capture_output=True)
            self.assertEqual(r.returncode,2); self.assertEqual(p.read_text(),"keep")

if __name__=="__main__":unittest.main()
