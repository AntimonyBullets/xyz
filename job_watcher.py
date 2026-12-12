#!/usr/bin/env python3
"""Fresher job watcher: polls public ATS APIs (Greenhouse/Lever/Ashby/Workable/Workday),
filters for dev roles, tracks first-seen time, writes docs/index.html."""
import csv, json, re, time, html, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# ---- Built-in job boards; mapped_companies_only.csv adds more boards ----
# boards.greenhouse.io/<slug> | jobs.lever.co/<slug> | jobs.ashbyhq.com/<slug>
GREENHOUSE = """
stripe airbnb databricks cloudflare datadog figma discord coinbase robinhood twilio okta elastic gitlab mongodb pinterest reddit lyft instacart dropbox asana toast brex vercel samsara airtable squarespace duolingo anthropic scaleai doordash affirm chime gusto webflow hubspot zendesk mixpanel amplitude newrelic pagerduty fivetran dbtlabs hashicorp confluent cockroachlabs singlestore grammarly carta lattice benchling flexport opendoor peloton etsy sofi marqeta billcom nerdwallet thumbtack bumble roblox riotgames epicgames unity3d glassdoor sumologic appian mercury gemini chainalysis ripple consensys alchemy anchorage fireblocks intercom gong monday snyk sentry launchdarkly postman browserstack phonepe groww razorpaysoftwareprivatelimited sprinklr innovaccer chargebee clevertap whatfix hasura vedantu cars24 urbancompany lenskart pinelabs slice navi jupiter fampay khatabook zetwerk dream11 coursera khanacademy mozilla algolia contentful miro monzo adyen checkoutcom deliveroo lucid smartsheet zoominfo yext sendbird stitchfix wayfair warbyparker quora scribd medium patreon substack wpengine digitalocean fastly netlify circleci harness sonarsource tailscale verkada anduril aurora nuro appliedintuition cohesity nutanix purestorage netskope zscaler sentinelone rubrik snowflake cloudera druva icertis freshworks zoho yellowai gupshup moengage netcore capillary mindtree mpl winzo vahan ather rapido ola uber lime bird navan expensify ramp gocardless wise truelayer plaid payoneer paysafe checkout rapyd stytch auth0 workos
""".split()
LEVER = """
cred meesho upgrad paytm spotify palantir zeta mindtickle plaid wealthfront outreach jumpcloud highspot whoop anyscale binance eventbrite veeva sumup clari medallia benchsci bitly shieldai wizeline gopuff tala dunzo rapido ofbusiness zepto unacademy pw lendingkart mpl winzo sharechat magicpin cleartax razorpay zomato shadowfax nykaa bharatpe simpl mobikwik jar cars24 spinny licious delhivery ixigo cashfree setu perfios yubi leadsquared darwinbox keka zluri sirion pocketfm kuku fynd uniphore observeai exotel haptik skit sarvam krutrim lightspeed rover kraken123 pagerduty nextdoor khoros zoox imc optiver janestreet tower-research jumptrading hudsonrivertrading drw akunacapital graviton qubit-research
""".split()
ASHBY = """
ramp notion linear openai supabase deel retool zapier cohere perplexity mercury rippling vanta drata clay replit posthog sourcegraph modal harvey ashby airbyte hightouch census sierra decagon anysphere elevenlabs lovable n8n resend clerk convex neon watershed attio descript runway suno together fireworks baseten langchain llamaindex pinecone weaviate chroma qdrant cerebras groq lambda crusoe render railway fly planetscale turso upstash axiom honeycomb incident rootly raycast thebrowsercompany superhuman front pitch coda airplane hex metabase lightdash stainless inngest mintlify cursor windsurf cognition abridge ironclad lattice figure physicalintelligence skydio saronic hadrian valar
""".split()


