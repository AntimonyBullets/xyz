#!/usr/bin/env python3
"""Fresher job watcher: polls public ATS APIs (Greenhouse/Lever/Ashby),
filters for dev roles, tracks first-seen time, writes docs/index.html."""
import json, re, time, html, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# ---- EDIT ME: slugs are the name in the company's careers URL ----
# boards.greenhouse.io/<slug> | jobs.lever.co/<slug> | jobs.ashbyhq.com/<slug>
GREENHOUSE = ["stripe", "airbnb", "databricks", "cloudflare", "datadog", "figma",
    "discord", "coinbase", "robinhood", "twilio", "okta", "elastic", "gitlab",
    "mongodb", "pinterest", "reddit", "lyft", "instacart", "dropbox", "asana",
    "phonepe", "groww", "razorpaysoftwareprivatelimited", "postman", "sprinklr",
    "toast", "brex", "vercel", "samsara", "airtable", "squarespace", "duolingo"]
LEVER = ["cred", "meesho", "upgrad", "paytm", "spotify", "palantir", "zeta", "mindtickle"]
ASHBY = ["ramp", "notion", "linear", "openai", "supabase", "deel", "retool", "zapier"]

# India-only filter: set to [] to see all locations
LOCATIONS = ["india", "bengaluru", "bangalore", "hyderabad", "pune", "mumbai", "delhi",
             "gurgaon", "gurugram", "noida", "chennai", "jaipur", "remote"]
ROLE = re.compile(r"software|developer|full[- ]?stack|back[- ]?end|web|sde|swe|"
                  r"engineer|programmer|intern|graduate|trainee", re.I)
SKIP = re.compile(r"senior|sr\.?\b|staff|principal|lead|manager|director|head|architect|"
                  r"vp\b|sales|support|data scientist|hardware|mechanical|"
                  r"\bii\b|\biii\b|\biv\b|\b[2-9]\b", re.I)
FRESHER = re.compile(r"intern|graduate|new grad|entry|junior|jr\.?|trainee|associate|"
                     r"\bsde[- ]?(1|i)\b|engineer[- ]?(1|i)\b|campus|early career|fresher", re.I)
HOURS_NEW = 48
OUT = Path("docs"); OUT.mkdir(exist_ok=True)
STATE = OUT / "jobs.json"

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "job-watcher/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def gh(s):
    for j in get(f"https://boards-api.greenhouse.io/v1/boards/{s}/jobs")["jobs"]:
        yield j["title"], j["absolute_url"], (j.get("location") or {}).get("name", "")
def lv(s):
    for j in get(f"https://api.lever.co/v0/postings/{s}?mode=json"):
        yield j["text"], j["hostedUrl"], (j.get("categories") or {}).get("location", "")
def ab(s):
    for j in get(f"https://api.ashbyhq.com/posting-api/job-board/{s}")["jobs"]:
        yield j["title"], j["jobUrl"], j.get("location", "")

def fetch(task):
    fn, slug = task
    try:
        return slug, [(t, u, l) for t, u, l in fn(slug)], None
    except Exception as e:
        return slug, [], str(e)[:60]

def main():
    old = json.loads(STATE.read_text()) if STATE.exists() else {}
    now = int(time.time())
    tasks = [(gh, s) for s in GREENHOUSE] + [(lv, s) for s in LEVER] + [(ab, s) for s in ASHBY]
    with ThreadPoolExecutor(12) as ex:
        results = list(ex.map(fetch, tasks))
    jobs, dead = {}, []
    for slug, items, err in results:
        if err: dead.append(f"{slug} ({err})"); continue
        for title, url, loc in items:
            if not ROLE.search(title) or SKIP.search(title): continue
            if LOCATIONS and not any(k in loc.lower() for k in LOCATIONS): continue
            jobs[url] = {"company": slug, "title": title, "url": url, "loc": loc,
                         "first_seen": old.get(url, {}).get("first_seen", now),
                         "fresher": bool(FRESHER.search(title))}
    STATE.write_text(json.dumps(jobs))
    rows = sorted(jobs.values(), key=lambda j: -j["first_seen"])
    tr = ""
    for j in rows:
        age = (now - j["first_seen"]) / 3600
        new = '<b class="n">NEW</b>' if age < HOURS_NEW else ""
        fr = '<b class="f">fresher-likely</b>' if j["fresher"] else ""
        when = time.strftime("%d %b %H:%M", time.gmtime(j["first_seen"] + 19800))
        tr += (f'<tr class="{"hot" if new else ""}"><td>{new}</td><td>{html.escape(j["company"])}</td>'
               f'<td><a href="{html.escape(j["url"])}" target="_blank">{html.escape(j["title"])}</a> {fr}</td>'
               f'<td>{html.escape(j["loc"])}</td><td>{when} IST</td></tr>')
    page = f"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Fresher Jobs</title><style>
body{{font:14px system-ui;max-width:1100px;margin:20px auto;padding:0 12px}}
table{{border-collapse:collapse;width:100%}}td{{padding:6px;border-bottom:1px solid #8884}}
.hot{{background:#2a9d4f22}}.n{{background:#2a9d4f;color:#fff;padding:1px 5px;border-radius:4px}}
.f{{background:#e9a50033;padding:1px 5px;border-radius:4px;font-weight:500}}
input{{padding:8px;width:100%;box-sizing:border-box;margin:8px 0}}a{{color:inherit}}</style>
<h2>Fresher dev jobs ({len(rows)})</h2>
<small>Updated {time.strftime("%d %b %Y %H:%M", time.gmtime(now + 19800))} IST &middot; {len(tasks) - len(dead)} companies checked</small>
<input id=q placeholder="Filter: company, title, location..." oninput="f()">
<label><input type=checkbox id=fr onchange="f()" style="width:auto"> fresher-likely only</label>
<table id=t>{tr}</table>
<script>function f(){{var q=document.getElementById('q').value.toLowerCase(),o=document.getElementById('fr').checked;
for(var r of document.querySelectorAll('#t tr'))r.style.display=(r.textContent.toLowerCase().includes(q)&&(!o||r.textContent.includes('fresher-likely')))?'':'none'}}</script>"""
    (OUT / "index.html").write_text(page)
    print(f"{len(rows)} jobs; {len(dead)} slugs failed: {', '.join(dead)}")

if __name__ == "__main__":
    main()
