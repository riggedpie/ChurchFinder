"""Step 3: combine places + crawled pages -> site/data/index.json plus one file per region"""
import collections, gzip, json, math, os, re, statistics, sys, time
from concurrent.futures import ProcessPoolExecutor
from urllib.parse import urlparse
sys.path.insert(0, os.path.dirname(__file__))
from extract import affiliation, belief, location_match, ministries, services

NOT_PROTESTANT = re.compile(r"catholic (church|parish|community)|latter-day saints|jehovah.s witnesses|unitarian univers|orthodox (tewahedo|church)|tewahedo", re.I)
STAGES = ("i", "a", "l", "n")  # infallible/inerrant, final authority, likely by affiliation, not found

def zip_table(places):
    """ZIP code -> typical position, from the listings themselves."""
    z = collections.defaultdict(list)
    for p in places:
        if p["zip"]: z[p["zip"]].append((p["lat"], p["lon"]))
    return {k: tuple(statistics.median(q[i] for q in v) for i in (0, 1)) for k, v in z.items()}

def make_near(table):
    prefixes = collections.defaultdict(list)
    for k, v in table.items(): prefixes[k[:3]].append(v)
    def close(p, spots, limit): return any(math.hypot((p["lat"] - a) * 69, (p["lon"] - b) * 59) <= limit for a, b in spots)
    return lambda p, z: close(p, [table[z]], 30) if z in table else close(p, prefixes.get(z[:3], []), 30)

def facts(job):
    host, listings, table = job
    fn = f"cache/pages/{re.sub(r'[^a-z0-9.-]', '_', host)}.json.gz"
    if not os.path.exists(fn): return host, {"status": "unreachable"}, {}
    with gzip.open(fn, "rt", encoding="utf8") as f: rec = json.load(f)
    pages = rec["pages"]
    if not pages or rec["status"] != "ok": return host, {"status": rec["status"], "at": rec["at"]}, {}
    if NOT_PROTESTANT.search(pages[0]["title"]): return host, {"status": "excluded"}, {}
    m, dedicated = ministries(pages, rec.get("links", []))
    base = {"status": "ok", "at": rec["at"], "belief": belief(pages), "aff": affiliation(listings[0]["name"], pages),
            "svc": services(pages), "m": m, "ded": dedicated}
    own = {}
    match = {p["id"]: location_match(p, pages, make_near(table)) for p in listings}
    for p in listings:  # a campus with its own page gets that page's times
        path = urlparse(p["web"]).path.rstrip("/")
        if len(listings) > 1 and path:
            mine = [g for g in pages if urlparse(g["url"]).path.rstrip("/") == path]
            s = mine and services(mine)
            if s: own[p["id"]] = s
    base["match"] = match
    return host, base, own

def main():
    src = json.load(open("cache/places.json", encoding="utf8")); places = src["places"]
    cfg = json.load(open("config.json", encoding="utf8"))
    by = collections.defaultdict(list)
    for p in places:
        if p["host"]: by[p["host"]].append(p)
    table = zip_table(places)
    with ProcessPoolExecutor(min(8, os.cpu_count() or 2)) as ex:
        res = {h: (f, o) for h, f, o in ex.map(facts, [(h, l, table) for h, l in sorted(by.items())], chunksize=25)}
    out, stat = [], collections.Counter()
    for p in places:
        f, own = res.get(p["host"], ({"status": "nosite"}, {}))
        match = f.get("match", {}).get(p["id"])
        if match == "no": f, own = {"status": "mismatch", "at": f["at"]}, {}
        if f["status"] == "excluded": stat["excluded by site"] += 1; continue
        c = {"id": p["id"][:13], "r": p["region"], "n": p["name"], "d": p["denom"], "y": p["lat"], "x": p["lon"], "s": f["status"]}
        for k, v in (("w", p["web"]), ("p", p["phone"]), ("a", p["addr"]), ("c", p["city"]), ("z", p["zip"]), ("at", f.get("at"))):
            if v: c[k] = v
        if match == "unsure": c["uv"] = 1; stat["unsure location"] += 1
        if match == "no": c.pop("w", None)
        b, a = f.get("belief"), f.get("aff")
        if not a and p["denom"].startswith("Pente") and re.search(r"assembl(y|ies) of god", p["name"], re.I): a = {"body": "Assemblies of God", "url": None}
        c["b"] = ("i" if b["strong"] else "a") if b else "l" if a else "n"
        if b: c["q"], c["bu"] = b["quote"], b["url"]
        if a: c["af"] = a["body"]; c["au"] = a["url"]
        s = own.get(p["id"]) or f.get("svc")
        if s:
            c["t"] = {k: s[k] for k in ("sun", "sat") if s[k]}; c["tu"] = s["url"]
            if not s["sure"]: c["tq"] = 1
            if len(by[p["host"]]) > 1 and p["id"] not in own: c["multi"] = 1
        if f.get("m"):
            c["m"] = [k for g in f["m"].values() for k in g]
            c["mu"] = f["m"]["focus"]
            if f["ded"]: c["ded"] = f["ded"]
        stat["belief " + c["b"]] += 1; stat["site " + f["status"]] += 1; stat["with times"] += "t" in c; stat["with Saturday"] += "sat" in c.get("t", {})
        out.append(c)
    # Offline lookup for ZIP codes and cities, taken from the listings themselves.
    geo = {}
    for key in ("zip", "city"):
        g = collections.defaultdict(lambda: collections.defaultdict(list))
        for p in places:
            if p[key]: g[p[key].strip().lower()][p["region"]].append((p["lat"], p["lon"]))
        for k, regions in g.items():
            v = max(regions.values(), key=len)  # a name used in two metros goes to the one with more listings
            if len(v) >= 3: geo[k] = [round(statistics.median(q[i] for q in v), 4) for i in (0, 1)]
    os.makedirs("site/data", exist_ok=True)
    regions = []
    for g in cfg["regions"]:
        mine = [c for c in out if c["r"] == g["id"]]; listed = sum(p["region"] == g["id"] for p in places)
        readable = sum(c["s"] == "ok" for c in mine)
        if not mine or len(mine) < 0.5 * listed or readable < 0.15 * listed: sys.exit(f"Refusing to publish {g['name']}: only {readable} readable sites for {listed} listings")
        shown = [c for c in mine if c["b"] != "n"]
        print(f"{g['name']}: {len(mine)} listings, {readable} sites read, {len(shown)} shown by default, {sum('t' in c for c in shown)} of those with times, {sum('sat' in c.get('t', {}) for c in shown)} Saturday, {sum(c['s'] == 'mismatch' for c in mine)} mismatched sites")
        regions.append({"id": g["id"], "name": g["name"], "center": g["center"], "radius": g["radius_miles"], "churches": mine})
    for g in regions:
        rows = [{k: v for k, v in c.items() if k != "r"} for c in g.pop("churches")]
        json.dump(rows, open(f"site/data/{g['id']}.json", "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
    denoms = [d for d, _ in collections.Counter(c["d"] for c in out).most_common()]
    json.dump({"built": time.strftime("%Y-%m-%d"), "source": "Overture Maps " + src["release"], "regions": regions, "denoms": denoms, "geo": geo},
              open("site/data/index.json", "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
    print(len(out), "churches", dict(stat))

if __name__ == "__main__": main()
