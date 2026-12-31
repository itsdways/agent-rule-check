"""Generate an explicitly synthetic example with real stdio interactions."""
import pathlib,sys,tempfile,json
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tests"))
from test_probe import run_fixture,probe
with tempfile.TemporaryDirectory() as d:
    f,_=run_fixture(pathlib.Path(d),"foreground")
    b,_=run_fixture(pathlib.Path(d),"background",False)
    report=probe.compare([f,b])
    report["example_kind"]="synthetic client intentionally omits background resources/read; not a real agent reproduction"
    print(json.dumps(report,indent=2))
