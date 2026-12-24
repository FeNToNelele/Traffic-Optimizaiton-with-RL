"use strict";

const TEXT = {
  hu: {
    language: "Nyelv", hour: "Napszak", morning: "Reggel", midday: "Napközben", afternoon: "Délután", close: "Bezárás", back: "Vissza",
    startTitle: "Melyik városon javítsunk?", search: "Város neve", open: "Megnyitás", unknown: n => `Nincs ilyen város: ${n}`,
    countryLabel: "Magyarország térképe a választható városokkal. A városok a névmezőből is megnyithatók.",
    notReady: "Az első számítás 5–15 perc.", calculate: "Javaslatokat kérek", busy: n => `Most ${n} számítása fut.`,
    steps: ["Adatok", "Térkép", "Forgalomszámlálások", "Forgalombecslés", "Jelzőtervek és próba", "Megjelenítés"],
    failed: "A számítás megszakadt.", retry: "Újra",
    less: "kevesebb várakozás a szimulációban", none: "Ebben a napszakban nem javaslunk változtatást.",
    wave: n => `${n} lámpa összehangolása`, timing: "Zöldidők átállítása", more: n => `Még ${n}`,
    price: n => `${n} helyen nő a várakozás`, full: n => `${n} helyen az időzítés kevés`,
    cycle: s => `${s} másodperces ciklus`, waveCycle: (n, s) => `${n} lámpa, közös ${s} másodperces ritmusban.`,
    fullWhy: "Több autó jön, mint amennyi átfér. Itt sáv vagy más kanyarodási rend kell.", priceWhy: "Itt nő a várakozás, hogy máshol többel csökkenjen.",
    seconds: "mp", unnamed: "névtelen út", watch: "Megnézem", download: "Tervek letöltése (SUMO)", about: "Honnan tudjuk?",
    aboutList: (e, n) => ["A várakozást szimuláció méri, nem az utcán mértük.",
      "Ahhoz hasonlítunk, amikor minden lámpa jól van beállítva, de csak magában. A mai valódi beállításokat nem ismerjük.",
      "A javulás akkor igaz, ha minden terv együtt lép életbe.",
      `A forgalom becslés, ${n} hivatalos számlálóhelyhez igazítva.` + (e ? ` Egy utcán jellemzően ${e}%-ot téved.` : "")],
    mapLabel: n => `${n} térképe a becsült forgalommal és a jelzőlámpákkal`,
  },
  en: {
    language: "Language", hour: "Time of day", morning: "Morning", midday: "Midday", afternoon: "Afternoon", close: "Close", back: "Back",
    startTitle: "Which city shall we improve?", search: "Name of the city", open: "Open", unknown: n => `No such city: ${n}`,
    countryLabel: "Map of Hungary with the cities you can choose. They can also be opened from the name field.",
    notReady: "The first calculation takes 5 to 15 minutes.", calculate: "Get suggestions", busy: n => `${n} is being calculated now.`,
    steps: ["Data", "Map", "Traffic counts", "Traffic estimate", "Signal plans and test", "Display"],
    failed: "The calculation stopped.", retry: "Try again",
    less: "less waiting in simulation", none: "We suggest no change at this time of day.",
    wave: n => `Coordinate ${n} lights`, timing: "Change the green times", more: n => `${n} more`,
    price: n => `Waiting grows at ${n} ${n === 1 ? "place" : "places"}`, full: n => `Timing is not enough at ${n} ${n === 1 ? "place" : "places"}`,
    cycle: s => `${s}-second cycle`, waveCycle: (n, s) => `${n} lights in one ${s}-second rhythm.`,
    fullWhy: "More cars arrive than can pass. This needs a lane or other turning rules.", priceWhy: "Waiting grows here, so that it shrinks more elsewhere.",
    seconds: "s", unnamed: "unnamed road", watch: "Watch", download: "Download plans (SUMO)", about: "How do we know?",
    aboutList: (e, n) => ["Waiting is measured in a simulation, not on the street.",
      "We compare with lights that are each timed well, but only on their own. Today's real settings are not known.",
      "The gain holds when all plans are introduced together.",
      `Traffic is an estimate, fitted to ${n} official counting stations.` + (e ? ` On one street it is typically ${e}% off.` : "")],
    mapLabel: n => `Map of ${n} with the estimated traffic and the traffic lights`,
  },
};

