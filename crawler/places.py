"""Step 1: list churches in every region from Overture Maps -> cache/places.json"""
import collections, json, math, re, urllib.request
from urllib.parse import urlparse
import duckdb

CFG = json.load(open("config.json", encoding="utf8"))
BUCKET = "https://overturemaps-us-west-2.s3.amazonaws.com/"
# Not a church's own website: social pages, directories, link shorteners.
NOT_OWN_SITE = re.compile(
    r"(^|\.)(facebook|fb|instagram|youtube|youtu|twitter|x|linkedin|tiktok|yelp|mapquest|google|goo|linktr|bit|"
    r"foursquare|yellowpages|churchfinder|faithstreet|joinmychurch|usachurches|wikipedia|eventbrite|meetup|bizapedia|chamberofcommerce|"
    r"nonprofitfacts|cortera|superpages|church-of-christ|ag|umc|sbc|nazarene|disciples|manta|dnb|cylex|loc8nearme|"
    r"guidestar|causeiq|taxexemptworld|greatnonprofits|elca|pcusa|episcopalchurch|adventist|cogic|wixsite\.com/\w|"
    r"zoominfo|opencorporates|buzzfile|tinyurl|pushpay|givelify|spotify|churchofgod|houstonareachurch|cog7|cogop|iafcj|upci|dandb|churchangel|giv|adventistdirectory|ame-church|find-open|hub|niche|tripadvisor|waze|apple|zoom|paypal|tithe)\.\w+$")
EXCLUDE_TAX = re.compile(r"catholic|jehovah|latter|mormon|(?<!un)orthodox|christian_scien|unitarian")
EXCLUDE_NAME = re.compile(
    r"\bcatholic|\bour lady\b|latter[- ]day|\bLDS\b|jehovah.?s witness|kingdom hall|sal[oó]n del reino|"
    r"\borthodox\b(?! presbyterian)|unitarian|christ,? scientist|christian science|scientology|\bunity (church|of)|"
    r"iglesia ni cristo|testigos de jehov|\bcoptic\b|\bmaronite\b|tewahedo|texas temple|dallas temple", re.I)
DENOMS = [
    ("Baptist", r"baptist|bautista"), ("Presbyterian", r"presbyterian|presbiterian"),
    ("Pentecostal / Charismatic", r"pentecost|assembl(y|ies) of god|asamblea|church of god in christ|\bcogic\b|foursquare|apostolic|full gospel|vineyard"),
    ("Methodist / Wesleyan", r"methodist|metodista|wesleyan|nazarene|nazareno|\bame\b|\bcme\b"),
    ("Lutheran", r"lutheran|luterana"), ("Anglican / Episcopal", r"anglican|episcopal"),
    ("Church of Christ", r"churche?s? of christ|iglesia de cristo|disciples of christ"),
    ("Adventist", r"adventist|adventista"), ("Bible church", r"\bbible (church|fellowship|chapel)|iglesia b[ií]blica"),
]

def miles(a, b, c, d):
    a, b, c, d = map(math.radians, (a, b, c, d))
    h = math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2
    return 7917.6 * math.asin(math.sqrt(h))

def denomination(name, tax):
    for label, pattern in DENOMS:
        if re.search(pattern, name, re.I):
            return label
    for label, key in (("Baptist", "baptist"), ("Presbyterian", "presbyterian"), ("Pentecostal / Charismatic", "pentecostal"),
                       ("Methodist / Wesleyan", "methodist"), ("Lutheran", "lutheran"), ("Anglican / Episcopal", "anglican"),
                       ("Adventist", "adventist")):
        if key in (tax or ""):
            return label
    return "Non-denominational / unspecified"

def own_site(urls):
    for u in urls or []:
        u = u if "//" in u else "https://" + u
        host = (urlparse(u).hostname or "").lower()
        if "." in host and not NOT_OWN_SITE.search(host):
            return u
    return None

def latest_release():
    xml = urllib.request.urlopen(BUCKET + "?list-type=2&prefix=release/&delimiter=/", timeout=30).read().decode()
    return sorted(re.findall(r"release/(\d[^/<]*)/", xml))[-1]

def nearest_region(y, x):
    """The region whose centre is closest, or None when the point is outside every circle."""
    d, g = min((miles(*g["center"], y, x) / g["radius_miles"], g["id"]) for g in CFG["regions"])
    return g if d <= 1 else None

def fetch(db, rel, g):
    (lat, lon), r = g["center"], g["radius_miles"]
    dy = r / 69.0; dx = r / (69.17 * math.cos(math.radians(lat)))
    return db.execute(f"""
        select id, names.primary, taxonomy.primary, websites, phones[1], addresses[1].freeform, addresses[1].locality,
               addresses[1].postcode, bbox.ymin, bbox.xmin, confidence, operating_status
        from read_parquet('s3://overturemaps-us-west-2/release/{rel}/theme=places/type=place/*')
        where bbox.xmin between {lon-dx} and {lon+dx} and bbox.ymin between {lat-dy} and {lat+dy}
          and basic_category = 'christian_place_of_worship'""").fetchall()

def main():
    rel = latest_release()
    db = duckdb.connect()
    db.execute("install httpfs; load httpfs; set s3_region='us-west-2'; set threads=32")
    rows = list({q[0]: q for g in CFG["regions"] for q in fetch(db, rel, g)}.values())  # circles can overlap
    out, seen, skipped = [], collections.defaultdict(list), collections.Counter()
    for i, name, tax, webs, phone, addr, city, zp, y, x, conf, status in sorted(rows, key=lambda q: (-(q[10] or 0), q[0])):
        region = nearest_region(y, x)
        if not name or not region: skipped["outside"] += 1; continue
        if status and "closed" in status: skipped["closed"] += 1; continue
        if EXCLUDE_TAX.search(tax or "") or EXCLUDE_NAME.search(name): skipped["not protestant"] += 1; continue
        if (conf or 0) < 0.4: skipped["low confidence"] += 1; continue
        web = own_site(webs)
        host = (urlparse(web).hostname or "").removeprefix("www.") if web else None
        key = re.sub(r"[^a-z0-9]", "", name.lower())
        # The same church is often listed twice; keep the higher-confidence entry.
        if any(miles(y, x, a, b) < 0.12 and (k == key or (host and h == host)) for a, b, k, h in seen[(round(y, 1), round(x, 1))]):
            skipped["duplicate"] += 1; continue
        for p in (-.1, 0, .1):
            for q in (-.1, 0, .1): seen[(round(round(y, 1) + p, 1), round(round(x, 1) + q, 1))].append((y, x, key, host))
        out.append(dict(id=i, region=region, name=name, denom=denomination(name, tax), web=web, host=host, phone=phone, addr=addr,
                        city=city, zip=(zp or "")[:5], lat=round(y, 5), lon=round(x, 5)))
    json.dump({"release": rel, "places": out}, open("cache/places.json", "w", encoding="utf8"))
    print("release", rel, "| raw", len(rows), "| kept", len(out), "| with own site", sum(bool(p["web"]) for p in out), "|", dict(skipped))
    print("hosts", len({p["host"] for p in out if p["host"]}), collections.Counter(p["host"] for p in out if p["host"]).most_common(14))
    print(collections.Counter(p["region"] for p in out))
    print(collections.Counter(p["denom"] for p in out).most_common())

if __name__ == "__main__": main()
