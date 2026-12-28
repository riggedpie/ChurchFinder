"""Step 2: read a few relevant pages from each church website -> cache/pages/<host>.json.gz

Resumable: sites fetched within --max-age days are skipped. Obeys robots.txt and reads one page at a time per site."""
import argparse, gzip, html, json, os, re, time, urllib.error, urllib.request, urllib.robotparser, zlib
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urldefrag, urljoin, urlparse

UA = json.load(open("config.json", encoding="utf8"))["user_agent"]
OUT = "cache/pages"
# (pattern, how many pages of this kind to read), in priority order
KINDS = [
    (r"belie[fv]|doctrin|statement.of.faith|our.faith|creemos|creencias", 2),
    (r"service.?times|times|plan.*visit|visit|new.here|i.?m.new|worship|horario|sunday", 2),
    (r"(life|small|community|connect|home|growth).?groups?|\bgroups\b|sunday.school|grupos", 1),
    (r"serve|serving|outreach|mission|volunteer", 1),
    (r"young.?adult|college|senior.?adult|\b55|legacy", 1),
    (r"kids|child|student|youth", 1),
    (r"ministr|recreation|sports|activities|\bmen\b|\bwomen\b", 2),
    (r"about|who.we.are|affiliat|denominat|nosotros", 1),
]
SKIP = re.compile(r"\.(pdf|jpe?g|png|gif|webp|svg|mp[34]|zip|docx?|ics|xml)($|\?)|/(tag|category|feed|cart|login|wp-json)/|sermon|/blog/|/events?/", re.I)

def bare(u): return (urlparse(u).hostname or "").lower().removeprefix("www.")

def get(url, limit=900_000, budget=15):
    t = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*;q=0.5", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=8) as r:
        buf = b""
        while len(buf) < limit and time.time() - t < budget:
            chunk = r.read(65536)
            if not chunk: break
            buf += chunk
        if r.headers.get("Content-Encoding") == "gzip": buf = zlib.decompressobj(31).decompress(buf, 3_000_000)
        ctype = r.headers.get("Content-Type", "")
        if ctype and "text" not in ctype and "html" not in ctype: raise ValueError("not html")
        return r.geturl(), buf.decode(r.headers.get_content_charset() or "utf8", "ignore")

def to_text(h):
    h = re.sub(r"(?is)<(script|style|noscript|svg)\b.*?</\1>|<!--.*?-->", " ", h)
    h = re.sub(r"(?i)</?(p|div|li|h\d|br|tr|td|section|ul)\b[^>]*>", " | ", h)
    h = html.unescape(re.sub(r"<[^>]+>", "", h)).replace("\u200b", "")
    return re.sub(r"(\s*\|\s*)+", " | ", re.sub(r"\s+", " ", h)).strip(" |")

def links(base, h):
    out = {}
    for m in re.finditer(r"""(?is)<a\b[^>]*?href\s*=\s*["']([^"'#][^"']*)["'][^>]*>(.*?)</a>""", h):
        try: u = urldefrag(urljoin(base, html.unescape(m[1]).strip()))[0]
        except ValueError: continue
        if u.startswith("http") and bare(u) == bare(base) and not SKIP.search(u):
            out.setdefault(u, to_text(m[2])[:80])
    return out

