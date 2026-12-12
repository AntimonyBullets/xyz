#!/usr/bin/env python3
"""Fresher job watcher: polls public ATS APIs (Greenhouse/Lever/Ashby),
filters for dev roles, tracks first-seen time, writes docs/index.html."""
import csv, json, re, time, html, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# ---- EDIT ME: slugs are the name in the company's careers URL ----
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
COMPANY_CSV = Path("india_fresher_tech_companies_700.csv")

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
    for off in range(0, 60, 20):
        d = post(f"{base}/wday/cxs/{t}/{site}/jobs",
                 {"appliedFacets": {}, "limit": 20, "offset": off, "searchText": "engineer"})
        for j in d.get("jobPostings", []):
            details = " ".join(str(value) for value in (j.get("bulletFields", []) or []))
            yield j["title"], f"{base}/{site}{j['externalPath']}", j.get("locationsText", ""), details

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

def load_company_directory(path=COMPANY_CSV):
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))

def write_company_directory():
    companies = load_company_directory()
    (OUT / "companies.json").write_text(
        json.dumps(companies, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return len(companies)

def fetch(task):
    fn, slug = task
    try:
        return slug, [(t, u, l, d) for t, u, l, d in fn(slug)], None
    except Exception as e:
        return slug, [], str(e)[:60]

def main():
    old = json.loads(STATE.read_text()) if STATE.exists() else {}
    now = int(time.time())
    tasks = [(gh, s) for s in GREENHOUSE] + [(lv, s) for s in LEVER] + [(ab, s) for s in ASHBY] \
        + [(wk, s) for s in WORKABLE] + [(wd, s) for s in WORKDAY]
    with ThreadPoolExecutor(12) as ex:
        results = list(ex.map(fetch, tasks))
    jobs, dead = {}, []
    for slug, items, err in results:
        if err: dead.append(f"{slug} ({err})"); continue
        for title, url, loc, description in items:
            if not is_software_dev(title): continue
            if LOCATIONS and not any(k in loc.lower() for k in LOCATIONS): continue
            if re.search(r"\b(us|usa|united states|canada|uk|europe|emea|latam)\b", loc, re.I) and "india" not in loc.lower(): continue
            jobs[url] = {"company": slug.split("|")[0], "title": title, "url": url, "loc": loc,
                         "first_seen": old.get(url, {}).get("first_seen", now),
                         "fresher": is_fresher_likely(title, description), "dev": True}
    STATE.write_text(json.dumps(jobs))
    company_count = write_company_directory()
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
summary{{cursor:pointer;font-weight:600;margin:18px 0 8px}}#company-results{{max-height:60vh;overflow:auto}}
</style>
<h2>Fresher dev jobs ({len(rows)})</h2>
<small>Updated {time.strftime("%d %b %Y %H:%M", time.gmtime(now + 19800))} IST &middot; {len(tasks) - len(dead)} companies checked</small>
<details id=company-directory><summary>Browse {company_count} additional tech-company candidates (loaded on demand)</summary>
<small>Candidate list only; current openings and fresher eligibility are not verified.</small>
<input id=cq placeholder="Search company, roles, category, or keywords..." oninput="filterCompanies()">
<div id=company-status></div><div id=company-results></div></details>
<input id=q placeholder="Filter: company, title, location..." oninput="f()">
<label><input type=checkbox id=dv onchange="f()" style="width:auto" checked> software dev only</label> &nbsp;
<label><input type=checkbox id=fr onchange="f()" style="width:auto"> fresher-likely only</label>
<table id=t>{tr}</table>
<script>
var companies=null;
document.getElementById('company-directory').addEventListener('toggle',function(){{
 if(this.open&&companies===null){{document.getElementById('company-status').textContent='Loading company list...';
 fetch('companies.json').then(function(r){{if(!r.ok)throw Error('HTTP '+r.status);return r.json()}})
 .then(function(data){{companies=data;filterCompanies()}})
 .catch(function(e){{document.getElementById('company-status').textContent='Could not load company list: '+e.message}})}}
}});
function filterCompanies(){{
 if(!companies)return;
 var q=document.getElementById('cq').value.toLowerCase(),matches=companies.filter(function(c){{
  return Object.keys(c).some(function(k){{return String(c[k]).toLowerCase().includes(q)}});
 }});
 var results=document.getElementById('company-results'),table=document.createElement('table');
 var body=document.createElement('tbody');table.appendChild(body);
 matches.slice(0,100).forEach(function(c){{
  var row=document.createElement('tr');
  [c.Company_Name,c.Category,c.Target_Roles,c.Fresher_Hiring_Status,c.India_Locations,
   c.Suggested_Search_Keywords,c.Source_Note].forEach(function(value){{
   var cell=document.createElement('td');cell.textContent=value||'';row.appendChild(cell);
  }});
  var linkCell=document.createElement('td'),link=document.createElement('a');
  var careersUrl=String(c.Careers_Search_Link||'');
  if(/^https?:\\/\\//i.test(careersUrl)){{
   link.href=careersUrl;link.textContent='Search careers';link.target='_blank';
   link.rel='noopener noreferrer';linkCell.appendChild(link);
  }}
  row.appendChild(linkCell);body.appendChild(row);
 }});
 results.replaceChildren(table);
 document.getElementById('company-status').textContent='Showing '+Math.min(matches.length,100)+' of '+matches.length+' matches'+(matches.length>100?' (search to narrow results).':'');
}}
function f(){{var q=document.getElementById('q').value.toLowerCase(),o=document.getElementById('fr').checked,d=document.getElementById('dv').checked;
for(var r of document.querySelectorAll('#t tr'))r.style.display=(r.textContent.toLowerCase().includes(q)&&(!o||r.dataset.fresher=='1')&&(!d||r.dataset.dev=='1'))?'':'none'}}f()
</script>"""
    (OUT / "index.html").write_text(page)
    print(f"{len(rows)} jobs; {len(tasks)-len(dead)} sources OK, {len(dead)} failed; "
          f"{company_count} company candidates exported (normal: slugs are tried on several boards)")

if __name__ == "__main__":
    main()