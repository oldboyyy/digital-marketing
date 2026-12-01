"""Birge test server. Run: .venv/bin/python -I Project2/tools/serve.py
Phones on the same Wi-Fi open the printed link. Finished sessions are saved as
testing/exports/P1.json, P2.json ... Existing files are never overwritten.
Stop with Ctrl+C. Uses plain HTTP, so run it only on a network you trust."""
import json, re, socket, sys, threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
R = Path(__file__).resolve().parents[1]
EXP, DRY, MET = R / "testing/exports", R / "testing/rehearsal", R / "testing/metrics"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8468
LOCK = threading.Lock()
EVENTS = {"visit", "check_listing", "cmp", "req", "share"}
now = lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")

def clean(d):
    """Return a session holding only known fields of the right type, or None."""
    txt = lambda v, n=2000: v[:n] if isinstance(v, str) else ""
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    if not isinstance(d, dict) or d.get("consent") is not True: return None
    q, T = d.get("eligibility"), d.get("tasks")
    if not isinstance(q, dict) or any(q.get(k) not in ("yes", "no") for k in ("student", "searched", "will", "team")): return None
    if not isinstance(T, list) or len(T) != 6: return None
    tasks = []
    for i, t in enumerate(T):
        if not isinstance(t, dict) or t.get("id") != f"T{i}" or not isinstance(t.get("said_done"), bool): return None
        if not num(t.get("seconds")) or not 0 <= t["seconds"] < 86400 or t.get("ease") not in range(1, 8) or isinstance(t["ease"], bool): return None
        tasks.append({"id": t["id"], "said_done": t["said_done"], "seconds": t["seconds"], "ease": int(t["ease"]), "answer": txt(t.get("answer")), "reloaded": t.get("reloaded") is True})
    sub = lambda k, ks: {x: txt((d.get(k) if isinstance(d.get(k), dict) else {}).get(x)) for x in ks}
    ev = d.get("events") if isinstance(d.get("events"), list) else []
    return {"code": "P99" if d.get("code") == "P99" else "AUTO", "consent": True, "sid": txt(d.get("sid"), 24), "eligibility": {k: q[k] for k in ("student", "searched", "will", "team")},
            "profile": sub("profile", ("university", "living", "usual_method")), "lang": txt(d.get("lang"), 2), "started": txt(d.get("started"), 40), "ended": txt(d.get("ended"), 40), "app": txt(d.get("app"), 30),
            "tasks": tasks, "final": sub("final", ("f1", "f2", "f3", "f4", "f5")),
            "events": [{"t": txt(x.get("t"), 40), "task": txt(x.get("task"), 4), "e": txt(x.get("e"), 30), "d": json.dumps(x.get("d"), ensure_ascii=False)[:200]} for x in ev[:800] if isinstance(x, dict)]}

class S(ThreadingHTTPServer):
    request_queue_size = 128          # the default of 5 drops phones that finish together
    daemon_threads = True

class H(BaseHTTPRequestHandler):
    timeout = 15
    def out(self, code, body=b"", kind="text/plain"):
        self.send_response(code); self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body))); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if self.path.split("?")[0] in ("/", "/index.html"):
            return self.out(200, (R / "mvp/index.html").read_bytes(), "text/html")
        local = self.client_address[0] == "127.0.0.1" and self.headers.get("Host", "").split(":")[0] in ("localhost", "127.0.0.1")
        if self.path == "/team" and local:
            sys.dont_write_bytecode = True; sys.path.insert(0, str(R / "tools"))
            import build
            try: _, body = build.results()
            except Exception as x: body = f"<p>Cannot read the sessions: {build.e(repr(x))}</p>"
            return self.out(200, ("<!doctype html><meta charset=utf-8><meta http-equiv=refresh content=15><title>Birge team</title><style>body{font:16px/1.5 Arial;max-width:1200px;margin:24px auto;padding:0 16px;color:#102a3c}table{border-collapse:collapse;width:100%;margin:8px 0 20px}th,td{border:1px solid #b9d0d0;padding:6px;text-align:left;vertical-align:top}.box{background:#fff3cc;padding:12px}</style><h1>Birge test sessions</h1>" + body).encode(), "text/html")
        self.out(404)
    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
            if not 0 < n <= 200_000: return self.out(413)
            d = json.loads(self.rfile.read(n))
            if self.path == "/event":
                if d.get("e") not in EVENTS or not re.fullmatch(r"[a-z0-9]{4,12}", str(d.get("sid"))): return self.out(400)
                with LOCK:
                    MET.mkdir(exist_ok=True)
                    with (MET / "events.jsonl").open("a") as f: f.write(json.dumps({"t": now(), "sid": d["sid"], "e": d["e"]}) + "\n")
                return self.out(204)
            if self.path == "/session":
                d = clean(d)
                if d is None: return self.out(400)
                with LOCK:
                    if d.get("code") == "P99":
                        DRY.mkdir(exist_ok=True); f = DRY / f"P99-{datetime.now():%H%M%S}.json"
                    else:
                        EXP.mkdir(parents=True, exist_ok=True); i = 1
                        for o in EXP.glob("P*.json"):      # a retried upload is stored once
                            if d["sid"] and json.loads(o.read_text()).get("sid") == d["sid"]: return self.out(200, b"ok")
                        if sum(1 for _ in EXP.glob("P*.json")) >= 98: return self.out(507)
                        while (EXP / f"P{i}.json").exists(): i += 1
                        d["code"] = f"P{i}"; f = EXP / f"P{i}.json"
                    d["received"] = now()
                    with f.open("x") as h: json.dump(d, h, ensure_ascii=False, indent=1)
                print("saved", f.name, flush=True)
                return self.out(200, b"ok")
        except (ValueError, AttributeError, TypeError):
            return self.out(400)
        self.out(404)
    def log_message(self, *a): pass

def ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: s.connect(("192.0.2.1", 9)); return s.getsockname()[0]   # no packet is sent
    except OSError: return "127.0.0.1"
    finally: s.close()

if __name__ == "__main__":
    print(f"Test link:      http://{ip()}:{PORT}/#test\nRehearsal link: http://{ip()}:{PORT}/#rehearsal\nOrdinary MVP:   http://{ip()}:{PORT}/\nLive results (this Mac only): http://localhost:{PORT}/team\nCtrl+C stops.", flush=True)
    try: S(("0.0.0.0", PORT), H).serve_forever()
    except KeyboardInterrupt: pass