const BEST = 3;  // suggestions shown at first
const $ = id => document.getElementById(id);
let lang = localStorage.getItem("lang") || "hu", towns = [], town = null, chosen = null, all = false, hour = 0, waiting = null, view = null, country = null;
const t = (key, ...args) => typeof TEXT[lang][key] === "function" ? TEXT[lang][key](...args) : TEXT[lang][key];
const number = n => Math.round(n).toLocaleString(lang);

/** el("p", {class: "x", onclick: f}, "text", child, ...): texts are never read as HTML. */
function el(tag, props, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) k.startsWith("on") ? node[k] = v : k === "style" ? node.style.cssText = v : node.setAttribute(k, v);
  node.append(...children.flat(Infinity).filter(c => c !== null && c !== undefined).map(c => typeof c === "number" ? String(c) : c));
  return node;
}
const icon = name => {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), use = document.createElementNS(svg.namespaceURI, "use");
  svg.setAttribute("aria-hidden", "true");
  use.setAttribute("href", "#i-" + name);
  svg.append(use);
  return svg;
};
const show = (...parts) => { $("panel").replaceChildren(...parts.flat().filter(Boolean)); $("panel").scrollTop = 0; };
const get = async path => (await fetch(path)).json();
const post = async (path, body) => (await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })).json();

// ---------- The card ----------

function startPanel(message) {
  showCountry();
  const field = el("input", { id: "town-name", list: "town-names", autocomplete: "off", required: "", placeholder: t("search"), "aria-label": t("search") });
  const form = el("form", { class: "search" }, icon("search"), field);
  form.onsubmit = e => {
    e.preventDefault();
    const plain = s => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim(), x = towns.find(o => plain(o.name) === plain(field.value));
    x ? open(x.slug) : startPanel(t("unknown", field.value));
  };
  field.oninput = e => !e.inputType?.startsWith("insertText") && towns.some(x => x.name === field.value) && form.requestSubmit();  // picked from the list
  show(el("h1", null, t("startTitle")), form, message && el("p", { class: "message" }, message));
}

function notReadyPanel(x) {
  showCountry(x);
  show(back(() => location.hash = ""), el("h1", null, x.name), el("p", { class: "muted", style: "margin-top:8px" }, t("notReady")),
    el("button", { class: "primary", type: "button", onclick: () => calculate(x) }, t("calculate")));
}

async function calculate(x) {
  const answer = await post("/api/run", { slug: x.slug });
  if (!answer.started) {
    const job = await get("/api/job");
    if (job.slug !== x.slug) return startPanel(t("busy", job.name));
  }
  follow(x);
}

async function follow(x) {
  clearTimeout(waiting);
  const job = await get("/api/job");
  if (location.hash !== "#" + x.slug) return;
  if (!job.running && !job.failed) {
    x.ready = true;
    return open(x.slug);
  }
  showCountry(x);
  show(el("h1", null, x.name), el("div", { class: "progress" }, el("i", { style: `width:${100 * job.step / t("steps").length}%` })),
    el("p", { class: job.failed ? "message" : "muted" }, job.failed ? t("failed") : t("steps")[Math.max(0, job.step - 1)]),
    job.failed && el("p", { class: "muted" }, job.log.at(-1)),
    job.failed && el("button", { class: "primary", type: "button", onclick: () => calculate(x) }, t("retry")));
  if (job.running) waiting = setTimeout(() => follow(x), 2000);
}