def crawl(host, starts):
    rec = {"host": host, "at": time.strftime("%Y-%m-%d"), "status": "ok", "pages": []}
    done = set()
    try:
        root = f"{urlparse(starts[0]).scheme}://{urlparse(starts[0]).netloc}"
        rp = urllib.robotparser.RobotFileParser()
        try: rp.parse(get(root + "/robots.txt", 200_000)[1].splitlines())
        except urllib.error.HTTPError as e:
            if e.code >= 500: raise
            rp.parse([])
        except ValueError: rp.parse([])
        delay = min(float(rp.crawl_delay(UA) or 0.3), 10)
        def read(u):
            k = re.sub(r"^https?://(www\.)?", "", u).rstrip("/")
            if k in done: return None
            done.add(k)
            if not rp.can_fetch(UA, u): return "robots"
            if len(done) > 1: time.sleep(delay)
            try: final, h = get(u)
            except (urllib.error.HTTPError, ValueError): 
                if len(done) == 1: raise
                return None
            except Exception:
                if len(done) == 1: raise
                return None
            done.add(re.sub(r"^https?://(www\.)?", "", final).rstrip("/"))
            title = re.search(r"(?is)<title[^>]*>(.*?)</title>", h)
            rec["pages"].append({"url": final, "title": to_text(title[1])[:150] if title else "", "text": to_text(h)[:60_000]})
            return final, h
        first = read(root + "/")
        if first == "robots": rec["status"] = "robots"; return rec
        found = links(*first)
        rec["links"] = [[u, t] for u, t in list(found.items())[:150]]
        for s in starts[:6]: read(s)
        def follow(found, kinds):
            hit = 0
            for pattern, n in kinds:
                c = [u for u, t in found.items() if re.search(pattern, (urlparse(u).path + " " + t).lower())]
                c.sort(key=lambda u: len(u))
                for u in c[:n]:
                    got = read(u); hit += 1
                    if pattern == KINDS[-1][0] and got and got != "robots": found = {**found, **links(*got)}
            return hit, found
        belief = follow(found, KINDS[:1])[0]
        _, found2 = follow(found, KINDS[1:])
        if not belief and not follow(found2, KINDS[:1])[0]:
            for p in ("/beliefs", "/what-we-believe"): read(root + p)
        if sum(len(p["text"]) for p in rec["pages"]) < 500: rec["status"] = "unreadable"
    except urllib.error.HTTPError as e: rec["status"] = "blocked" if e.code in (401, 403, 406, 429, 503) else "unreachable"
    except Exception as e: rec["status"], rec["error"] = "unreachable", type(e).__name__
    return rec

def crawl_any(host, starts):
    """Listings often carry an outdated http/https or www form, so try the other forms before giving up."""
    rec = crawl(host, starts)
    if rec["status"] != "unreachable": return rec
    for root in (f"https://{host}/", f"https://www.{host}/", f"http://{host}/"):
        again = crawl(host, [root])
        if again["status"] != "unreachable": return again
    return rec

def main():
    a = argparse.ArgumentParser(); a.add_argument("--shard", default="0/1"); a.add_argument("--threads", type=int, default=24)
    a.add_argument("--max-age", type=float, default=20); a.add_argument("--limit", type=int)
    a.add_argument("--retry-failed", action="store_true"); a = a.parse_args()
    i, n = map(int, a.shard.split("/")); os.makedirs(OUT, exist_ok=True)
    sites = defaultdict(list)
    for p in json.load(open("cache/places.json", encoding="utf8"))["places"]:
        if p["host"] and p["web"] not in sites[p["host"]]: sites[p["host"]].append(p["web"])
    todo = [h for h in sorted(sites) if zlib.crc32(h.encode()) % n == i][:a.limit]
    def fn(h): return f"{OUT}/{re.sub(r'[^a-z0-9.-]', '_', h)}.json.gz"
    def failed(h):
        with gzip.open(fn(h), "rt", encoding="utf8") as f: return json.load(f)["status"] == "unreachable"
    todo = [h for h in todo if not (os.path.exists(fn(h)) and time.time() - os.path.getmtime(fn(h)) < a.max_age * 86400 and not (a.retry_failed and failed(h)))]
    t, stats = time.time(), defaultdict(int)
    def one(h):
        rec = crawl_any(h, sites[h])
        with gzip.open(fn(h), "wt", encoding="utf8") as f: json.dump(rec, f)
        stats[rec["status"]] += 1
        k = sum(stats.values())
        if k % 100 == 0: print(f"[{a.shard}] {k}/{len(todo)} {dict(stats)} {time.time()-t:.0f}s", flush=True)
    with ThreadPoolExecutor(a.threads) as ex: list(ex.map(one, todo))
    print(f"[{a.shard}] done {len(todo)} {dict(stats)} {time.time()-t:.0f}s", flush=True)

if __name__ == "__main__": main()