INDIA = """inmobi glance pubmatic hackerrank hackerearth coinswitch coindcx upstox smallcase kuvera indmoney juspay payu m2p signzy idfy digio hyperverge leadsquared darwinbox lambdatest testsigma appsmith highlevel curefit healthifyme practo pharmeasy cardekho redbus ixigo makemytrip oyo treebo simplilearn scaler masai newtonschool testbook eruditus greatlearning pratilipi dailyhunt inshorts games24x7 probo zomato swiggy blinkit bigbasket myntra ajio firstcry boat purplle acko turtlemint zolve kreditbee moneyview stashfin fibe tekion thoughtspot sigmoid fractal tredence latentview tigeranalytics gramener mfine eka cure ofbusiness udaan zetwerk infra-market jumbotail agrostar dehaat ninjacart bijnis vyapar khatabook okcredit pazcare plum onecard scapia uni jupiter niyo open bankopen cashfree instamojo easebuzz zaggle perfios karza bureau finbox lendingkart capitalfloat indifi flexiloans neogrowth lentra nucleus finacle intain sarvam krutrim gnani uniphore yellowai haptik skit observeai exotel knowlarity ozonetel kaleyra route-mobile gupshup netcore moengage webengage clevertap mapmyindia ola krutrim olaelectric yulu bounce vogo zoomcar spinny carwale droom cleartrip yatra easemytrip zostel thrillophilia byjus vedantu physicswallah unacademy adda247 toppr codingninjas geeksforgeeks interviewbit pwskills sharechat moj kukufm pocketfm koo jiosaavn gaana wynk zee5 sonyliv mxplayer hotstar mpl dream11 winzo pokerbaazi rooter nazara sportskeeda fancode cricbuzz espncricinfo""".split()
GREENHOUSE = list(dict.fromkeys(GREENHOUSE + INDIA))
LEVER = list(dict.fromkeys(LEVER + INDIA))
ASHBY = list(dict.fromkeys(ASHBY + INDIA))
WORKABLE = list(dict.fromkeys(INDIA))
# Workday format: tenant|wdN|site  (from the careers URL: <tenant>.<wdN>.myworkdayjobs.com/<site>)
WORKDAY = """adobe|wd5|external_experienced walmart|wd5|WalmartExternal salesforce|wd12|External_Career_Site nvidia|wd5|NVIDIAExternalCareerSite mastercard|wd1|CorporateCareers dell|wd1|External workday|wd5|Workday paypal|wd1|jobs autodesk|wd1|Ext broadcom|wd1|External_Career qualcomm|wd12|External wf|wd1|WellsFargoJobs target|wd5|targetcareers capitalone|wd12|Capital_One thomsonreuters|wd5|External_Career_Site cadence|wd1|External_Careers micron|wd1|External lamresearch|wd1|LAMCareers kla|wd1|Search ebay|wd5|apply motorolasolutions|wd5|Careers synopsys|wd1|Synopsys amd|wd1|AMD""".split()

# India-only filter: set to [] to see all locations
LOCATIONS = ["india", "bengaluru", "bangalore", "hyderabad", "pune", "mumbai", "delhi",
             "gurgaon", "gurugram", "noida", "chennai", "jaipur", "remote", "locations"]