const back = go => el("button", { class: "back", type: "button", title: t("back"), "aria-label": t("back"), onclick: go }, icon("back"));
const now = () => town.hours[hour];
const helps = () => town.verdict[now()].result === "better";
const nameOf = j => j.name || t("unnamed");
/** How much waiting changes at these junctions, as text. */
function change(places) {
  const sum = key => places.reduce((s, i) => s + town.junctions[i].plans[now()][key], 0);
  const percent = Math.round(100 * (sum("lost") / sum("ordinary_lost") - 1));
  return `${percent > 0 ? "+" : percent < 0 ? "−" : ""}${Math.abs(percent)}%`;
}
/** {best: what to do, price: where waiting grows, full: where timing is not enough}; nothing to do where the plans do not help. */
function advice() {
  const list = town.suggestions[now()], of = kind => list.filter(s => s.kind === kind);
  return { best: helps() ? list.filter(s => s.kind === "wave" || s.kind === "timing") : [], price: helps() ? of("price") : [], full: of("full") };
}

function townPanel() {
  const { best, price, full } = advice(), shown = all ? best : best.slice(0, BEST);
  const warning = (kind, list) => list.length ? el("li", null, el("button", { class: "warn", type: "button",
    onclick: () => choose({ kind, junctions: list.flatMap(s => s.junctions) }) }, icon("up"), el("span", null, t(kind, list.length)))) : null;
  show(back(() => location.hash = ""), el("h1", null, town.name),
    helps() ? [el("p", { class: "big" }, `${-Math.round(town.verdict[now()].percent)}%`), el("p", { class: "muted" }, t("less"))]
      : el("p", { style: "margin-top:14px" }, t("none")),
    el("ol", { class: "places" }, shown.map((s, i) => el("li", null, el("button", { type: "button", onclick: () => choose(s) }, el("b", null, i + 1),
      el("span", null, s.street || nameOf(town.junctions[s.junctions[0]]), el("small", null, s.kind === "wave" ? t("wave", s.junctions.length) : t("timing"))),
      el("em", null, change(s.junctions))))),
      best.length > shown.length ? el("li", null, el("button", { type: "button", class: "muted", onclick: () => { all = true; panel(); } }, t("more", best.length - BEST))) : null,
      warning("price", price), warning("full", full)),
    el("div", { class: "actions" },
      el("button", { type: "button", onclick: () => post("/api/watch", { slug: town.slug, hour: now(), plan: helps() ? "new" : "ordinary" }) }, icon("play"), t("watch")),
      helps() ? el("a", { href: "/api/plans/" + town.slug, title: t("download"), "aria-label": t("download") }, icon("download")) : null,
      el("button", { type: "button", title: t("about"), "aria-label": t("about"), onclick: about }, icon("info"))));
}

function about() {
  const a = town.accuracy[now()], errors = a.errors_pct.slice().sort((x, y) => x - y), n = errors.length;
  $("about").replaceChildren(el("h1", null, t("about")), el("ul", null, t("aboutList", n && number((errors[(n - 1) >> 1] + errors[n >> 1]) / 2), a.stations).map(x => el("li", null, x))),
    el("button", { class: "primary", type: "button", onclick: () => $("about").close() }, t("close")));
  $("about").showModal();
}

/** One suggestion, or one junction from the map: {kind, junctions, street, cycle}. */
function placePanel() {
  const { kind, junctions, street, cycle } = chosen, only = junctions.length === 1 ? town.junctions[junctions[0]] : null, p = only?.plans[now()];
  const why = kind === "price" ? t("priceWhy") : only && Math.max(...p.busy) > 1 || kind === "full" ? t("fullWhy") : kind === "wave" ? t("waveCycle", junctions.length, cycle) : null;
  show(back(() => choose(null)), el("h1", null, only ? nameOf(only) : street || t(kind, junctions.length)),
    helps() && kind !== "full" ? el("p", { class: "big", style: change(junctions)[0] === "+" ? "color:var(--bad)" : "" }, change(junctions)) : null,
    why && el("p", { style: "margin-top:14px" }, why),
    only && !helps() ? el("p", { style: "margin-top:14px" }, t("none")) : null,
    only && helps() ? [el("p", { class: "muted", style: "margin-top:14px" }, t("cycle", p.cycle)), el("ol", { class: "greens" }, p.greens.map((g, i) => el("li", null,
      only.stages[i].map(n => n === "unnamed road" ? t("unnamed") : n).join(" + "),
      el("div", null, el("i", { style: `width:${75 * g / Math.max(...p.greens)}%` }), `${g} ${t("seconds")}`))))] : null,
    !only && kind !== "wave" ? el("ol", { class: "places" }, junctions.map(i => el("li", null, el("button", { type: "button", onclick: () => choose({ junctions: [i] }) },
      el("span", null, nameOf(town.junctions[i])))))) : null);
}

