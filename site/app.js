"use strict";
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const link = (u, text) => /^https?:\/\//i.test(u || "") ? `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(text)}</a>` : "";
const BELIEF = {
  i: ["Says infallible or inerrant", "--i"], a: ["Says final authority", "--a"],
  l: ["Likely, by affiliation", "--l"], n: ["Not found", "--n"],
};
const TAGS = {
  ages: ["Age groups", { kids: "Kids", students: "Students", young: "Young adults", adults: "Men, women, couples", seniors: "Seniors" }],
  focus: ["Community", { groups: "Life groups", serving: "Serving & outreach" }],
  interests: ["Hobbies & interests", { sports: "Sports", fitness: "Fitness", outdoors: "Outdoors", crafts: "Crafts", music: "Choir & music", books: "Book clubs", games: "Games", motor: "Cars & motorcycles", food: "Shared meals" }],
  support: ["Also offers", { recovery: "Recovery", grief: "Grief & divorce care", special: "Special needs", spanish: "Spanish", online: "Livestream" }],
};
// Most listings in this group simply don't state a denomination.
const tradition = d => d.startsWith("Non-denom") ? "Non-denom / other" : d;
const LABEL = Object.assign({}, ...Object.values(TAGS).map(t => t[1]));
const TIMES = { early: ["Before 10 AM", 0, 599], mid: ["10 AM to noon", 600, 720], late: ["After noon", 721, 1440] };
const START = () => ({ day: "", time: "", belief: ["i", "a", "l"], tags: [], ded: false, den: [], name: "", sort: "near" });
let DB, here, hereLabel, radius = 15, F = START(), shown = 40, results = [], openId = null;
let saved = new Set(JSON.parse(localStorage.getItem("saved") || "[]"));
const phone = matchMedia("(max-width: 700px)");
let map, dots, ring, pin; const marks = new Map();

