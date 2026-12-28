"""Turn page text into facts. Pure functions, no network. Every fact keeps the page it came from."""
import re

# ---------- Biblical authority ----------
SCRIPTURE = r"(bible|scriptures?|word of god|god.s word|old and new testaments?|sixty-six books|66 books|biblia|escrituras?|palabra de dios)"
CLAIM = (r"(\binerran\w*|\binfallib\w*|\binfalib\w*|\binerrante\w*|without (any )?(mixture of )?(error|fault)|free (from|of) (all |any )?error|sin (mezcla de )?error|"
         r"(final|supreme|sole|only|ultimate|absolute|full and final|complete and final)( and \w+)?( \w+)? (authority|rule|standard|guide)\b(?!s| s)|"
         r"(authoritative|sufficient|perfect) rule|rule (of|for) (our |all )?(faith|life|conduct)|"
         r"(suprema|única|final|máxima) (autoridad|regla)|autoridad (final|suprema|máxima))")
NEGATED = re.compile(r"(\bnot\b|n.t\b|\bnever\b|\bneither\b|rather than|\breject)[^.|]{0,45}$", re.I)
CLAIM_RE, SCRIPTURE_RE = re.compile(CLAIM, re.I), re.compile(SCRIPTURE, re.I)
STRONG = re.compile(r"inerran|infallib|infalib|error|fault", re.I)