TECH_ROLE = re.compile(
    r"\b(?:software|developer|full[- ]?stack|back[- ]?end|front[- ]?end|sde|swe|programmer|"
    r"devops|devsecops|sre|site reliability|platform|cloud|infrastructure|mlops|"
    r"data engineer|analytics engineer|graduate engineer trainee|associate engineer|engineering trainee|"
    r"technology analyst|technical analyst|systems engineer|systems administrator|security engineer|"
    r"information security|application security|appsec|qa engineer|quality engineer|database administrator|"
    r"computer vision|robotics software|fde|"
    r"data scientist|cybersecurity|cyber security|solutions engineer|application developer|mobile|android|ios|"
    r"python|java|node(?:\.js)?|react|golang|database|network|embedded software|firmware|"
    r"qa automation|test automation|quality assurance|web scraping|web scraper|"
    r"forward[- ]deployed)\b|"
    r"\b(?:ai|ml)(?:\s*/\s*(?:ai|ml))?\s+(?:engineer|developer|scientist|researcher|intern)\b|"
    r"\b(?:machine learning|artificial intelligence)\s+(?:engineer|developer|scientist|researcher|intern)\b|"
    r"\b(?:web|application)\s+(?:developer|programmer|engineer)\b",
    re.I,
)
SKIP = re.compile(r"senior|sr\.?\b|staff|principal|lead|manager|director|head|architect|vp\b|sales|support|"
                  r"recruit|talent|compliance|legal|counsel|finance|account|marketing|\bhr\b|people|"
                  r"investigat|customer|business analyst|business development|designer|content|hardware|mechanical|"
                  r"\bii\b|\biii\b|\biv\b|\b[2-9]\b", re.I)
FRESHER = re.compile(r"intern|graduate|new grad|entry[- ]level|junior|jr\.?|trainee|associate|"
                     r"\bsde[- ]?(1|i)\b|engineer[- ]?(1|i)\b|campus|early career|fresher|"
                     r"\b0\s*(?:-|to)\s*1\s*(?:years?|yrs?)\b", re.I)
DESCRIPTION_FRESHER = re.compile(r"intern|graduate|new grad|entry[- ]level|junior|trainee|"
                                 r"campus|early career|fresher|"
                                 r"\b0\s*(?:-|to)\s*1\s*(?:years?|yrs?)\b", re.I)
YEARS_BEFORE_EXPERIENCE = re.compile(
    r"\b(\d{1,2})\s*(?:\+|-\s*\d{1,2}|to\s+\d{1,2})?\s*(?:years?|yrs?)\b"
    r".{0,40}\bexperience\b", re.I)
EXPERIENCE_BEFORE_YEARS = re.compile(
    r"\bexperience\b.{0,40}?\b(\d{1,2})\s*(?:\+|-\s*\d{1,2}|to\s+\d{1,2})?"
    r"\s*(?:years?|yrs?)\b", re.I)
PREFERRED_EXPERIENCE = re.compile(r"preferred|preferably|nice to have|bonus|desirable", re.I)
HOURS_NEW = 48
OUT = Path("docs"); OUT.mkdir(exist_ok=True)
STATE = OUT / "jobs.json"
MAPPED_COMPANIES_CSV = Path("mapped_companies_only.csv")

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "job-watcher/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def gh(s):
    for j in get(f"https://boards-api.greenhouse.io/v1/boards/{s}/jobs?content=true")["jobs"]:
        yield j["title"], j["absolute_url"], (j.get("location") or {}).get("name", ""), j.get("content", "")
def lv(s):
    for j in get(f"https://api.lever.co/v0/postings/{s}?mode=json"):
        sections = " ".join(
            str(section.get(key, ""))
            for section in j.get("lists", [])
            for key in ("text", "content")
        )
        description = " ".join((j.get("descriptionPlain") or "", sections, j.get("additionalPlain") or ""))
        yield j["text"], j["hostedUrl"], (j.get("categories") or {}).get("location", ""), description
def ab(s):
    for j in get(f"https://api.ashbyhq.com/posting-api/job-board/{s}")["jobs"]:
        yield j["title"], j["jobUrl"], j.get("location", ""), j.get("descriptionPlain") or j.get("description", "")