const clock = m => `${(Math.floor(m / 60) + 11) % 12 + 1}${m % 60 ? ":" + String(m % 60).padStart(2, "0") : ""} ${m < 720 ? "AM" : "PM"}`;
// "9:15, 11 AM" instead of "9:15 AM, 11 AM"
const span = t => t.map((m, i) => i < t.length - 1 && (m < 720) === (t[i + 1] < 720) ? clock(m).slice(0, -3) : clock(m)).join(", ");
function miles(a, b, c, d) {
  const r = Math.PI / 180, h = Math.sin((c - a) * r / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin((d - b) * r / 2) ** 2;
  return 7917.6 * Math.asin(Math.sqrt(h));
}
const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
function say(t) { $("notice").textContent = t || ""; $("notice").hidden = !t; map?.invalidateSize(); }

// ---------- Filtering ----------
function passes(c, f, skip) {
  if (skip !== "belief" && !f.belief.includes(c.b)) return false;
  if (skip !== "den" && f.den.length && !f.den.includes(c.d)) return false;
  if (f.name && !`${c.n} ${c.c || ""}`.toLowerCase().includes(f.name.toLowerCase())) return false;
  if (skip !== "day" && (f.day || f.time)) {
    const t = f.day ? c.t?.[f.day] || [] : [...(c.t?.sun || []), ...(c.t?.sat || [])];
    const [, lo, hi] = TIMES[f.time] || [0, 0, 1440];
    if (!t.some(m => m >= lo && m <= hi)) return false;
  }
  for (const k of f.tags) {
    if (!c.m?.includes(k)) return false;
    if (f.ded && TAGS.focus[1][k] && !c.ded?.includes(k)) return false;
  }
  return !(f.ded && !f.tags.some(k => TAGS.focus[1][k]) && !c.ded);
}
// Each metro is its own file, fetched only when a search reaches it.
const loading = {};
function load(regions) {
  return Promise.all(regions.map(g => loading[g.id] ||= fetch(`data/${g.id}.json?v=${DB.built}`)
    .then(r => { if (!r.ok) throw 0; return r.json(); }).then(rows => { DB.churches.push(...rows); g.ready = true; })
    .catch(e => { delete loading[g.id]; throw e; })));
}
const from = (g, p) => miles(g.center[0], g.center[1], p[0], p[1]);
async function refresh() {
  const need = DB.regions.filter(g => !g.ready && from(g, here) <= g.radius + radius);
  if (need.length) {
    say(`Loading ${need.map(g => g.name).join(" and ")} churches…`);
    try { await load(need); } catch { update(); return say("Some churches didn't load. Check your connection, then search again."); }
  }
  update(); coverage();
}
function coverage() {
  const covered = p => DB.regions.some(g => from(g, p) <= g.radius + 1);
  const names = DB.regions.map(g => g.name), list = names.length > 1 ? names.slice(0, -1).join(", ") + " and " + names.at(-1) : names[0];
  const edge = [...Array(24).keys()].map(i => { const a = i * Math.PI / 12, d = radius / 69; return [here[0] + d * Math.sin(a), here[1] + d * Math.cos(a) / Math.cos(here[0] * Math.PI / 180)]; });
  const near = DB.regions.some(g => from(g, here) < g.radius + radius);
  say(!near ? `No results here yet. We cover ${DB.regions[0].radius} miles around ${list}.` : [here, ...edge].every(covered) ? "" : `Part of your circle is outside the area we cover: ${DB.regions[0].radius} miles around ${list}.`);
  const home = DB.regions.reduce((a, b) => from(b, here) < from(a, here) ? b : a);
  $("metro").value = from(home, here) <= home.radius ? home.id : "";
}
function update(keep) {
  if (!keep) shown = 40;
  for (const c of DB.churches) c.dist = miles(here[0], here[1], c.y, c.x);
  const near = DB.churches.filter(c => c.dist <= radius);
  results = near.filter(c => passes(c, F));
  const first = c => Math.min(...(F.day ? c.t?.[F.day] || [] : [...(c.t?.sun || []), ...(c.t?.sat || [])]), 9999);
  const by = { near: () => 0, belief: (a, b) => "ialn".indexOf(a.b) - "ialn".indexOf(b.b), early: (a, b) => first(a) - first(b) }[F.sort];
  results.sort((a, b) => by(a, b) || a.dist - b.dist);
  counts(near); drawList(); drawMap(); remember();
}
function counts(near) {
  const set = (key, n) => { const el = document.querySelector(`[data-n="${CSS.escape(key)}"]`); if (el) { el.textContent = n; el.closest(".chip")?.classList.toggle("zero", !n); } };
  for (const k in LABEL) set("tag:" + k, results.filter(c => c.m?.includes(k) && !(F.ded && TAGS.focus[1][k] && !c.ded?.includes(k))).length);
  const b = near.filter(c => passes(c, F, "belief")), d = near.filter(c => passes(c, F, "den"));
  for (const k in BELIEF) set("belief:" + k, b.filter(c => c.b === k).length);
  for (const k of DB.denoms) set("den:" + k, d.filter(c => c.d === k).length);
  const n = F.tags.length + F.den.length + !!F.day + !!F.time + !!F.name + !!F.ded + (F.belief.join("") !== "ial");
  document.querySelectorAll("#groups details").forEach(d => { const k = picked(d), b = d.querySelector(".picked"); b.textContent = d.querySelector("[data-kind=belief]") ? "Changed" : `${k} on`; b.hidden = !k; });
  $("closeFilters").textContent = `Show ${results.length.toLocaleString()} ${results.length === 1 ? "church" : "churches"}`;
  $("nActive").textContent = n || ""; $("nSaved").textContent = saved.size || "";
}

// ---------- Drawing ----------
function times(c) {
  if (!c.t) return `<p class="meta">${c.s === "nosite" ? "No website listed" : c.s === "mismatch" ? "Linked website was for another church" : c.s === "ok" ? "Service times not found" : "Website could not be read"}</p>`;
  const d = [["sat", "Sat"], ["sun", "Sun"]].filter(([k]) => c.t[k]).map(([k, l]) => `<span class="when"><b>${l}</b> ${span(c.t[k])}</span>`).join(" ");
  return `<p class="times">${d}</p>${c.multi || c.tq ? `<p class="note">${c.multi ? "Times may be for another campus" : "Times unconfirmed"}</p>` : ""}`;
}
const badge = c => `<span class="badge" style="--c:var(${BELIEF[c.b][1]})"><span class="dot"></span> ${BELIEF[c.b][0]}${c.b === "l" ? ": " + esc(c.af) : ""}</span>`;
function details(c) {
  const dir = "https://www.google.com/maps/dir/?api=1&destination=" + encodeURIComponent([c.n, c.a, c.c, c.z].filter(Boolean).join(", "));
  const gh = location.hostname.match(/^([\w-]+)\.github\.io$/), repo = location.pathname.split("/")[1];
  const fix = gh && repo && `https://github.com/${gh[1]}/${repo}/issues/new?title=${encodeURIComponent("Correction: " + c.n)}&body=${encodeURIComponent(`Church: ${c.n} (${c.id})\nWhat is wrong:\nCorrect information and source link:\n`)}`;
  return `<div class="more">
    ${c.q ? `<p class="quote">“${esc(c.q)}” ${link(c.bu, "Read their statement")}</p>` : c.au ? `<p class="quote">Their site mentions ${esc(c.af)}. ${link(c.au, "See where")}</p>` : c.b === "n" ? `<p class="quote">We found no statement on Scripture. They may still hold this view, so ask them.</p>` : ""}
    ${c.m?.length ? `<p>${c.m.map(k => LABEL[k]).join(" · ")}</p>` : ""}
    ${c.uv ? `<p class="quote">We couldn't confirm this website belongs to this location. Check the address on their site.</p>` : ""}
    <p class="meta">${esc([c.a, c.c, c.z].filter(Boolean).join(", "))}${c.p ? ` · <a href="tel:${esc(c.p.replace(/[^+\d]/g, ""))}">${esc(c.p)}</a>` : ""}</p>
    <p class="links">${link(c.w, "Website")}${link(dir, "Directions")}${link(c.tu, "Service times page")}${link(c.mu?.groups, "Groups")}${link(c.mu?.serving, "Serving")}${fix ? link(fix, "Report a correction") : ""}</p>
    ${c.at ? `<p class="meta">Website checked ${esc(c.at)}</p>` : ""}</div>`;
}
function drawList() {
  $("count").innerHTML = `<b>${results.length.toLocaleString()}</b> ${phone.matches ? `<button type="button" class="link" data-range>within ${radius} mi</button>` : `within ${radius} mi`} of ${esc(hereLabel)}`;
  $("list").innerHTML = results.slice(0, shown).map(c => `<li data-id="${esc(c.id)}" class="${c.id === openId ? "on" : ""}">
    <div class="top"><h3><button type="button" aria-expanded="${c.id === openId}">${esc(c.n)}</button></h3><button type="button" class="star" aria-pressed="${saved.has(c.id)}" aria-label="Save ${esc(c.n)}">${saved.has(c.id) ? "★" : "☆"}</button></div>
    ${times(c)}<p class="meta">${[c.dist.toFixed(1) + " mi", esc(c.c), esc(tradition(c.d))].filter(Boolean).join(" · ")}</p>${badge(c)}${c.id === openId ? details(c) : ""}</li>`).join("")
    || `<li class="empty">No churches match. Try a longer distance or fewer filters.</li>`;
  $("more").hidden = results.length <= shown;
}
function drawMap() {
  dots.clearLayers(); marks.clear(); ring.setLatLng(here).setRadius(radius * 1609.34); pin.setLatLng(here);
  for (const c of [...results].reverse()) {
    const color = css(BELIEF[c.b][1]);
    const m = L.circleMarker([c.y, c.x], c.b === "l" ? { radius: 5.5, weight: 3, color, fillColor: "#0b0b0b", fillOpacity: 1 } : { radius: 6, weight: 1.5, color: "#0b0b0b", fillColor: color, fillOpacity: .92 });
    m.bindPopup(() => `<b>${esc(c.n)}</b>${times(c)}${badge(c)}`, { autoPan: false }).on("click", () => open(c.id, true));
    m.addTo(dots); marks.set(c.id, m);
  }
}
function open(id, fromMap) {
  openId = openId === id && !fromMap ? null : id;
  const i = results.findIndex(c => c.id === id); if (i >= shown) shown = i + 10;
  drawList();
  if (!openId) return map.closePopup();
  if (fromMap) document.querySelector(`#list li[data-id="${CSS.escape(id)}"]`)?.scrollIntoView({ block: "center" });
  else { const m = marks.get(id); if (m) { if (!map.getBounds().contains(m.getLatLng())) map.panTo(m.getLatLng()); m.openPopup(); } }
}
function star(id) {
  saved.has(id) ? saved.delete(id) : saved.add(id);
  localStorage.setItem("saved", JSON.stringify([...saved])); $("nSaved").textContent = saved.size || ""; drawList();
}
async function compare() {
  if ([...saved].some(id => !DB.churches.some(c => c.id === id))) {
    $("compare").innerHTML = "<p>Loading your saved churches…</p>";
    await load(DB.regions.filter(g => !g.ready)).catch(() => {});
  }
  for (const c of DB.churches) c.dist = miles(here[0], here[1], c.y, c.x);
  const s = DB.churches.filter(c => saved.has(c.id));
  const row = (h, f) => `<tr><th scope="row">${h}</th>${s.map(c => `<td>${f(c)}</td>`).join("")}</tr>`;
  $("compare").innerHTML = s.length ? `<table>${row("Church", c => `<b>${esc(c.n)}</b><br><button type="button" class="link" data-drop="${esc(c.id)}">Remove</button>`)}${row("Distance", c => c.dist.toFixed(1) + " mi")}${row("Services", times)}${row("Scripture", c => badge(c) + (c.q ? `<p class="quote">“${esc(c.q)}”</p>` : ""))}${row("Tradition", c => esc(tradition(c.d)))}${row("Offers", c => (c.m || []).map(k => LABEL[k]).join(", ") || "Not found")}${row("Links", c => link(c.w, "Website") || "None listed")}</table>` : "<p>Nothing saved yet. Select the star next to a church to compare it here.</p>";
}

// ---------- Filter panel ----------
function buildFilters() {
  const chip = (kind, k, label) => `<label class="chip"><input type="checkbox" data-kind="${kind}" value="${esc(k)}"><span>${esc(label)}<small data-n="${kind === "tags" ? "tag" : kind}:${esc(k)}"></small></span></label>`;
  const radio = (kind, k, label) => `<label class="chip"><input type="radio" name="${kind}" data-kind="${kind}" value="${k}"><span>${label}</span></label>`;
  const box = (title, body, hint, open) => `<details${open ? " open" : ""}><summary>${title}<b class="picked" hidden></b></summary><div class="opts" role="group" aria-label="${title}">${body}</div>${hint ? `<p class="hint">${hint}</p>` : ""}</details>`;
  $("groups").innerHTML =
    box("View of Scripture", Object.entries(BELIEF).map(([k, [l, c]]) => `<label class="row"><input type="checkbox" data-kind="belief" value="${k}"><span class="dot" style="--c:var(${c})"></span>${l}<small data-n="belief:${k}"></small></label>`).join(""), "“Likely” means their site names a group, such as the Southern Baptist Convention, whose beliefs say so. “Not found” means our reader found no wording, not that they disagree.", true) +
    box("Service day", radio("day", "", "Any") + radio("day", "sun", "Sunday") + radio("day", "sat", "Saturday"), "", true) +
    box("Service time", radio("time", "", "Any") + Object.entries(TIMES).map(([k, [l]]) => radio("time", k, l)).join(""), "", true) +
    Object.entries(TAGS).map(([g, [title, tags]]) => box(title, Object.entries(tags).map(([k, l]) => chip("tags", k, l)).join("") + (g === "focus" ? `<label class="row"><input type="checkbox" data-kind="ded">Has its own page for this</label>` : ""), g === "interests" ? "Few churches list hobbies online, so this can hide good matches." : "")).join("") +
    box("Tradition", DB.denoms.map(d => chip("den", d, tradition(d))).join("")) +
    box("Church name", `<input class="name" id="name" type="search" aria-label="Church name" placeholder="Search by name">`);
}
function syncFilters() {
  document.querySelectorAll("#groups [data-kind]").forEach(e => { const k = e.dataset.kind; e.checked = k === "ded" ? F.ded : Array.isArray(F[k]) ? F[k].includes(e.value) : F[k] === e.value; });
  $("name").value = F.name; $("sort").value = F.sort; $("miles").value = radius; $("milesOut").textContent = radius + " mi";
  document.querySelectorAll("#groups details").forEach(d => { if (picked(d)) d.open = true; });
}
// How many choices in a group differ from the default, so a collapsed group still shows that it is in use.
function picked(d) {
  if (d.querySelector("#name")) return F.name ? 1 : 0;
  if (d.querySelector("[data-kind=belief]")) return F.belief.join("") !== "ial" ? 1 : 0;
  return d.querySelectorAll("input[type=checkbox]:checked").length + [...d.querySelectorAll("input[type=radio]:checked")].filter(r => r.value).length;
}

// ---------- Location and shareable link ----------
async function moveTo(lat, lon, label) {
  here = [lat, lon]; hereLabel = label; openId = null;
  ring.setLatLng(here).setRadius(radius * 1609.34); pin.setLatLng(here); map.fitBounds(ring.getBounds());
  await refresh(); map.fitBounds(ring.getBounds());
}
async function search(q) {
  const key = q.trim().toLowerCase().replace(/,?\s*(tx|texas)\.?$/, "").trim(), hit = DB.geo[key] || DB.geo[key.slice(0, 5)];
  if (!key) return;
  if (DB.geo[key] || (/^\d{5}/.test(key) && hit)) return moveTo(...hit, q.trim());
  say("Looking up that address…");
  try {
    const r = await fetch("https://nominatim.openstreetmap.org/search?format=json&limit=1&countrycodes=us&q=" + encodeURIComponent(q));
    if (!r.ok) throw 0;
    const [p] = await r.json();
    p ? moveTo(+p.lat, +p.lon, q.trim()) : say("We couldn't find that place. Try a city or ZIP code.");
  } catch { say("Address lookup isn't available right now. Try a city or ZIP code."); }
}
let timer;
function remember() {
  clearTimeout(timer);
  timer = setTimeout(() => history.replaceState(null, "", "#" + new URLSearchParams({ at: here.map(v => v.toFixed(3)).join(","), mi: radius, f: JSON.stringify(Object.fromEntries(Object.entries(F).filter(([k, v]) => JSON.stringify(v) !== JSON.stringify(START()[k])))) })), 250);
}
function restore() {
  try {
    const p = new URLSearchParams(location.hash.slice(1)), at = (p.get("at") || "").split(",").map(Number), mi = +p.get("mi");
    if (mi >= 1 && mi <= 50) radius = Math.round(mi);
    const f = JSON.parse(p.get("f") || "{}"), base = START();
    for (const k in base) if (typeof f[k] === typeof base[k] && Array.isArray(f[k]) === Array.isArray(base[k])) F[k] = f[k];
    F.tags = F.tags.filter(k => LABEL[k]); F.belief = F.belief.filter(k => BELIEF[k]); F.den = F.den.filter(k => DB.denoms.includes(k));
    if (!["near", "belief", "early"].includes(F.sort)) F.sort = "near";
    if (at.length === 2 && at.every(Number.isFinite) && at[0]) return at;
  } catch { F = START(); }
}

async function start() {
  try { const r = await fetch("data/index.json"); if (!r.ok) throw 0; DB = { ...await r.json(), churches: [] }; }
  catch { return say("The church list didn't load. Refresh the page to try again."); }
  const first = DB.regions[0]; $("built").textContent = `Updated ${DB.built}.`; $("credits").textContent = `Places: ${DB.source}.`;
  $("metro").innerHTML = `<option value="">Choose a metro</option>` + DB.regions.map(g => `<option value="${esc(g.id)}">${esc(g.name)}</option>`).join("");
  const at = restore(); here = at || first.center; hereLabel = at ? "your point" : first.name;
  map = L.map("map", { preferCanvas: true }).setView(here, 10);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' }).addTo(map);
  ring = L.circle(here, { radius: 1, color: css("--brand"), weight: 2, fillOpacity: .04, interactive: false }).addTo(map); dots = L.layerGroup().addTo(map);
  pin = L.marker(here, { draggable: true, title: "Drag to move your starting point", alt: "Starting point", icon: L.divIcon({ className: "", iconSize: [26, 26], iconAnchor: [13, 13], html: `<svg viewBox="0 0 26 26"><circle cx="13" cy="13" r="10" fill="#0b0b0b" stroke="#fff" stroke-width="3"/><circle cx="13" cy="13" r="4" fill="#ff7f2a"/></svg>` }) }).addTo(map);
  pin.on("dragend", () => { const p = pin.getLatLng(); moveTo(p.lat, p.lng, "your point"); });
  buildFilters(); syncFilters(); moveTo(...here, hereLabel);

  // A shared link pasted into a tab that already has the site open changes only the hash, so apply it here.
  addEventListener("hashchange", () => {
    clearTimeout(timer); F = START(); radius = 15;
    const to = restore(); $("place").value = ""; syncFilters(); moveTo(...(to || first.center), to ? "your point" : first.name);
  });
  $("where").onsubmit = e => { e.preventDefault(); search($("place").value); };
  $("metro").onchange = e => { const g = DB.regions.find(g => g.id === e.target.value); if (g) { $("place").value = ""; moveTo(...g.center, g.name); } };
  $("locate").onclick = () => navigator.geolocation ? navigator.geolocation.getCurrentPosition(p => moveTo(p.coords.latitude, p.coords.longitude, "you"), () => say("Your location isn't available. Enter a city or ZIP code instead.")) : say("Your browser can't share a location. Enter a city or ZIP code instead.");
  let wait; $("miles").oninput = e => { radius = +e.target.value; $("milesOut").textContent = radius + " mi"; clearTimeout(wait); wait = setTimeout(refresh, 16); };
  $("miles").onchange = () => moveTo(...here, hereLabel);
  $("groups").addEventListener("input", e => {
    const el = e.target, k = el.dataset.kind;
    if (el.id === "name") F.name = el.value.trim();
    else if (k === "ded") F.ded = el.checked;
    else if (Array.isArray(F[k])) F[k] = [...document.querySelectorAll(`#groups [data-kind="${k}"]:checked`)].map(x => x.value);
    else F[k] = el.value;
    update();
  });
  $("clear").onclick = () => { F = START(); syncFilters(); update(); };
  $("sort").onchange = e => { F.sort = e.target.value; update(); };
  $("more").onclick = () => { shown += 40; drawList(); };
  $("list").onclick = e => { const li = e.target.closest("li[data-id]"); if (!li || e.target.closest("a")) return; if (e.target.closest(".star")) return star(li.dataset.id); if (!e.target.closest(".more")) open(li.dataset.id); };
  const showFilters = on => {
    $("filters").classList.toggle("open", on); $("openFilters").setAttribute("aria-expanded", on);
    if (on) $("clear").focus({ preventScroll: true }); else $("openFilters").focus();
  };
  $("openFilters").onclick = () => showFilters(!$("filters").classList.contains("open")); $("closeFilters").onclick = () => showFilters(false);
  $("count").onclick = e => { if (e.target.closest("[data-range]")) { showFilters(true); $("filters").scrollTop = 0; $("miles").focus(); } };
  addEventListener("keydown", e => { if (e.key === "Escape" && !$("saved").open && $("filters").classList.contains("open")) showFilters(false); });
  $("openSaved").onclick = () => { compare(); $("saved").showModal(); }; $("closeSaved").onclick = () => $("saved").close();
  $("compare").onclick = e => { const id = e.target.dataset.drop; if (id) { star(id); compare(); } };
  $("tabs").onclick = e => {
    const view = e.target.dataset.view; if (!view) return;
    document.querySelector("main").dataset.view = view;
    document.querySelectorAll("#tabs button").forEach(b => b.setAttribute("aria-pressed", b.dataset.view === view));
    if (view === "map") { map.invalidateSize(); map.fitBounds(ring.getBounds()); }
  };
  // On phones the distance slider sits in the filter panel and the footer at the end of the list, which leaves room for results.
  const place = () => {
    if (phone.matches) { $("rangeSlot").append($("range")); $("results").append($("foot")); }
    else { document.querySelector("header .actions").before($("range")); document.body.append($("foot")); }
    map.invalidateSize(); map.fitBounds(ring.getBounds()); drawList();
  };
  phone.addEventListener("change", place); place();
}
start();
