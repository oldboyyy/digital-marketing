"""Read real test sessions (testing/exports/P*.json) and build report/Birge_Project2_Report.pdf.
Run from anywhere:  .venv/bin/python Project2/tools/build.py
Nothing is invented: with no sessions, the results section says so."""
import csv, html, json, re, statistics as st, subprocess, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
e = html.escape

def norm(s):
    return s.upper().translate(str.maketrans("АВСЕ", "ABCE"))

NEG = re.compile(r"(?<!\w)(не|кроме|except|not|емес)(?!\w)")

def letters(a):
    return set(re.findall(r"(?<![^\W\d_])[A-G](?![^\W\d_])", norm(a)))

def correct(task, a):
    """True, False, or "review" when wording is unclear. A person settles reviews."""
    low, d = a.lower(), re.sub(r"\D", "", a)
    util = re.search(r"коммун|util", low)
    if task == "T1":
        ok = letters(a) == set("ACE") or norm(a).strip() in ("ACE", "AEC", "CAE", "CEA", "EAC", "ECA")
        return "review" if ok and NEG.search(low) else ok
    if task == "T2":
        ok = d == "100000" or bool(re.fullmatch(r"100", d) and re.search(r"тыс|мың|к\b|k\b", low))
        return "review" if ok and re.search(r"(?<!\w)(от|from|бастап|не|not)(?!\w)", low) else ok
    if task == "T3":
        L = letters(a)
        if "B" not in L or not util: return False
        return "review" if L != {"B"} or NEG.search(low.replace("не подтвержд", "").replace("не указ", "").replace("not confirmed", "")) else True
    if task == "T4":                  # "80,000 with utilities included" must not pass
        share = "80000" in d or re.search(r"\b80\b", a)
        if not (share and util): return False
        gap = re.search(r"неизвест|не\s*(указ|хват|напис|сказ|ясн)|нет|без|плюс|\+|missing|unknown|unclear|not (stated|given|confirmed|listed)|without|plus|no util|жоқ|белгісіз|көрсетілмеген|жетпейді|жетіспейді", low)
        return True if gap and not re.search(r"не нуж|not need", low) else "review"
    return None                       # T0 and T5 have no key

def valid(r):
    try:
        return all(isinstance(t["id"], str) and isinstance(t["said_done"], bool) and float(t["seconds"]) >= 0 and t["ease"] in range(1, 8) and isinstance(t["answer"], str) for t in r["tasks"]) and {t["id"] for t in r["tasks"]} == {f"T{i}" for i in range(6)}
    except (KeyError, TypeError, ValueError):
        return False

def eligible(r):
    q = r.get("eligibility") or {}
    return r.get("consent") is True and q.get("student") == "yes" and "yes" in (q.get("searched"), q.get("will")) and q.get("team") == "no"

def load():
    out, dropped = [], []
    for f in sorted((R / "testing/exports").glob("P*.json"), key=lambda f: int(re.sub(r"\D", "", f.stem) or 0)):
        try: r = json.loads(f.read_text())
        except ValueError: r = {}
        if not isinstance(r, dict): r = {}
        r["code"] = f.stem
        if f.stem == "P99":           # rehearsal
            continue
        (out if valid(r) and eligible(r) else dropped).append(r)
    load.dropped = dropped
    return out

def rows(name):
    f = R / "testing" / name
    return [r for r in csv.DictReader(f.read_text(encoding="utf-8-sig").splitlines()) if any((v or "").strip() for v in r.values())] if f.exists() else []

def table(head, body):
    return "<table><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in body) + "</table>"