def post(url, body):
    req = urllib.request.Request(url, json.dumps(body).encode(),
          {"User-Agent": "job-watcher/1.0", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)
def wk(s):
    for j in get(f"https://apply.workable.com/api/v1/widget/accounts/{s}")["jobs"]:
        yield j["title"], j["url"], ", ".join(x for x in (j.get("city"), j.get("country")) if x), j.get("description", "")
def wd(s):
    t, n, site = s.split("|")
    base = f"https://{t}.{n}.myworkdayjobs.com"
    queries = [("engineer", range(0, 60, 20)), ("developer", (0,)), ("software", (0,))]
    seen = set()
    for query, offsets in queries:
        for off in offsets:
            d = post(f"{base}/wday/cxs/{t}/{site}/jobs",
                     {"appliedFacets": {}, "limit": 20, "offset": off, "searchText": query})
            for j in d.get("jobPostings", []):
                url = f"{base}/{site}{j['externalPath']}"
                if url in seen:
                    continue
                seen.add(url)
                details = " ".join(str(value) for value in (j.get("bulletFields", []) or []))
                yield j["title"], url, j.get("locationsText", ""), details

ATS_FETCHERS = {
    "greenhouse": gh,
    "lever": lv,
    "ashby": ab,
    "workable": wk,
    "workday": wd,
}

def load_mapped_sources(path=MAPPED_COMPANIES_CSV):
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        required = {"Company_Name", "ATS_Platform", "Board_ID"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"{path} must contain columns: {', '.join(sorted(required))}")

        sources = []
        for line, row in enumerate(reader, start=2):
            company = (row.get("Company_Name") or "").strip()
            platform = (row.get("ATS_Platform") or "").strip().lower()
            board_id = (row.get("Board_ID") or "").strip()
            if not company or not platform or not board_id:
                raise ValueError(f"{path}:{line} has an empty company, platform, or board ID")
            fetcher = ATS_FETCHERS.get(platform)
            if fetcher is None:
                raise ValueError(f"{path}:{line} has unsupported ATS platform {platform!r}")
            if platform == "workday":
                parts = board_id.split("|")
                if (len(parts) != 3 or not re.fullmatch(r"[A-Za-z0-9-]+", parts[0])
                        or not re.fullmatch(r"wd\d+", parts[1])
                        or not re.fullmatch(r"[A-Za-z0-9_-]+", parts[2])):
                    raise ValueError(f"{path}:{line} has invalid Workday board ID {board_id!r}")
            elif not re.fullmatch(r"[A-Za-z0-9._-]+", board_id):
                raise ValueError(f"{path}:{line} has invalid {platform} board ID {board_id!r}")
            sources.append((fetcher, board_id, company))
    return sources

def build_tasks(mapped_path=MAPPED_COMPANIES_CSV):
    built_in = ([(gh, s) for s in GREENHOUSE] + [(lv, s) for s in LEVER]
                + [(ab, s) for s in ASHBY] + [(wk, s) for s in WORKABLE]
                + [(wd, s) for s in WORKDAY])
    tasks = {(fn, slug): [fn, slug, slug.split("|")[0]] for fn, slug in built_in}
    for fn, slug, company in load_mapped_sources(mapped_path):
        tasks[(fn, slug)] = [fn, slug, company]
    return [tuple(task) for task in tasks.values()]

def plain_text(value):
    value = html.unescape(re.sub(r"<[^>]*>", " ", str(value or "")))
    return re.sub(r"\s+", " ", value).strip()

def required_experience_years(description):
    text = plain_text(description)
    years = []
    for pattern in (YEARS_BEFORE_EXPERIENCE, EXPERIENCE_BEFORE_YEARS):
        for match in pattern.finditer(text):
            context = text[max(0, match.start() - 24):min(len(text), match.end() + 24)]
            if not PREFERRED_EXPERIENCE.search(context):
                years.append(int(match.group(1)))
    return max(years, default=0)

def is_software_dev(title):
    return bool(TECH_ROLE.search(title) and not SKIP.search(title))

def is_fresher_likely(title, description):
    text = plain_text(description)
    has_fresher_signal = bool(FRESHER.search(title) or DESCRIPTION_FRESHER.search(text))
    return required_experience_years(text) <= 1 and has_fresher_signal

def fetch(task):
    fn, slug, company = task
    try:
        return slug, company, [(t, u, l, d) for t, u, l, d in fn(slug)], None
    except Exception as e:
        return slug, company, [], str(e)[:60]

def main():
    old = json.loads(STATE.read_text()) if STATE.exists() else {}
    now = int(time.time())
    tasks = build_tasks()
    with ThreadPoolExecutor(12) as ex:
        results = list(ex.map(fetch, tasks))
    jobs, dead = {}, []
    for slug, company, items, err in results:
        if err: dead.append(f"{company} ({err})"); continue
        for title, url, loc, description in items:
            if not is_software_dev(title): continue
            if LOCATIONS and not any(k in loc.lower() for k in LOCATIONS): continue
            if re.search(r"\b(us|usa|united states|canada|uk|europe|emea|latam)\b", loc, re.I) and "india" not in loc.lower(): continue
            jobs[url] = {"company": company, "title": title, "url": url, "loc": loc,
                         "first_seen": old.get(url, {}).get("first_seen", now),
                         "fresher": is_fresher_likely(title, description), "dev": True}
    STATE.write_text(json.dumps(jobs))
    rows = sorted(jobs.values(), key=lambda j: -j["first_seen"])
    tr = ""
    for j in rows:
        age = (now - j["first_seen"]) / 3600
        new = '<b class="n">NEW</b>' if age < HOURS_NEW else ""
        fr = '<b class="f">fresher-likely</b>' if j["fresher"] else ""
        when = time.strftime("%d %b %H:%M", time.gmtime(j["first_seen"] + 19800))
        tr += (f'<tr class="{"hot" if new else ""}" data-dev="{int(j["dev"])}" data-fresher="{int(j["fresher"])}">'
               f'<td>{new}</td><td>{html.escape(j["company"])}</td>'
               f'<td><a href="{html.escape(j["url"])}" target="_blank">{html.escape(j["title"])}</a> {fr}</td>'
               f'<td>{html.escape(j["loc"])}</td><td>{when} IST</td></tr>')
    page = f"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Fresher Jobs</title><style>
body{{font:14px system-ui;max-width:1100px;margin:20px auto;padding:0 12px}}
table{{border-collapse:collapse;width:100%}}td{{padding:6px;border-bottom:1px solid #8884}}
.hot{{background:#2a9d4f22}}.n{{background:#2a9d4f;color:#fff;padding:1px 5px;border-radius:4px}}
.f{{background:#e9a50033;padding:1px 5px;border-radius:4px;font-weight:500}}
input{{padding:8px;width:100%;box-sizing:border-box;margin:8px 0}}a{{color:inherit}}
</style>
<h2>Fresher dev jobs ({len(rows)})</h2>
<small>Updated {time.strftime("%d %b %Y %H:%M", time.gmtime(now + 19800))} IST &middot; {len(tasks) - len(dead)} sources checked</small>
<input id=q placeholder="Filter: company, title, location..." oninput="f()">
<label><input type=checkbox id=dv onchange="f()" style="width:auto" checked> software dev only</label> &nbsp;
<label><input type=checkbox id=fr onchange="f()" style="width:auto"> fresher-likely only</label>
<table id=t>{tr}</table>
<script>function f(){{var q=document.getElementById('q').value.toLowerCase(),o=document.getElementById('fr').checked,d=document.getElementById('dv').checked;
for(var r of document.querySelectorAll('#t tr'))r.style.display=(r.textContent.toLowerCase().includes(q)&&(!o||r.dataset.fresher=='1')&&(!d||r.dataset.dev=='1'))?'':'none'}}f()
</script>"""
    (OUT / "index.html").write_text(page)
    print(f"{len(rows)} jobs; {len(tasks)-len(dead)} sources OK, {len(dead)} failed "
          "(normal: some board IDs are unavailable or have changed)")

if __name__ == "__main__":
    main()