def short_quote(text, start, end, words=14):
    """A short excerpt around the match; readers follow the link for the full statement."""
    before = re.split(r"[|]", text[max(0, start - 160):start])[-1].split()
    hit = text[start:end].split()
    after = re.split(r"[|]", text[end:end + 160])[0].split()
    room = max(0, words - len(hit)); b = before[-(room * 2 // 3):] if room else []
    a = after[:room - len(b)]
    b, a = [w for w in b if w != "|"], a
    return re.sub(r" ([,.;:])", r"\1", ("…" if len(b) < len(before) else "") + " ".join(b + hit + a) + ("…" if len(a) < len(after) else ""))

def belief(pages):
    best = None
    for p in pages:
        t = p["text"]
        for m in CLAIM_RE.finditer(t):
            near = t[max(0, m.start() - 220):m.end() + 140]
            if not SCRIPTURE_RE.search(near) or NEGATED.search(t[max(0, m.start() - 60):m.start()]): continue
            if re.search(r"\b(pope|papal|magisterium)\b", near, re.I): continue
            strong = bool(STRONG.search(m[0]))
            if best is None or strong > best[0]:
                best = (strong, {"quote": short_quote(t, m.start(), m.end()), "url": p["url"], "strong": strong})
            if strong: return best[1]
    return best and best[1]

# Bodies whose own doctrinal standard makes this claim about Scripture.
BODIES = [
    ("Southern Baptist Convention", r"southern baptist(s)?( convention| church)|baptist faith (and|&) message|southern baptists of texas|\bSBTC\b"),
    ("Presbyterian Church in America", r"presbyterian church in america(?! \(usa)"),
    ("Orthodox Presbyterian Church", r"orthodox presbyterian church"),
    ("Evangelical Presbyterian Church", r"evangelical presbyterian church"),
    ("Assemblies of God", r"assembl(y|ies) of god|asambleas de dios"),
    ("Evangelical Free Church", r"evangelical free church|\bEFCA\b"),
    ("Lutheran Church–Missouri Synod", r"missouri synod|\bLCMS\b"),
    ("Christian & Missionary Alliance", r"christian (and|&) missionary alliance"),
    ("Acts 29", r"\bacts ?29 (network|church|family)"),
]
LEFT = re.compile(r"(\bnot\b|no longer|former|left|withdrew|independent (of|from)|used to)[^.|]{0,60}$", re.I)

def affiliation(name, pages):
    for label, pattern in BODIES:
        rx = re.compile(pattern, re.I)
        if label == "Assemblies of God" and rx.search(name): return {"body": label, "url": pages[0]["url"] if pages else None}
        for p in pages:
            for m in rx.finditer(p["text"]):
                if not LEFT.search(p["text"][max(0, m.start() - 80):m.start()]): return {"body": label, "url": p["url"]}
    return None

# ---------- Service times ----------
DAY = re.compile(r"\b(sun|mon|tues?|wednes|thurs?|fri|satur)days?\b|\b(domingos?|lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bados?)\b|\b(mon|tues?|wed|thurs?|fri)\b(?=\.?[\s|:@]*\d)", re.I)
TIME = re.compile(
    r"(?<![\d:/$.])(?<!\d-)(?:"
    r"(1[0-2]|0?[1-9])(?::\s?([0-5]\d)|([0-5]\d)(?=\s?[ap]\.?m))?\s*([ap])\.?\s?m\b\.?"      # 9am, 9:30 am, 930am
    r"|(1[0-2]|0?[1-9]):([0-5]\d)(?![\d:])"                                                     # 9:30
    r"|(1[0-2]|[1-9])(?=(?:\s*(?:,|&|and|y|or|-|–|to)\s*(?:1[0-2]|[1-9])(?::[0-5]\d)?){1,4}\s*[ap]\.?m))", re.I)  # the 9 in "9 & 11am"
WORSHIP = re.compile(r"worship(?! (practice|team|room|night))|(?<!community )(?<!customer )(?<!song )(?<!funeral )services?\b(?! project| opportunit| team)|gathering|"
                     r"adoraci[oó]n|servicios?|\bculto|contemporary|traditional|celebration|lord.s supper|breaking of bread|communion", re.I)
CLASS = re.compile(r"(sunday|sabbath|church) school|stud(y|ies)|class(es)?\b|groups?\b|escuela|estudio|discipleship|prayer|oraci[oó]n|breakfast|coffee|donuts|lunch|dinner|meal|rehearsal|practice|"
                   r"awana|equip|education|devotion|meeting|mid-?week|\bchoir|pantry|office|closed|hours|fellowship time|\bmen.s|\bwomen.s|jard[ií]n", re.I)
MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b"
BOOK = re.compile(r"(genesis|exodus|leviticus|numbers|deuteronomy|joshua|judges|ruth|samuel|kings|chronicles|ezra|nehemiah|esther|job|psalms?|proverbs|ecclesiastes|"
                  r"isaiah|jeremiah|lamentations|ezekiel|daniel|hosea|joel|amos|micah|matt(hew)?|mark|luke|john|acts|romans|corinthians|galatians|ephesians|philippians|"
                  r"colossians|thessalonians|timothy|titus|philemon|hebrews|james|peter|jude|revelation|mateo|marcos|lucas|juan|hechos|romanos|salmos?|isa[ií]as)\.?\s*$", re.I)
DAYISH = r"(mon|tue|wed|thu|fri|sat|sun)[a-z]*\.?"

def day_key(word):
    w = word.lower()
    return "sun" if w.startswith(("sun", "dom")) else "sat" if w.startswith(("sat", "sab", "sáb")) else None

def label(text, from_end):
    """'w' worship, 'c' class or other, None: whichever word is closest to the time."""
    best = None
    for kind, rx in (("w", WORSHIP), ("c", CLASS)):
        for m in rx.finditer(text):
            d = len(text) - m.end() if from_end else m.start()
            if best is None or d < best[0]: best = (d, kind)
    return best and best[1]

def minutes(m, later):
    if m[1]: h, mi, ap = int(m[1]), int(m[2] or m[3] or 0), m[4]
    elif m[5]: h, mi, ap = int(m[5]), int(m[6]), None
    else: h, mi, ap = int(m[7]), 0, None
    ap = (ap or later or ("a" if 7 <= h <= 11 else "p")).lower()
    return (h % 12 + (12 if ap == "p" else 0)) * 60 + mi

def times_in(text):
    """[(day, minutes, is_worship)] from one page. Cells in the text are separated by ' | '."""
    text = re.sub(r"\.{3,}|_{3,}", " ", text)
    found, days = [], []
    for d in DAY.finditer(text):
        if re.match(r"['’]s\s+(?!at\b|service|worship)[a-z]", text[d.end():], re.I): continue                                           # "Sunday's sermon"
        if days and re.match(r"\s+school", text[d.end():], re.I) and day_key(days[-1][0]) == "sun" and d.start() - days[-1].end() < 90: continue
        days.append(d)
    for i, d in enumerate(days):
        key = day_key(d[0])
        if not key: continue
        stop = min(d.end() + 240, days[i + 1].start() if i + 1 < len(days) else 10 ** 9)
        seg, lead = text[d.start():stop], text[max(0, d.start() - 60):d.start()]
        if key == "sat": seg = re.sub(r"(?i)gathering|communion|celebration", lambda m: " " * len(m[0]), seg)  # usually events, not services
        if re.search(r"(first|second|third|fourth|fifth|last|1st|2nd|3rd|4th|5th)[\s.]*$", lead, re.I): continue  # monthly
        if re.search(r"^\w+,?[\s|]+(" + MONTH + r"|\d{1,2}/\d|\d{1,2}[\s|]+" + MONTH + ")", seg, re.I): continue                 # one dated event
        if re.search(DAYISH + r"\s*(-|–|—|to|thru|through)\s*$", lead, re.I): continue               # "Monday-Saturday 9am"
        if re.search(r"^\w+\s*(-|–|—|to|thru|through)\s*$", seg): continue                          # "Sunday-Friday"
        hits = [m for m in TIME.finditer(seg) if m[1] or not BOOK.search(seg[:m.start()])]          # "John 5:30" is a verse
        cell = lead.rsplit("|", 1)[-1]                                                              # "10:30 am on Sundays"
        back = list(TIME.finditer(cell))
        if back and len(cell) - back[-1].end() < 14 and not DAY.search(cell):
            kind = label(cell[:back[-1].start()], True) or label(seg[:50], False)
            t = minutes(back[-1], None)
            if kind != "c" and 420 <= t <= 1230: found.append((key, t, kind == "w"))
        if hits and i + 1 < len(days) and stop == days[i + 1].start():                               # "7 PM Wednesday" is not a Sunday time
            m = hits[-1]
            if re.fullmatch(r"\s*(on\s+)?", seg[m.end():]) and re.search(r"\|\s*$", seg[:m.start()]) \
                    and not re.match(r"[\s|:@]*\d{1,2}(:\d\d)?\s?[ap]", text[days[i + 1].end():], re.I): hits.pop()
        if not hits: continue
        used = list(TIME.finditer(lead))
        if used and label(lead, True) == "c": lead = lead[used[-1].end():]                                                       # that label belongs to an earlier time
        def is_range_end(j): return 0 < j < len(hits) and re.fullmatch(r"\s*(-|–|—|to|until|a)\s*", seg[hits[j - 1].end():hits[j].start()], re.I)
        def post(j):
            if is_range_end(j + 1): j += 1
            return seg[hits[j].end():hits[j + 1].start() if j + 1 < len(hits) else hits[j].end() + 45]
        def pre(j): return seg[hits[j - 1].end() if j else 0:hits[j].start()]
        def after(j): return next((k for c in post(j).split("|")[:2] if (k := label(c, False))), None)
        def before(j): return next((k for c in reversed(pre(j).split("|")) if (k := label(c, True))), None)
        heading = label(re.sub(r"(?i)services? (times|schedule)|schedule of services", "", lead), True)
        end = post(len(hits) - 1).split("|")
        label_follows = before(0) is None and heading is None and (label(end[0], False) or (len(hits) > 1 and label(" ".join(end[1:2]), False))) is not None
        kinds = []
        for j in range(len(hits)):
            same_cell = label(pre(j).rsplit("|", 1)[-1], True) or label(post(j).split("|")[0], False)
            kind = (after(j) or before(j)) if label_follows else (same_cell or before(j))
            kind = kind or (label(lead, True) if j == 0 else kinds[-1] if len(pre(j)) < 14 else None)
            kinds.append(kind or ("w" if after(j) == "w" else None))
        for j in range(len(hits) - 2, -1, -1):                                                      # "9 & 11 am worship"
            if kinds[j] is None and re.fullmatch(r"\s*(,|&|/|and|or|y)+\s*", pre(j + 1), re.I): kinds[j] = kinds[j + 1]
        for j, m in enumerate(hits):
            if is_range_end(j): continue                # end of a range
            t = minutes(m, next((x[4] for x in hits[j + 1:j + 4] if x[4]), None))
            if not m[4] and j + 1 < len(hits) and t >= 720 and t > minutes(hits[j + 1], None): t -= 720  # the 11 in "11 - 12:30 pm" is morning
            if t % 5 == 0 and kinds[j] != "c" and 420 <= t <= 1230: found.append((key, t, kinds[j] == "w"))
    return found

def services(pages):
    """Prefer the page that lists labelled worship times; ignore pages that read like event calendars."""
    best = None
    for p in pages:
        got = times_in(p["text"])
        labelled = [(d, t) for d, t, w in got if w]
        use = labelled if any(d == "sun" for d, _ in labelled) else labelled + [(d, t) for d, t, w in got if d == "sun"]
        # Saturday times are mostly events, so they only count when labelled as worship and seen by a service-times page or home page.
        out = {d: sorted({t for x, t in use if x == d}) for d in ("sun", "sat")}
        n = len(out["sun"]) + len(out["sat"])
        if not n or len(out["sun"]) > 7 or len(out["sat"]) > 5: continue
        score = (bool(labelled), bool(re.search(r"time|visit|new|worship|plan", p["url"], re.I)), min(n, 4))
        if best is None or score > best[0]: best = (score, {**out, "url": p["url"], "sure": bool(labelled)})
    return best and best[1]

# ---------- Ministries ----------
TAGS = {
    "ages": {
        "kids": r"kids|children.?s? (ministry|church|worship)|nursery|preschool|ni[ñn]os",
        "students": r"students? ministr|youth|student (ministry|life)|\bstudents\b|middle school|j[oó]venes",
        "young": r"young (adult|professional)s?|college (ministry|students|age)|\b20s\b|twenties",
        "adults": r"men.?s (ministry|group|bible)|women.?s (ministry|group|bible)|married|couples|adult (ministry|classes|bible|sunday)",
        "seniors": r"senior (adult|saint)s?|seniors ministry|\b(55|60|65) ?(\+|plus|and (over|up|older))|golden (agers|years)|\bXYZ\b|keenagers",
    },
    "focus": {
        "groups": r"(life|small|community|connect|home|growth|cell|d-|discipleship) ?groups?\b|grupos (de vida|peque[ñn]os)",
        "serving": r"outreach|food (pantry|bank)|local missions?|mission trips?|serve (our|the) (city|community|neighbor)|serving (our|the) (city|community)|volunteer|community service",
    },
    "interests": {
        "sports": r"softball|basketball|pickleball|volleyball|\bgolf|soccer|flag football|upward sports|sports ministry|cornhole",
        "fitness": r"running (club|group)|\bfitness|\byoga|walking (club|group)|cycling|workout",
        "outdoors": r"\bhiking|\bfishing|\bhunting|camping|outdoors (ministry|group)|\bkayak",
        "crafts": r"quilt|knitting|crochet|\bcrafts\b|crafting|craft (group|night|fair)|sewing|scrapbook|woodwork|prayer shawl",
        "music": r"\bchoir|orchestra|worship (team|band)|handbell|praise band|\bcoro\b",
        "books": r"book (club|study|group)",
        "games": r"game night|board games|\bbunco|dominoes|gaming",
        "motor": r"motorcycle|\bbikers?\b|car (show|club)",
        "food": r"supper club|dinner groups?|cooking (class|group)|potluck|men.?s breakfast",
    },
    "support": {
        "recovery": r"celebrate recovery|re:\s?generation|regeneration (recovery|ministry|group)|recovery (ministry|group)|addiction",
        "grief": r"grief ?share|divorce ?care|grief (support|group)",
        "special": r"special needs|disabilit|night to shine|sensory|deaf ministry",
        "spanish": r"en espa[ñn]ol|spanish (service|ministry|worship)|bienvenidos|iglesia",
        "online": r"live ?stream|watch (live|online)|online (church|campus|service)",
    },
}
COMPILED = {g: {k: re.compile(v, re.I) for k, v in d.items()} for g, d in TAGS.items()}
DEDICATED = {"groups": re.compile(r"group|grupos", re.I), "serving": re.compile(r"serv(e|ing)\b|outreach|mission|volunteer", re.I)}

def ministries(pages, link_list=()):
    """Returns {group: {tag: url}} plus the list of focus areas that have a page of their own."""
    out = {g: {} for g in COMPILED}
    for g, tags in COMPILED.items():
        for k, rx in tags.items():
            for p in pages:
                if rx.search(p["text"]): out[g][k] = p["url"]; break
    dedicated = []
    for k, rx in DEDICATED.items():
        for u, _ in link_list:
            path = re.sub(r"^https?://[^/]+", "", u)
            if rx.search(path) and not re.search(r"service.?times|services?/?$|statement|privacy|terms", path, re.I):
                dedicated.append(k); out["focus"][k] = u; break
    return out, dedicated

# ---------- Is this website really for this listing? ----------
def location_match(listing, pages, zip_is_near=None):
    """'yes', 'no' (site gives an address in another state) or 'unsure'. Map data sometimes links a same-named church elsewhere."""
    text = " ".join(p["text"] for p in pages)
    phone = re.sub(r"\D", "", listing.get("phone") or "")[-10:]
    if len(phone) == 10 and re.search(r"\D{0,3}".join((phone[:3], phone[3:6], phone[6:])), text): return "yes"
    if listing.get("zip") and re.search(r"\b%s\b" % listing["zip"], text): return "yes"
    texas = re.search(r"\bTX\b|\bTexas\b", text)
    if texas and listing.get("city") and re.search(r"\b%s\b" % re.escape(listing["city"]), text, re.I): return "yes"
    # A Texas site whose every ZIP code is far from this listing is a same-named church in another city.
    zips = set(re.findall(r"\b(?:TX|Texas)\b[,.]*[\s|]+(7[5-9]\d{3}|885\d\d)\b", text))
    if zips and zip_is_near and not any(zip_is_near(listing, z) for z in zips): return "no"
    if texas: return "unsure"
    return "no" if re.search(r"\b(A[KLRZ]|C[AOT]|DE|FL|GA|HI|I[ADLN]|K[SY]|LA|M[ADEINOST]|N[CDEHJMVY]|O[HKR]|PA|RI|S[CD]|TN|UT|V[AT]|W[AIVY])\b[,.]*[\s|]+(\d{5}\b|\(?\d{3}\)?[-. ])", text) else "unsure"