function panel() {
  chosen ? placePanel() : townPanel();
  draw();
}

function choose(s) {
  chosen = s;
  history.replaceState(null, "", "#" + town.slug + (s?.junctions.length === 1 ? "/" + s.junctions[0] : ""));
  showAll(s?.junctions.map(i => town.junctions[i]));
  panel();
}

// ---------- Map ----------

const canvas = $("map"), pen = canvas.getContext("2d");
const size = () => [canvas.clientWidth, canvas.clientHeight];
const css = getComputedStyle(document.documentElement), colour = Object.fromEntries(["street", "traffic", "ink", "muted", "ok", "bad", "ground", "paper"].map(n => [n, css.getPropertyValue("--" + n)]));

/** The map of Hungary; picked: the town to point out. */
function showCountry(picked) {
  const again = !town && view;
  town = null;
  chosen = picked || null;
  $("hour").hidden = true;
  canvas.setAttribute("aria-label", t("countryLabel"));
  if (!again) showAll();
  draw();
}

/** Fits these places into the part of the window that the card leaves free. */
function showAll(places) {
  places = places || (town ? town.junctions : country.places);
  const [w, h] = size(), wide = w > 860, left = wide ? 400 : 0, bottom = wide ? 70 : h * 0.52, top = wide ? 30 : 110;
  const xs = places.map(j => j.x), ys = places.map(j => j.y), edge = !town ? 15 : places.length > 1 ? 250 : 450;
  const x1 = Math.min(...xs) - edge, x2 = Math.max(...xs) + edge, y1 = Math.min(...ys) - edge, y2 = Math.max(...ys) + edge;
  const scale = Math.min((w - left) / (x2 - x1), (h - top - bottom) / (y2 - y1));
  view = { scale, x: (x1 + x2) / 2 - (left + w) / 2 / scale, y: (y1 + y2) / 2 - (top + h - bottom) / 2 / scale };
}

function draw() {
  if (!country || !view) return;
  const [w, h] = size(), ratio = devicePixelRatio || 1, s = view.scale;
  if (canvas.width !== Math.round(w * ratio) || canvas.height !== Math.round(h * ratio)) {
    canvas.width = Math.round(w * ratio);
    canvas.height = Math.round(h * ratio);
  }
  pen.setTransform(ratio, 0, 0, ratio, 0, 0);
  pen.clearRect(0, 0, w, h);
  pen.lineCap = pen.lineJoin = "round";
  town ? drawTown(w, h, s) : drawCountry(w, s);
}

const at = (p, s) => [(p.x - view.x) * s, (p.y - view.y) * s];
function trace(line, s) {
  line.forEach(([x, y], i) => pen[i ? "lineTo" : "moveTo"]((x - view.x) * s, (y - view.y) * s));
}
function dot(x, y, r, fill, line, width) {
  pen.beginPath();
  pen.arc(x, y, r, 0, 7);
  pen.fillStyle = fill;
  pen.fill();
  if (line) { pen.strokeStyle = line; pen.lineWidth = width; pen.stroke(); }
}
function write(text, x, y) {
  pen.strokeStyle = colour.ground;
  pen.lineWidth = 4;
  pen.strokeText(text, x, y);
  pen.fillStyle = colour.ink;
  pen.fillText(text, x, y);
}

