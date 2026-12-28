"""Step 3: combine places + crawled pages -> site/data/churches.json"""
import collections, gzip, json, os, re, statistics, sys, time
from concurrent.futures import ProcessPoolExecutor
from urllib.parse import urlparse
sys.path.insert(0, os.path.dirname(__file__))
from extract import affiliation, belief, location_match, ministries, services

NOT_PROTESTANT = re.compile(r"catholic (church|parish|community)|latter-day saints|jehovah.s witnesses|unitarian univers|orthodox (tewahedo|church)|tewahedo", re.I)
STAGES = ("i", "a", "l", "n")  # infallible/inerrant, final authority, likely by affiliation, not found

def facts(job):
    host, listings = job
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
    match = {p["id"]: location_match(p, pages) for p in listings}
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
    cfg = json.load(open("config.json"))
    by = collections.defaultdict(list)
    for p in places:
        if p["host"]: by[p["host"]].append(p)
    with ProcessPoolExecutor(min(8, os.cpu_count() or 2)) as ex:
        res = {h: (f, o) for h, f, o in ex.map(facts, sorted(by.items()), chunksize=25)}
    out, stat = [], collections.Counter()
    for p in places:
        f, own = res.get(p["host"], ({"status": "nosite"}, {}))
        match = f.get("match", {}).get(p["id"])
        if match == "no": f, own = {"status": "mismatch", "at": f["at"]}, {}
        if f["status"] == "excluded": stat["excluded by site"] += 1; continue
        c = {"id": p["id"][:13], "n": p["name"], "d": p["denom"], "y": p["lat"], "x": p["lon"], "s": f["status"]}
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
        g = collections.defaultdict(list)
        for p in places:
            if p[key]: g[p[key].strip().lower()].append((p["lat"], p["lon"]))
        for k, v in g.items():
            if len(v) >= 3: geo[k] = [round(statistics.median(q[i] for q in v), 4) for i in (0, 1)]
    meta = {"region": cfg["region"], "center": cfg["center"], "radius": cfg["radius_miles"], "built": time.strftime("%Y-%m-%d"), "source": "Overture Maps " + src["release"]}
    if len(out) < 0.5 * len(places) or stat["site ok"] < 0.3 * len(places) * 0.5: sys.exit(f"Refusing to publish: too little data {dict(stat)}")
    os.makedirs("site/data", exist_ok=True)
    json.dump({"meta": meta, "geo": geo, "churches": out}, open("site/data/churches.json", "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
    print(len(out), "churches", dict(stat), f"{os.path.getsize('site/data/churches.json')/1e6:.1f} MB")

if __name__ == "__main__": main()
