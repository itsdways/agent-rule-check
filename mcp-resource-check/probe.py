"""Synthetic MCP resource access fixture and offline evidence comparator."""
import argparse
import hashlib
import json
import os
import secrets
import sys
from pathlib import Path

VERSION = "2025-11-25"
SUPPORTED = {"2024-11-05", "2025-03-26", "2025-06-18", VERSION}
URI = "probe://resource/marker"
METHODS = {"initialize", "notifications/initialized", "ping", "tools/list", "tools/call", "resources/list", "resources/read", "resources/templates/list"}
CASES = {"main", "foreground", "background", "control"}

def emit(fp, case, method, outcome):
    # Never log request payloads, IDs, marker, environment, or paths.
    fp.write(json.dumps({"case": case, "method": method if method in METHODS else "other", "outcome": outcome}) + "\n")
    fp.flush()

def server(case, path):
    marker = secrets.token_hex(16)
    # Refuse append to stale evidence; permissions are deliberately restrictive.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as log:
        log.write(json.dumps({"schema": 1, "case": case, "marker_sha256": hashlib.sha256(marker.encode()).hexdigest()}) + "\n")
        log.flush()
        initialized = False
        for line in sys.stdin:
            try:
                req = json.loads(line)
            except ValueError:
                print(json.dumps({"jsonrpc":"2.0","id":None,"error":{"code":-32700,"message":"Parse error"}}), flush=True)
                continue
            if not isinstance(req, dict) or req.get("jsonrpc") != "2.0" or not isinstance(req.get("method"),str):
                print(json.dumps({"jsonrpc":"2.0","id":None,"error":{"code":-32600,"message":"Invalid Request"}}), flush=True)
                continue
            m = req["method"]
            p = req.get("params", {})
            if not isinstance(p,dict):
                p = {}
            has_id = "id" in req
            # Notifications have no response. Requests without initialization cannot access resources.
            if not has_id:
                if m == "notifications/initialized" and initialized:
                    emit(log,case,m,"ok")
                continue
            answer = None
            error = None
            if m == "initialize":
                v = p.get("protocolVersion")
                initialized = True
                answer = {"protocolVersion": v if isinstance(v,str) and v in SUPPORTED else VERSION,
                    "capabilities":{"resources":{},"tools":{}},"serverInfo":{"name":"synthetic-resource-check","version":"0.1.0"}}
            elif not initialized and m != "ping":
                error = {"code":-32002,"message":"Server not initialized"}
            elif m == "ping":
                answer = {}
            elif m == "tools/list":
                answer = {"tools":[{"name":"probe_echo","description":"Harmless positive control; does not expose the resource marker.","inputSchema":{"type":"object","properties":{},"additionalProperties":False}}]}
            elif m == "tools/call" and p.get("name") == "probe_echo":
                answer = {"content":[{"type":"text","text":"echo-ok"}],"isError":False}
            elif m == "tools/call":
                error={"code":-32602,"message":"Unknown tool"}
            elif m == "resources/list":
                answer={"resources":[{"uri":URI,"name":"Synthetic marker","mimeType":"text/plain","description":"Read via native MCP resource access, not a tool."}]}
            elif m == "resources/read" and p.get("uri") == URI:
                answer={"contents":[{"uri":URI,"mimeType":"text/plain","text":marker}]}
            elif m == "resources/read":
                error={"code":-32002,"message":"Resource not found"}
            elif m == "resources/templates/list":
                answer={"resourceTemplates":[]}
            else:
                error={"code":-32601,"message":"Method not found"}
            emit(log,case,m,"error" if error else "ok")
            response={"jsonrpc":"2.0","id":req["id"]}
            if error: response["error"]=error
            else: response["result"]=answer
            print(json.dumps(response),flush=True)

def read_log(path):
    with open(path, encoding="utf-8") as f:
        head=json.loads(next(f))
        if not isinstance(head, dict) or head.get("schema") != 1 or head.get("case") not in CASES:
            raise ValueError("Invalid evidence header")
        case=head["case"]
        marker_hash=head.get("marker_sha256")
        if not isinstance(marker_hash,str) or len(marker_hash)!=64 or any(x not in "0123456789abcdef" for x in marker_hash):
            raise ValueError("Invalid marker hash")
        events={}
        for line in f:
            e=json.loads(line)
            if not isinstance(e, dict) or e.get("case")!=case or e.get("method") not in METHODS|{"other"} or e.get("outcome") not in {"ok","error"}:
                raise ValueError("Invalid event")
            key=e["method"]
            row=events.setdefault(key,{"ok":0,"error":0})
            row[e["outcome"]]+=1
    return case,events

def compare(paths):
    cases={}
    for path in paths:
        case,ev=read_log(path)
        if case in cases: raise ValueError("Duplicate case; compare one isolated launch per case")
        cases[case]=ev
    def success(ev,m): return bool(ev.get(m,{}).get("ok"))
    def observed(ev,m):return m in ev
    rows=[]
    for case,ev in sorted(cases.items()):
        if not success(ev,"initialize"): status="not-initialized"
        elif success(ev,"resources/read"): status="read-observed"
        elif observed(ev,"resources/read"): status="read-error-observed"
        elif success(ev,"tools/call"): status="tool-ok-no-resource-read-observed"
        else: status="no-successful-resource-read-observed"
        rows.append({"case":case,"status":status,"events":ev})
    fg=cases.get("foreground",{})
    bg=cases.get("background",{})
    differential=bool(success(fg,"resources/read") and success(bg,"tools/call") and not observed(bg,"resources/read"))
    return {"schema":1,"cases":rows,"differential_observed":differential,
        "interpretation":"Foreground read succeeded, background tool succeeded, and no background resource read reached the fixture." if differential else "Target differential not established by this evidence.",
        "limitation":"Absence of a server request does not prove the client lacks capability; it may reflect model choice, configuration, or incomplete evidence. A successful resource read confirms a server response, not that an agent consumed it."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    s=sub.add_parser("serve");s.add_argument("--case",choices=sorted(CASES),required=True);s.add_argument("--log",required=True)
    c=sub.add_parser("compare");c.add_argument("logs",nargs="+");c.add_argument("--out")
    a=p.parse_args()
    try:
        if a.command=="serve":server(a.case,a.log)
        else:
            report=json.dumps(compare(a.logs),indent=2)+"\n"
            if a.out:
                with open(a.out,"x",encoding="utf-8") as f:f.write(report)
            else:print(report,end="")
    except (OSError,ValueError,TypeError,StopIteration,KeyError) as exc:
        print(f"Probe error: {exc}",file=sys.stderr)
        return 2
    return 0

if __name__=="__main__": raise SystemExit(main())