function drawTown(w, h, s) {
  for (const st of town.sorted) {
    const cars = st.cars[hour];
    pen.beginPath();
    trace(st.line, s);
    pen.strokeStyle = cars > 150 ? colour.traffic : colour.street;
    pen.lineWidth = Math.max(0.6, Math.min(1.4, s * 4) * (0.7 + cars / 220));
    pen.stroke();
  }
  const best = advice().best, marked = chosen ? [chosen] : all ? best : best.slice(0, BEST);
  pen.strokeStyle = colour.ok;
  pen.lineWidth = 5;
  for (const m of marked.filter(m => m.street)) {  // the street of a green wave, from its first to its last light
    const js = m.junctions.map(i => town.junctions[i]), near = 60;
    const [x1, x2] = [Math.min(...js.map(j => j.x)) - near, Math.max(...js.map(j => j.x)) + near], [y1, y2] = [Math.min(...js.map(j => j.y)) - near, Math.max(...js.map(j => j.y)) + near];
    pen.beginPath();
    for (const st of town.streets) if (st.name === m.street && st.line.every(([x, y]) => x > x1 && x < x2 && y > y1 && y < y2)) trace(st.line, s);
    pen.stroke();
  }
  if (s > 0.2) names(w, h, s);
  const inside = new Set(marked.flatMap(m => m.junctions)), bad = chosen && (chosen.kind === "price" || chosen.kind === "full");
  town.junctions.forEach((j, i) => dot(...at(j, s), inside.has(i) ? 7 : 4, inside.has(i) ? colour[bad ? "bad" : "ok"] : colour.muted, colour.ground, 2));
  if (chosen) return;
  pen.font = "500 15px 'Lampion Serif', serif";
  pen.textAlign = "center";
  marked.forEach((m, n) => {
    const js = m.junctions.map(i => town.junctions[i]).sort((a, b) => a.y - b.y), [x, y] = at(js[js.length >> 1], s);
    dot(x, y, 14, colour.ok, colour.ground, 3);
    pen.fillStyle = colour.paper;
    pen.fillText(n + 1, x, y + 5);
  });
}

function drawCountry(w, s) {
  pen.strokeStyle = colour.street;
  pen.lineWidth = 1;
  pen.beginPath();
  for (const line of country.roads) trace(line, s);
  pen.stroke();
  pen.font = "15px 'Lampion Serif', serif";
  pen.textAlign = "left";
  const taken = country.places.map(p => {
    const [x, y] = at(p, s), r = 3 + Math.sqrt(p.residents) / 90 + (p === chosen ? 4 : 0);
    dot(x, y, r, p.ready || p === chosen ? colour.ok : colour.paper, p.ready || p === chosen ? colour.ground : colour.muted, 1.5);
    return [x - r, y - r, x + r, y + r];
  });
  country.places.forEach((p, i) => {  // the biggest first, and only those: zooming in shows the names of more
    if (p !== chosen && !p.ready && p.residents * s * s < 330000) return;
    const [x1, y1, x2, y2] = taken[i], y = (y1 + y2) / 2, x = (x1 + x2) / 2, wide = pen.measureText(p.name).width;
    const spots = [[x2 + 5, y], [x1 - 5 - wide, y], [x - wide / 2, y2 + 11], [x - wide / 2, y1 - 11]].map(([a, b]) => [a, b - 8, a + wide, b + 8]);
    const box = spots.find(b => b[2] < w && !taken.some(o => b[0] < o[2] && b[2] > o[0] && b[1] < o[3] && b[3] > o[1]));
    if (!box) return;
    taken.push(box);
    write(p.name, box[0], box[1] + 13);
  });
}

/** The name of every main street once, on its longest visible part, if nothing else is written there. */
function names(w, h, s) {
  const best = {};
  for (const st of town.streets) {
    if (!st.name || !(st.main || Math.max(...st.cars) > 150)) continue;
    st.line.slice(1).forEach(([x2, y2], i) => {
      const [x1, y1] = st.line[i], x = ((x1 + x2) / 2 - view.x) * s, y = ((y1 + y2) / 2 - view.y) * s, length = Math.hypot(x2 - x1, y2 - y1);
      if (x > 0 && x < w && y > 0 && y < h && length > (best[st.name]?.length || 0)) best[st.name] = { x, y, length, angle: Math.atan2(y2 - y1, x2 - x1) };
    });
  }
  pen.font = "15px 'Lampion Serif', serif";
  pen.textAlign = "center";
  const taken = [];
  for (const [name, b] of Object.entries(best).sort((p, q) => q[1].length - p[1].length)) {
    const reach = pen.measureText(name).width / 2;
    if (taken.some(o => Math.hypot(o.x - b.x, o.y - b.y) < o.reach + reach)) continue;
    taken.push({ ...b, reach });
    pen.save();
    pen.translate(b.x, b.y);
    pen.rotate(Math.abs(b.angle) > Math.PI / 2 ? b.angle + Math.PI : b.angle);
    write(name, 0, -9);
    pen.restore();
  }
}

