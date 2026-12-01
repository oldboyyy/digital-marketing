"""Run: .venv/bin/python Project2/tools/tests/test_birge.py
Works on a temporary copy, so nothing is written to testing/exports."""
import json, shutil, subprocess, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True
SRC = Path(__file__).resolve().parents[2]
TMP = Path(tempfile.mkdtemp()) / "p2"
shutil.copytree(SRC, TMP); shutil.rmtree(TMP / "testing/exports", ignore_errors=True); (TMP / "testing/exports").mkdir()
(TMP / "testing/review.csv").write_text("code,task,correct,note\n")
sys.path.insert(0, str(TMP / "tools"))
import build as b
PORT = 8495

def rec(**k):
    d = dict(consent=True, code="AUTO", eligibility=dict(student="yes", searched="yes", will="no", team="no"), profile={}, final={},
             tasks=[dict(id=f"T{i}", said_done=True, seconds=5, answer=["", "A, C, E", "100 000", "B, коммуналка", "80 000, нет коммуналки", ""][i], ease=4) for i in range(6)])
    d.update(k); return d

def call(path, data=None, host=None):
    q = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=data if data is None or isinstance(data, bytes) else json.dumps(data).encode(), headers={"Host": host} if host else {})
    try:
        with urllib.request.urlopen(q, timeout=10) as r: return r.status
    except urllib.error.HTTPError as e: return e.code

class Key(unittest.TestCase):
    def test_key(self):
        R = "review"
        for k, a, w in [("T1", "A, C, E", True), ("T1", "А С Е", True), ("T1", "ACE", True), ("T1", "A, B, C, E", False), ("T1", "комнаты A, C и E", True), ("T1", "не подходит A, C, E", R),
                        ("T2", "100 000 ₸", True), ("T2", "100 тыс", True), ("T2", "60000", False), ("T2", "от 100 000", R),
                        ("T3", "комната В, коммуналка", True), ("T3", "B, не указана коммуналка", True), ("T3", "B deposit", False), ("T3", "B, G, коммуналка", R), ("T3", "не B, коммуналка", R),
                        ("T4", "80 000, нет коммуналки", True), ("T4", "80000", False), ("T4", "80 000 вместе с коммуналкой", R), ("T4", "80 000, коммуналка не нужна", R), ("T4", "80 мың, коммуналдық белгісіз", True), ("T4", "80000, missing utilities", True)]:
            with self.subTest(task=k, answer=a): self.assertEqual(b.correct(k, a), w)

class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = subprocess.Popen([sys.executable, "-I", str(TMP / "tools/serve.py"), str(PORT)], stdout=subprocess.DEVNULL)
        for _ in range(50):
            try: call("/"); break
            except OSError: time.sleep(.1)
    @classmethod
    def tearDownClass(cls): cls.p.terminate(); cls.p.wait()
    def setUp(self):
        for f in (TMP / "testing/exports").glob("*"): f.unlink()
    def files(self): return list((TMP / "testing/exports").glob("P*.json"))
    def test_30_parallel(self):
        R = []; T = [threading.Thread(target=lambda i=i: R.append(call("/session", rec(sid=f"s{i}")))) for i in range(30)]
        [t.start() for t in T]; [t.join() for t in T]
        self.assertEqual((R, len(self.files())), ([200] * 30, 30))
    def test_retry_is_stored_once(self):
        for _ in range(3): call("/session", rec(sid="same"))
        self.assertEqual(len(self.files()), 1)
    def test_bad_input_refused(self):
        t = rec()["tasks"]
        bad = [b"notjson", {}, [1], rec(consent=False), rec(tasks=["a"] * 6), rec(tasks=t[:5]), rec(eligibility={"student": "yes"})] + [rec(tasks=[dict(x, **c) for x in t]) for c in ({"ease": "<script>"}, {"ease": 9}, {"ease": True}, {"seconds": "z"}, {"seconds": -1}, {"said_done": "yes"})]
        self.assertEqual([call("/session", d) for d in bad], [400] * len(bad)); self.assertEqual(self.files(), [])
    def test_only_the_page_is_served(self):
        self.assertEqual([call(p) for p in ("/", "/tools/serve.py", "/testing/exports/P1.json", "/../tools/serve.py")], [200, 404, 404, 404])
    def test_team_page_is_local(self):
        self.assertEqual(call("/team"), 200); self.assertEqual(call("/team", host="evil.example"), 404)
    def test_report(self):
        for i in range(5): call("/session", rec(sid=f"r{i}", final={"f1": "<b>hi"}))
        call("/session", rec(sid="no", eligibility=dict(student="no", searched="yes", will="yes", team="no")))
        (TMP / "testing/exports/P50.json").write_text('{"tasks": ["a"]}'); (TMP / "testing/exports/P51.json").write_text("broken")
        S, h = b.results()
        self.assertEqual(len(S), 5); self.assertEqual(len(b.load.dropped), 3)
        for x in ("5 of 5", "is met", "&lt;b&gt;hi"): self.assertIn(x, h)

class Empty(unittest.TestCase):
    def test_nothing_is_invented(self):
        for f in (TMP / "testing/exports").glob("*"): f.unlink()
        S, h = b.results(); self.assertEqual(S, []); self.assertIn("Not yet collected", h)

if __name__ == "__main__": unittest.main()