def results():
    S = load()
    if not S:
        note = ("<p>Excluded records: " + e(", ".join(r["code"] for r in load.dropped)) + ".</p>") if load.dropped else ""
        return S, "<p class=box><b>Not yet collected.</b> No test session has been recorded. This section fills in from the session files after the team tests the MVP with at least five students. No result, quotation or rating is reported before that.</p>" + note
    n, out = len(S), ""
    if n < 5:
        out += f"<p class=box><b>Incomplete.</b> {n} of the required 5 sessions recorded. Results below are interim.</p>"
    if load.dropped:
        out += "<p>Excluded (not eligible, no consent or a damaged record): " + e(", ".join(r["code"] for r in load.dropped)) + ". Their records are kept but not analysed.</p>"
    yn = lambda r, k: e(r["eligibility"].get(k, "-"))
    pf = lambda r, k: e((r.get("profile") or {}).get(k) or "not given")
    out += "<h3>Who the testers were</h3><p>Self-reported. Every tester below is a student outside the team who searched in the last 12 months or will search in the next 12.</p>" + table(["Code", "University", "Searched", "Will search", "Living now", "Usual method"],
        [[r["code"], pf(r, "university"), yn(r, "searched"), yn(r, "will"), pf(r, "living"), pf(r, "usual_method")] for r in S])
    rev = {(x["code"].strip().upper(), x["task"].strip().upper()): x["correct"].strip().lower() for x in rows("review.csv") if x.get("code") and x.get("task")}
    body, gate, pend = [], 0, []
    for r in S:
        t = {x["id"]: x for x in r["tasks"]}
        c = {}
        for k in ("T1", "T2", "T3", "T4"):
            if k not in t: continue
            v = rev.get((r["code"], k))
            if v in ("yes", "no"): c[k] = (v == "yes", "team")
            else:
                a = correct(k, t[k]["answer"]) if t[k]["said_done"] else False
                if a == "review": pend.append(f"{r['code']} {k}")
                c[k] = (a is True, "pending" if a == "review" else "auto")
        gate += c.get("T1", (0,))[0] and c.get("T2", (0,))[0]
        body.append([r["code"]] + [f"{'pending' if c[k][1] == 'pending' else 'yes' if c[k][0] else 'no'} ({c[k][1]}), {t[k]['seconds']:.0f}{'†' if t[k].get('reloaded') else ''} s, ease {t[k].get('ease', '-')}" if k in t else "-" for k in ("T1", "T2", "T3", "T4")])
    out += "<h3>Task results</h3><p>Correct or not and who scored it (auto key or team review), time, and ease from 1 (very hard) to 7 (very easy). The key is in Appendix A. † The page was reloaded, so the time is too short.</p>" + table(["Code", "T1 feasible rooms", "T2 move-in cash", "T3 missing cost", "T4 check an ad"], body)
    if pend:
        out += f"<p class=box><b>Team review needed:</b> {e(', '.join(pend))}. Add a line to testing/review.csv.</p>"
    out += "<h3>Recorded answers</h3>" + table(["Code", "T0", "T1", "T2", "T3", "T4", "T5"], [[r["code"]] + [e({x["id"]: x for x in r["tasks"]}.get(f"T{i}", {}).get("answer") or "-") for i in range(6)] for r in S])
    med = []
    for k in ("T0", "T1", "T2", "T3", "T4", "T5"):
        x = [t for r in S for t in r["tasks"] if t["id"] == k]
        if x:
            med.append([k, len(x), sum(t["said_done"] for t in x), f"{st.median(t['seconds'] for t in x):.0f} s", st.median(t["ease"] for t in x)])
    out += table(["Task", "n", "Reported done", "Median time", "Median ease"], med)
    need = 4 / 5 * n
    out += f"<p><b>Learning gate from Project 1</b> (at least 4 of 5 identify feasible options and explain full costs, scored here as T1 and T2 both correct): {gate} of {n}. The gate is {'met' if gate >= need and n >= 5 else 'not met'}. T0 uses a different catalogue, so its time is context and not a speed comparison.</p>"
    (R / "report/slide7.txt").write_text(f"Students tested: {n}\nRooms and move-in cash both correct (T1+T2): {gate} of {n}\nNoticed the missing cost (T3): {sum(b[3].startswith('yes') for b in body)} of {n}\nChecked an outside ad (T4): {sum(b[4].startswith('yes') for b in body)} of {n}\nAwaiting team review: {', '.join(pend) or 'none'}\nMain problem and change: take from testing/changes.csv\n")
    out += "<h3>What testers said</h3>" + table(["Code", "Most useful", "Problem", "Would change", "Meaning of “Listing checked”", "Against usual method"], [[r["code"]] + [e(r.get("final", {}).get(f"f{i}") or "no answer") for i in range(1, 6)] for r in S])
    ch = rows("changes.csv")
    out += "<h3>Problems and changes</h3>" + (table(["Finding", "Seen by", "Severity", "Change", "Status"], [[e(r.get(k) or "") for k in ("finding", "seen_by", "severity", "change", "status")] for r in ch]) if ch else "<p class=box>The team has not yet coded the findings in <i>testing/changes.csv</i>.</p>")
    pics = sorted(p for p in (R / "testing/evidence").glob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg")) if (R / "testing/evidence").exists() else []
    if pics:
        out += "<h3>Evidence</h3><div class=pics>" + "".join(f"<figure><img src='file://{p}'><figcaption>{e(p.stem)}</figcaption></figure>" for p in pics) + "</div>"
    return S, out

if __name__ == "__main__":
    S, res = results()
    pv = rows("provider_interviews.csv")
    ptxt = f"<p><b>Provider interviews: {len(pv)} of 5.</b> " + (f"Said they would pay: {sum(x['would_pay_1000'].lower() == 'yes' for x in pv)} at 1,000, {sum(x['would_pay_1500'].lower() == 'yes' for x in pv)} at 1,500 and {sum(x['would_pay_2500'].lower() == 'yes' for x in pv)} at 2,500 KZT. Stated answers are not payments.</p>" if pv else "None has been held yet, so the price stays a hypothesis.</p>")
    src = (R / "report/report.html").read_text().replace("{{PROVIDERS}}", ptxt).replace("{{RESULTS}}", res).replace("{{STATUS}}", f"{len(S)} of 5 required test sessions recorded" if len(S) < 5 else f"{len(S)} test sessions recorded")
    b = R / "report/_built.html"; b.write_text(src)
    pdf = R / "report/Birge_Project2_Report.pdf"
    subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files", "--virtual-time-budget=8000", f"--print-to-pdf={pdf}", f"file://{b}"], check=True, capture_output=True)
    b.unlink()
    print(f"{len(S)} sessions -> {pdf}")