function zoom(factor, px, py) {
  const [w, h] = size(), x = px ?? w / 2, y = py ?? h / 2, scale = Math.min(town ? 3 : 30, Math.max(town ? 0.02 : 0.5, view.scale * factor));
  view.x += x / view.scale - x / scale;
  view.y += y / view.scale - y / scale;
  view.scale = scale;
  draw();
}

let drag = null;
canvas.onpointerdown = e => { drag = { x: e.offsetX, y: e.offsetY, moved: 0 }; canvas.setPointerCapture(e.pointerId); };
canvas.onpointermove = e => {
  if (!drag) return;
  view.x -= (e.offsetX - drag.x) / view.scale;
  view.y -= (e.offsetY - drag.y) / view.scale;
  drag = { x: e.offsetX, y: e.offsetY, moved: drag.moved + Math.abs(e.offsetX - drag.x) + Math.abs(e.offsetY - drag.y) };
  draw();
};
canvas.onpointerup = e => {
  if (drag && drag.moved < 5) {
    const far = j => Math.hypot((j.x - view.x) * view.scale - e.offsetX, (j.y - view.y) * view.scale - e.offsetY);
    const best = (town ? town.junctions : country.places).reduce((a, b) => far(a) < far(b) ? a : b);
    if (far(best) < 18) town ? choose({ junctions: [town.junctions.indexOf(best)] }) : open(best.slug);
  }
  drag = null;
};
canvas.onpointercancel = () => drag = null;
canvas.addEventListener("wheel", e => { e.preventDefault(); zoom(Math.exp(-e.deltaY / 500), e.offsetX, e.offsetY); }, { passive: false });
new ResizeObserver(draw).observe(canvas);

// ---------- Start ----------

async function open(slug) {
  const [at, place] = location.hash.slice(1).split("/");
  if (at !== slug) { location.hash = slug; return; }
  clearTimeout(waiting);
  const x = towns.find(o => o.slug === slug);
  if (!x) return startPanel(t("unknown", slug));
  if (!x.ready) {
    const job = await get("/api/job");
    return job.running && job.slug === slug ? follow(x) : notReadyPanel(x);
  }
  town = await get("/api/town/" + slug);
  town.sorted = town.streets.slice().sort((a, b) => Math.max(...a.cars) - Math.max(...b.cars));
  all = $("hour").hidden = false;
  canvas.setAttribute("aria-label", t("mapLabel", town.name));
  choose(town.junctions[place] ? { junctions: [Number(place)] } : null);
}

const route = () => location.hash.length > 1 ? open(location.hash.slice(1).split("/")[0]) : startPanel();

function translate() {
  document.documentElement.lang = lang;
  $("lang-" + lang).checked = true;
  for (const n of document.querySelectorAll("[data-t]")) n.textContent = t(n.dataset.t);
}

$("lang").onchange = e => { lang = e.target.value; localStorage.setItem("lang", lang); translate(); town ? panel() : route(); };
$("hour").onchange = e => { hour = Number(e.target.value); all = false; chosen && chosen.junctions.length > 1 ? choose(null) : panel(); };
window.onhashchange = route;

translate();
Promise.all([get("/api/towns"), get("/api/country"), document.fonts.load("16px 'Lampion Serif'")]).then(([list, map]) => {
  towns = list;
  country = { roads: map.roads, places: towns.map(x => Object.assign(x, { x: map.towns[x.slug][0], y: map.towns[x.slug][1] })) };
  $("town-names").replaceChildren(...towns.map(x => el("option", { value: x.name })));
  route();
});
