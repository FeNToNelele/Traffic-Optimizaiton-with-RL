"use strict";

const TEXT = {
  hu: {
    language: "Nyelv", hour: "Napszak", morning: "Reggel", midday: "Napközben", afternoon: "Délután", close: "Bezárás", back: "Vissza",
    startTitle: "Melyik városon javítsunk?", search: "Város neve", open: "Megnyitás", unknown: n => `Nincs ilyen város: ${n}`,
    countryLabel: "Magyarország térképe a választható városokkal. A városok a névmezőből is megnyithatók.",
    notReady: "Az első számítás 10–20 perc.", calculate: "Javaslatokat kérek", busy: n => `Most ${n} számítása fut.`,
    steps: ["Adatok", "Térkép", "Forgalomszámlálások", "Forgalombecslés", "Jelzőtervek és próba", "Átépítések és próba", "Megjelenítés"],
    failed: "A számítás megszakadt.", retry: "Újra",
    less: "kevesebb várakozás a szimulációban", none: "Ebben a napszakban nem javaslunk változtatást.",
    wave: n => `${n} lámpa összehangolása`, timing: "Zöldidők átállítása", stages: "Új zöld fázisok", stagesWhy: "Új, hogy melyik irányok kapnak egyszerre zöldet. Forgalomtechnikusnak kell ellenőriznie.", more: n => `Még ${n}`,
    price: n => `${n} helyen nő a várakozás`,
    waveCycle: (n, s) => `${n} lámpa, közös ${s} másodperces ritmusban.`,
    old: "Régi", new: "Új", oldNew: "Melyik beállítás látszik a térképen?", play: "Lejátszás", pause: "Szünet", build: "Átépítés", lights: "Zöldidők",
    cycle: "Ciklus", start: "Indulás a közös órán", unset: "nincs", clock: s => `${s}. mp`, starts: "indul:", green: "Zöldidők",
    sides: { n: "északról", ne: "északkeletről", e: "keletről", se: "délkeletről", s: "délről", sw: "délnyugatról", w: "nyugatról", nw: "északnyugatról" },
    ownLost: "Nincs többé külön zöldje: a szembejövőknek elsőbbségük van.", ownNew: "Külön zöldet kap.",
    onlyStart: "A zöldidők alig változnak. Az új az, hogy a lámpa a szomszédaihoz igazítva indul.",
    oldWhy: "Régi: jól beállított, de önálló lámpa. A mai valódi beállítást nem ismerjük.",
    through: "Végighaladva, pirosnál állva", towards: s => `${s} felé`, throughWhy: "Számítás egy szabadon haladó autóra. Ahol nő, ott a kanyarodók vagy a keresztutcák nyernek vele.", each: "Lámpánként",
    over: "Túlterhelt", overBy: p => p > 0 ? `${p}%-kal több autó jön, mint amennyi átfér.` : "Szinte nincs tartalék: egy kis többlettől is feltorlódik.",
    fix: "Mi segítene?", fixNote: "Ennyivel kevesebb itt a várakozás a szimulációban.", noFix: "Itt egyik átépítés sem segített eleget. A forgalmat kell másfelé vezetni.",
    arrows: s => `Más sávnyilak: ${s}`, lane: s => `Új sáv: ${s}`, ring: n => `Körforgalom, ${n} sáv`, paint: "csak festés", behind: n => `, a csomópont mögött is kell ${n} új sáv`, worse: (h, p) => `${h} viszont továbbtolódik a dugó: a város ${p}%-kal lassabb.`, fits: m => `${m} méter, a térkép szerint elfér`, across: m => `${m} méter átmérő, a térkép szerint elfér`,
    blocked: { house: "épület áll az útban", bridge: "híd van ott", water: "víz van ott", railway: "vasút van ott", wall: "fal áll az útban", road: "másik út fut mellette", junction: "túl közel a szomszéd csomópont" },
    noRoom: (what, why) => `${what}: nem fér el, ${why}.`, noLane: s => `Új sáv (${s})`,
    doubt: { road: "Bizonytalan: a becslés több autót ad, mint amennyi az ide vezető úton elfér. Építés előtt ellenőrizni kell.", estimate: "Bizonytalan: ha negyedével kevesebb az autó a becsültnél, itt nincs túlterhelés." },
    priceWhy: "Itt nő a várakozás, hogy máshol többel csökkenjen.",
    seconds: "mp", unnamed: "névtelen út", watch: "Megnézem", download: "Tervek letöltése (SUMO)", about: "Honnan tudjuk?",
    aboutList: (e, n) => ["A várakozást szimuláció méri, nem az utcán mértük.",
      "Ahhoz hasonlítunk, amikor minden lámpa jól van beállítva, de csak magában. A mai valódi beállításokat nem ismerjük.",
      "A javulás akkor igaz, ha minden terv együtt lép életbe.",
      "Az átépítésnél a helyet a térképen mértük. A telekhatárokat, fákat és közműveket nem ismerjük, ezért mérnöknek kell ellenőriznie.",
      `A forgalom becslés, ${n} hivatalos számlálóhelyhez igazítva.` + (e ? ` Egy utcán jellemzően ${e}%-ot téved.` : "")],
    mapLabel: n => `${n} térképe a becsült forgalommal és a jelzőlámpákkal`,
  },
  en: {
    language: "Language", hour: "Time of day", morning: "Morning", midday: "Midday", afternoon: "Afternoon", close: "Close", back: "Back",
    startTitle: "Which city shall we improve?", search: "Name of the city", open: "Open", unknown: n => `No such city: ${n}`,
    countryLabel: "Map of Hungary with the cities you can choose. They can also be opened from the name field.",
    notReady: "The first calculation takes 10 to 20 minutes.", calculate: "Get suggestions", busy: n => `${n} is being calculated now.`,
    steps: ["Data", "Map", "Traffic counts", "Traffic estimate", "Signal plans and test", "Rebuilding and test", "Display"],
    failed: "The calculation stopped.", retry: "Try again",
    less: "less waiting in simulation", none: "We suggest no change at this time of day.",
    wave: n => `Coordinate ${n} lights`, timing: "Change the green times", stages: "New green phases", stagesWhy: "Other directions get green together than before. A traffic engineer has to check this.", more: n => `${n} more`,
    price: n => `Waiting grows at ${n} ${n === 1 ? "place" : "places"}`,
    waveCycle: (n, s) => `${n} lights in one ${s}-second rhythm.`,
    old: "Old", new: "New", oldNew: "Which plan does the map show?", play: "Play", pause: "Pause", build: "Rebuilding", lights: "Green times",
    cycle: "Cycle", start: "Start on the shared clock", unset: "none", clock: s => `${s} s`, starts: "starts at", green: "Green times",
    sides: { n: "from the north", ne: "from the north-east", e: "from the east", se: "from the south-east", s: "from the south", sw: "from the south-west", w: "from the west", nw: "from the north-west" },
    ownLost: "No green of its own any more: oncoming traffic goes first.", ownNew: "Gets its own green.",
    onlyStart: "The green times hardly change. What is new is that the light starts in step with its neighbours.",
    oldWhy: "Old: a well-timed light, but on its own. Today's real settings are not known.",
    through: "Driving through, stopped at red", towards: s => `Towards ${s}`, throughWhy: "Calculated for one car on a free road. Where it grows, turning cars or side streets gain.", each: "Light by light",
    over: "Overloaded", overBy: p => p > 0 ? `${p}% more cars arrive than can pass.` : "Almost no reserve: a few more cars and it jams.",
    fix: "What would help?", fixNote: "How much less people wait here, in simulation.", noFix: "No rebuilding helped enough here. Traffic has to be led another way.",
    arrows: s => `Other lane arrows: ${s}`, lane: s => `New lane: ${s}`, ring: n => `Roundabout, ${n} ${n === 1 ? "lane" : "lanes"}`, paint: "only paint", behind: n => `, ${n} new ${n === 1 ? "lane" : "lanes"} behind the junction too`, worse: (h, p) => `${h}: the jam moves on, the town is ${p}% slower.`, fits: m => `${m} metres, fits on the map`, across: m => `${m} metres across, fits on the map`,
    blocked: { house: "a building is in the way", bridge: "there is a bridge", water: "there is water", railway: "there is a railway", wall: "a wall is in the way", road: "another road runs beside it", junction: "the next junction is too close" },
    noRoom: (what, why) => `${what}: no room, ${why}.`, noLane: s => `New lane (${s})`,
    doubt: { road: "Uncertain: the estimate has more cars than the road leading here can carry. Check before building.", estimate: "Uncertain: with a quarter fewer cars than estimated, nothing is overloaded here." },
    priceWhy: "Waiting grows here, so that it shrinks more elsewhere.",
    seconds: "s", unnamed: "unnamed road", watch: "Watch", download: "Download plans (SUMO)", about: "How do we know?",
    aboutList: (e, n) => ["Waiting is measured in a simulation, not on the street.",
      "We compare with lights that are each timed well, but only on their own. Today's real settings are not known.",
      "The gain holds when all plans are introduced together.",
      "Room for rebuilding is measured on the map. Property lines, trees and pipes are not known, so an engineer has to check.",
      `Traffic is an estimate, fitted to ${n} official counting stations.` + (e ? ` On one street it is typically ${e}% off.` : "")],
    mapLabel: n => `Map of ${n} with the estimated traffic and the traffic lights`,
  },
};

const BEST = 3;  // suggestions shown at first
const SPEED = 8;  // seconds of the signal plan in one second
const $ = id => document.getElementById(id);
let lang = localStorage.getItem("lang") || "hu", towns = [], town = null, chosen = null, all = false, hour = 0, waiting = null, view = null, country = null;
let leaving = null, flight = null, labels = 1;  // the town that is still seen while flying out; how clearly street names are seen
let plan = "new", clock = 0, playing = !matchMedia("(prefers-reduced-motion: reduce)").matches, ticking = false, lit = "";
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
/** Fills the card; a new subject starts at the top and fades in. */
function show(...parts) {
  const card = $("panel"), title = () => card.querySelector("h1")?.textContent, before = title(), y = card.scrollTop;
  card.replaceChildren(...parts.flat(Infinity).filter(Boolean));
  const same = title() === before;
  card.scrollTop = same ? y : 0;
  if (!same) card.animate?.([{ opacity: 0.2 }, { opacity: 1 }], 350);
}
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
/** {best: what to do, price: where waiting grows}; nothing to do where the plans do not help. */
function advice() {
  const list = town.suggestions[now()];
  return { best: helps() ? list.filter(s => s.kind === "wave" || s.kind === "timing") : [], price: helps() ? list.filter(s => s.kind === "price") : [] };
}
/** The junctions that are overloaded at this time of day, the worst first. */
const overloaded = () => town.rebuild.filter(r => r.hours.includes(now())).sort((a, b) => fullest(b.junction) - fullest(a.junction));
const fullest = i => Math.max(...town.junctions[i].plans[now()].busy);
const road = s => s || t("unnamed");
const partName = p => p.kind === "ring" ? t("ring", p.lanes) : t(p.kind, road(p.street));
const partSize = p => p.kind === "ring" ? t("across", p.across) : p.kind === "lane" ? t("fits", p.length) + (p.behind.length ? t("behind", p.behind.length) : "") : t("paint");

function townPanel() {
  const { best, price } = advice(), over = overloaded(), shown = all ? best : best.slice(0, BEST);
  const warning = (kind, list) => list.length ? el("li", null, el("button", { class: "warn", type: "button",
    onclick: () => choose({ kind, junctions: list.flatMap(s => s.junctions) }) }, icon("up"), el("span", null, t(kind, list.length)))) : null;
  show(back(() => location.hash = ""), el("h1", null, town.name),
    helps() ? [el("p", { class: "big" }, `${-Math.round(town.verdict[now()].percent)}%`), el("p", { class: "muted" }, t("less"))]
      : el("p", { style: "margin-top:14px" }, t("none")),
    over.length ? el("ul", { class: "places over" }, over.map(r => el("li", null, el("button", { type: "button", onclick: () => choose({ junctions: [r.junction] }) }, icon("full"),
      el("span", null, nameOf(town.junctions[r.junction]), el("small", null, t("over"), r.ideas.length ? " · " + partName(r.ideas[0].parts[0]) : "")))))) : null,
    el("ol", { class: "places" }, shown.map((s, i) => el("li", null, el("button", { type: "button", onclick: () => choose(s) }, el("b", null, i + 1),
      el("span", null, s.street || nameOf(town.junctions[s.junctions[0]]), el("small", null, s.kind === "wave" ? t("wave", s.junctions.length) : t(town.junctions[s.junctions[0]].new_stages ? "stages" : "timing"))),
      el("em", null, change(s.junctions))))),
      best.length > shown.length ? el("li", null, el("button", { type: "button", class: "muted", onclick: () => { all = true; panel(); } }, t("more", best.length - BEST))) : null,
      warning("price", price)),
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
  const over = only && overloaded().find(r => r.junction === junctions[0]);
  const why = kind === "price" ? t("priceWhy") : kind === "wave" ? t("waveCycle", junctions.length, cycle) : null;
  const lights = only?.signals && helps(), build = over && !(lights && chosen.lights);
  show(back(() => choose(chosen.from || null)), el("h1", null, only ? nameOf(only) : street || t(kind, junctions.length)),
    over && lights ? el("div", { class: "tabs" }, [false, true].map(x => el("button", { type: "button", "aria-pressed": String(x === !build),
      onclick: () => choose({ ...chosen, lights: x }) }, t(x ? "lights" : "build")))) : null,
    build ? rebuildPart(over) : helps() ? el("p", { class: "big", style: change(junctions)[0] === "+" ? "color:var(--bad)" : "" }, change(junctions)) : null,
    why && el("p", { style: "margin-top:14px" }, why),
    only && !helps() && !over ? el("p", { style: "margin-top:14px" }, t("none")) : null,
    only?.new_stages && helps() && !build ? el("p", { style: "margin-top:14px" }, t("stagesWhy")) : null,
    lights && !build ? lightsPart(only, p) : null,
    kind === "wave" && chosen.drives ? wavePart() : null,
    !only && kind !== "wave" ? el("ol", { class: "places" }, junctions.map(i => el("li", null, el("button", { type: "button", onclick: () => choose({ junctions: [i] }) },
      el("span", null, nameOf(town.junctions[i])))))) : null);
}

// ---------- Old and new plan ----------

const length = p => p.phases.reduce((s, [d]) => s + d, 0);
/** What the plan shows at this second of its cycle: one letter per link; G: green, g: green, but others go first. */
function stateAt(p, second) {
  let left = second % length(p);
  for (const [d, state] of p.phases) if ((left -= d) < 0) return state;
}
/** [[from, to]] in seconds, when all these links are green. */
function greens(p, links) {
  const out = [];
  let at = 0;
  for (const [d, state] of p.phases) {
    if (links.every(i => "Gg".includes(state[i]))) out.at(-1)?.[1] === at ? out.at(-1)[1] += d : out.push([at, at + d]);
    at += d;
  }
  return out;
}
const total = parts => parts.reduce((s, [a, b]) => s + b - a, 0);
const signals = () => town.junctions[chosen.junctions[0]].signals[now()];
const span = () => Math.max(length(signals().old), length(signals().new));
const lightsShown = () => Boolean(town && chosen?.junctions.length === 1 && helps() && town.junctions[chosen.junctions[0]].signals && (chosen.lights || !overloaded().some(r => r.junction === chosen.junctions[0])));

/** Old or new on the map, and play or pause. */
const player = () => el("div", { class: "player" }, el("div", { class: "tabs", role: "group", "aria-label": t("oldNew") }, ["old", "new"].map(x =>
  el("button", { type: "button", "aria-pressed": String(x === plan), onclick: () => { plan = x; panel(); } }, t(x)))),
  el("button", { class: "round", type: "button", title: t(playing ? "pause" : "play"), "aria-label": t(playing ? "pause" : "play"), onclick: () => { playing = !playing; panel(); } }, icon(playing ? "pause" : "play")));

/** The arrows of a road, as painted on it. */
function turnSign(turns) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), path = document.createElementNS(svg.namespaceURI, "path");
  svg.setAttribute("aria-hidden", "true");
  const y = turns.includes("s") ? 18 : 13;  // where the side arrows leave
  path.setAttribute("d", `M12 21V${y}` + turns.map(x => ({ s: `M12 ${y}V4m-3 4 3-4 3 4`, l: `M12 ${y}q0-4-7-4m3-3-3 3 3 3`, r: `M12 ${y}q0-4 7-4m-3-3 3 3-3 3` }[x])).join(""));
  svg.append(path);
  return svg;
}

/** When every direction has green, before and after. */
function lightsPart(j, p) {
  const s = signals(), wide = span(), change = (a, b) => a === b ? String(a) : `${a} → ${b}`;
  const own = (x, links) => x.phases.some(([, state]) => links.some(i => state[i] === "G"));
  const rows = j.moves.map(m => ({ ...m, old: greens(s.old, m.links), new: greens(s.new, m.links) }));
  const still = p.start && p.ordinary_cycle === p.cycle && !j.new_stages && rows.every(m => Math.abs(total(m.old) - total(m.new)) <= 2);
  const bar = (m, x) => el("div", { class: "bar " + x + (x === plan ? " on" : "") }, el("small", null, t(x)),
    el("div", { class: "track" }, Array.from({ length: Math.ceil(wide / length(s[x])) }, (_, n) => m[x].map(([a, b]) => [a + n * length(s[x]), Math.min(wide, b + n * length(s[x]))])).flat()
      .filter(([a, b]) => b > a).map(([a, b]) => el("i", { title: `${a}–${b} ${t("seconds")}`, style: `left:${100 * a / wide}%;width:${100 * (b - a) / wide}%` }))),
    el("span", null, `${total(m[x])} ${t("seconds")}`));
  return [player(),
    el("dl", { class: "facts" }, el("dt", null, t("cycle")), el("dd", null, `${change(p.ordinary_cycle, p.cycle)} ${t("seconds")}`), el("dt", null, t("start")), el("dd", null, `${t("unset")} → ${t("clock", p.start)}`)),
    still ? el("p", { style: "margin-top:14px" }, t("onlyStart")) : null,
    el("h2", null, t("green")),
    el("ol", { class: "moves" }, rows.map(m => el("li", null, el("p", null, turnSign(m.turns), el("span", null, road(m.road), " ", el("small", null, t("sides")[m.from]))),
      bar(m, "old"), bar(m, "new"),
      m.turns.includes("l") && own(s.old, m.links) !== own(s.new, m.links) ? el("small", { class: own(s.new, m.links) ? "" : "worse" }, t(own(s.new, m.links) ? "ownNew" : "ownLost")) : null))),
    el("p", { class: "muted", style: "margin-top:18px" }, t("oldWhy"))];
}

/** Seconds at red for a car that drives through all these lights, on average over an hour. */
function atRed(stops, x) {
  const plans = stops.map(s => town.junctions[s.junction].signals[now()][x]), parts = plans.map((p, n) => greens(p, stops[n].links));
  let sum = 0, cars = 0;
  for (let start = 0; start < 3600; start += 7) {
    let time = start, red = 0;
    stops.forEach((s, n) => {
      time += s.after;
      const all = length(plans[n]), at = (((time - plans[n].start) % all) + all) % all;
      const wait = parts[n].length ? Math.min(...parts[n].map(([a, b]) => at >= a && at < b ? 0 : (a - at + all) % all)) : 0;
      if (n) red += wait;
      time += wait;
    });
    sum += red;
    cars++;
  }
  return Math.round(sum / cars);
}

/** The lights of a green wave in the order of the street, and what a drive through them is like. */
function wavePart() {
  const drives = chosen.drives, order = [...new Set([...(drives[0] || []).map(s => s.junction), ...chosen.junctions])].filter(i => chosen.junctions.includes(i));
  return [drives.length ? [el("h2", null, t("through")), el("dl", { class: "facts" }, drives.map(d => {
    const [a, b] = [atRed(d, "old"), atRed(d, "new")];
    return [el("dt", null, t("towards", crossing(d.at(-1).junction))), el("dd", { class: b > a ? "worse" : "" }, `${a} → ${b} ${t("seconds")}`)];
  })), el("p", { class: "muted", style: "margin-top:8px" }, t("throughWhy"))] : null,
    el("h2", null, t("each")),
    el("ol", { class: "places" }, order.map(i => {
      const p = town.junctions[i].plans[now()];
      return el("li", null, el("button", { type: "button", onclick: () => choose({ junctions: [i], lights: true, from: chosen }) },
        el("span", null, crossing(i), el("small", null, `${t("cycle")} ${p.ordinary_cycle === p.cycle ? p.cycle : `${p.ordinary_cycle} → ${p.cycle}`} ${t("seconds")} · ${t("starts")} ${t("clock", p.start)}`)), el("em", { class: change([i])[0] === "+" ? "worse" : "" }, change([i]))));
    }))];
}
/** The other streets at this light, seen from the street of the green wave. */
const crossing = i => nameOf(town.junctions[i]).split(" / ").filter(n => n !== chosen.street).join(" / ") || nameOf(town.junctions[i]);

/** Moves the clock on; the map is drawn again only when a light changes. */
function tick(last) {
  ticking = true;
  requestAnimationFrame(time => {
    if (!lightsShown()) return ticking = false;
    if (playing) clock = (clock + Math.min(100, time - last) / 1000 * SPEED) % span();
    $("panel").style.setProperty("--clock", clock / span());
    if (!flight && stateAt(signals()[plan], clock) !== lit) draw();
    tick(time);
  });
}

/** Lanes with their arrows, as painted on the road; the new lane is green. */
function lanes(p) {
  const wide = 24, svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), all = [...p.layout].reverse();  // lane 0 is on the right
  svg.setAttribute("viewBox", `0 0 ${wide * all.length} 34`);
  svg.setAttribute("style", `width:${wide * all.length}px;height:34px`);
  svg.setAttribute("aria-hidden", "true");
  const line = (d, colour) => {
    const path = document.createElementNS(svg.namespaceURI, "path");
    path.setAttribute("d", d);
    path.setAttribute("stroke", colour);
    svg.append(path);
  };
  all.forEach((moves, n) => {
    const x = wide * n + wide / 2, ink = p.new === all.length - 1 - n || p.kind === "arrows" ? colour.ok : colour.muted;
    if (n) line(`M${wide * n} 2v5m0 5v5m0 5v5`, colour.muted);
    line(`M${x} 30V18`, ink);
    for (const m of moves) line({ s: `M${x} 18V5m-3 4 3-4 3 4`, l: `M${x} 18q0-5-7-5m3-3-3 3 3 3`, r: `M${x} 18q0-5 7-5m-3-3 3 3-3 3` }[p.turns[m]], ink);
  });
  return svg;
}

/** Why a junction is overloaded and what could be rebuilt there. */
function rebuildPart(r) {
  const shown = r.ideas[chosen.idea || 0];
  return [el("p", { class: "over" }, icon("full"), t("over")), el("p", { style: "margin-top:6px" }, t("overBy", Math.round(100 * fullest(r.junction)) - 100)),
    r.doubt && el("p", { class: "muted", style: "margin-top:10px" }, t("doubt")[r.doubt]),
    el("h2", null, t("fix")),
    r.ideas.length ? el("ol", { class: "places ideas" }, r.ideas.map((o, n) => el("li", null, el("button", { type: "button", "aria-pressed": String(o === shown),
      onclick: () => { chosen = { ...chosen, idea: n }; panel(); } },
      el("span", null, o.parts.map(p => [p.kind === "ring" ? icon("ring") : lanes(p), el("strong", null, partName(p)), el("small", null, partSize(p))]), Object.entries(o.worse).map(([h, p]) => el("small", { class: "worse" }, t("worse", t(h), p)))),
      el("em", null, `−${Math.round(100 * o.saved)}%`))))) : el("p", null, t("noFix")),
    r.ideas.length ? el("p", { class: "muted", style: "margin-top:10px" }, t("fixNote")) : null,
    ...r.no_room.map(n => el("p", { class: "muted", style: "margin-top:8px" }, t("noRoom", n.what === "ring" ? t("ring", n.lanes) : t("noLane", road(n.street)), t("blocked")[n.because])))];
}

function panel() {
  chosen ? placePanel() : townPanel();
  draw();
  if (lightsShown() && !ticking) tick(performance.now());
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
const css = getComputedStyle(document.documentElement), colour = Object.fromEntries(["street", "traffic", "ink", "muted", "ok", "bad", "wait", "ground", "paper"].map(n => [n, css.getPropertyValue("--" + n)]));

/** The map of Hungary; picked: the town to point out. */
function showCountry(picked) {
  const again = !town && view && chosen === (picked || null);
  if (town) {
    view = { scale: view.scale * 1000, x: town.place[0] + view.x / 1000, y: town.place[1] + view.y / 1000 };
    leaving = town;
  }
  town = null;
  chosen = picked || null;
  $("hour").hidden = true;
  canvas.setAttribute("aria-label", t("countryLabel"));
  if (!again) showAll(picked && [picked]);
  draw();
}

/** Moves the view there smoothly. While zooming, one point of the map stays where it is, so nothing swings around. */
function fly(to) {
  cancelAnimationFrame(flight);
  flight = null;
  const from = view;
  if (!from) return land(to);
  const [w, h] = size(), zoomed = Math.log(to.scale / from.scale), moved = Math.hypot(to.x - from.x, to.y - from.y) * from.scale / Math.hypot(w, h);
  if (Math.abs(zoomed) < 0.01 && moved < 0.01) return land(to);
  const ms = Math.min(1700, 600 + 260 * Math.abs(zoomed) + 300 * moved);
  let start = null;
  const frame = time => {
    start ??= time;
    const p = Math.min(1, (time - start) / ms), e = p < 0.5 ? 4 * p ** 3 : 1 - (2 - 2 * p) ** 3 / 2;
    if (p === 1) { land(to); return draw(); }
    const scale = from.scale * Math.exp(zoomed * e), rest = Math.abs(zoomed) < 0.05 ? 1 - e : (1 / scale - 1 / to.scale) / (1 / from.scale - 1 / to.scale);
    view = { scale, x: to.x + (from.x - to.x) * rest, y: to.y + (from.y - to.y) * rest };
    labels = Math.max(0, 1 - p * 8, p * 5 - 4);  // names would jump about on the way
    flight = requestAnimationFrame(frame);
    draw();
  };
  flight = requestAnimationFrame(frame);
}
function land(to) {
  flight = null;
  view = to;
  labels = 1;
  leaving = null;
}
/** The hand on the map is stronger than a flight. */
function stop() {
  cancelAnimationFrame(flight);
  land(view);
}

/** Fits these places into the part of the window that the card leaves free. */
function showAll(places) {
  places = places || (town ? town.junctions : country.places);
  const [w, h] = size(), wide = w > 860, left = wide ? 400 : 0, bottom = wide ? 70 : h * 0.52, top = wide ? 30 : 110;
  const xs = places.map(j => j.x), ys = places.map(j => j.y), edge = !town ? (places.length > 1 ? 15 : 45) : places.length > 1 ? 250 : lightsShown() ? 55 : 170;
  const x1 = Math.min(...xs) - edge, x2 = Math.max(...xs) + edge, y1 = Math.min(...ys) - edge, y2 = Math.max(...ys) + edge;
  const scale = Math.min((w - left) / (x2 - x1), (h - top - bottom) / (y2 - y1));
  fly({ scale, x: (x1 + x2) / 2 - (left + w) / 2 / scale, y: (y1 + y2) / 2 - (top + h - bottom) / 2 / scale });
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
  // The country far away and the town close by are one map: the one fades into the other.
  const near = town || leaving, metres = town ? view : { scale: s / 1000, x: (view.x - near?.place[0]) * 1000, y: (view.y - near?.place[1]) * 1000 };
  const closer = near ? between(metres.scale, 0.004, 0.02) : 0;
  if (closer < 1) layer(1 - closer, null, town ? { scale: s * 1000, x: town.place[0] + view.x / 1000, y: town.place[1] + view.y / 1000 } : view, () => drawCountry(w, view.scale));
  if (closer) layer(closer, near, metres, () => drawTown(w, h, view.scale));
}
/** 0 at a, 1 at b, evenly in steps of zooming. */
const between = (x, a, b) => Math.min(1, Math.max(0, Math.log(x / a) / Math.log(b / a)));
function layer(strength, place, seen, paint) {
  const before = [town, chosen, view];
  if (place !== town) chosen = null;
  [town, view, pen.globalAlpha] = [place, seen, strength];
  paint();
  [town, chosen, view] = before;
  pen.globalAlpha = 1;
}
/** Paints this more faintly. */
function faint(strength, paint) {
  const before = pen.globalAlpha;
  pen.globalAlpha *= strength;
  if (strength) paint();
  pen.globalAlpha = before;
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
    pen.strokeStyle = cars > 250 ? colour.traffic : colour.street;
    pen.lineWidth = Math.max(0.6, Math.min(1.4, s * 4) * (0.9 + cars / 300));
    pen.stroke();
  }
  const close = between(s, 1.1, 2);
  faint(close, () => drawRoad(s));
  const best = advice().best, marked = chosen ? [chosen] : all ? best : best.slice(0, BEST);
  pen.strokeStyle = colour.ok;
  pen.lineWidth = 7;
  pen.beginPath();
  for (const m of marked) if (m.line) trace(m.line, s);  // the street of a green wave, from its first to its last light
  pen.stroke();
  if (s > 0.2) faint(labels * between(s, 0.2, 0.25), () => names(w, h, s));
  if (lightsShown()) faint(close, () => drawLights(town.junctions[chosen.junctions[0]], s));
  const inside = new Set(marked.flatMap(m => m.junctions)), bad = chosen?.kind === "price";
  const signs = flight ? between(s, 0.03, 0.07) : 1;  // from far away they would lie on top of each other
  faint(signs * (1 - close), () => town.junctions.forEach((j, i) => dot(...at(j, s), inside.has(i) ? (chosen?.kind || !overloaded().some(r => r.junction === i) ? 7 : 0) : 4, inside.has(i) ? colour[bad ? "bad" : "ok"] : colour.muted, colour.ground, 2)));
  faint(signs, () => { if (!chosen) numbers(marked, s); });
  faint(signs, () => { for (const r of overloaded()) if (chosen?.junctions.length !== 1 || chosen.junctions[0] === r.junction && !lightsShown()) drawOverload(r, s); });
}

/** The road lane by lane, as it is seen from close by. */
function drawRoad(s) {
  const lanes = (width, ink) => {
    pen.beginPath();
    for (const line of town.surface.lanes) trace(line, s);
    pen.strokeStyle = ink;
    pen.lineWidth = width * s;
    pen.stroke();
  };
  pen.lineCap = "butt";
  lanes(3.7, colour.traffic);
  lanes(3, colour.street);
  pen.lineCap = "round";
  pen.beginPath();
  for (const shape of town.surface.middles) trace([...shape, shape[0]], s);
  pen.fillStyle = colour.street;
  pen.fill("nonzero");
}

/** The arrows that have green now, and the stop lines of the lanes that have to wait. */
function drawLights(j, s) {
  const state = lit = stateAt(j.signals[now()][plan], clock), stopped = new Map();
  const px = ([x, y]) => [(x - view.x) * s, (y - view.y) * s];
  for (const [i, a] of Object.entries(j.arrows)) {
    const lane = String(a.before), go = state[i] !== "r";
    stopped.set(lane, { line: a.before, light: go ? "go" : stopped.get(lane)?.light || "r" });
    if (!go) continue;
    const from = a.before.map(px), to = a.behind.map(px), p = from.at(-1), q = to[0], end = to.at(-1), d = way(from.at(-2), p), f = way(q, to[1]), cross = d[0] * f[1] - d[1] * f[0];
    const reach = Math.abs(cross) > 0.2 ? ((q[0] - p[0]) * f[1] - (q[1] - p[1]) * f[0]) / cross : -1, bend = reach > 0 ? [p[0] + d[0] * reach, p[1] + d[1] * reach] : [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2];
    pen.strokeStyle = colour[state[i] === "y" ? "wait" : "ok"];
    pen.lineWidth = Math.max(2.5, 0.75 * s);
    pen.beginPath();
    from.forEach(x => pen[x === from[0] ? "moveTo" : "lineTo"](...x));
    pen.quadraticCurveTo(...bend, ...q);
    to.slice(1).forEach(x => pen.lineTo(...x));
    const back = way(to.at(-2), end).map(x => x * 2 * s);
    pen.moveTo(end[0] - back[0] - back[1], end[1] - back[1] + back[0]);
    pen.lineTo(...end);
    pen.lineTo(end[0] - back[0] + back[1], end[1] - back[1] - back[0]);
    pen.stroke();
  }
  pen.strokeStyle = colour.bad;
  pen.lineWidth = Math.max(3, 1.1 * s);
  pen.lineCap = "butt";
  pen.beginPath();
  for (const { line, light } of stopped.values()) if (light === "r") {
    const at = px(line.at(-1)), d = way(px(line.at(-2)), at).map(x => x * 1.35 * s);
    pen.moveTo(at[0] - d[1], at[1] + d[0]);
    pen.lineTo(at[0] + d[1], at[1] - d[0]);
  }
  pen.stroke();
  pen.lineCap = "round";
}
/** The direction from a to b, one long. */
function way(a, b) {
  const d = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
  return [(b[0] - a[0]) / d, (b[1] - a[1]) / d];
}

/** The best suggestions, numbered as in the card. */
function numbers(marked, s) {
  pen.font = "500 15px 'Lampion Serif', serif";
  pen.textAlign = "center";
  marked.forEach((m, n) => {
    const js = m.junctions.map(i => town.junctions[i]).sort((a, b) => a.y - b.y), [x, y] = at(js[js.length >> 1], s);
    dot(x, y, 14, colour.ok, colour.ground, 3);
    pen.fillStyle = colour.paper;
    pen.fillText(n + 1, x, y + 5);
  });
}

/** The sign of an overloaded junction; close by, if it is chosen, what would be built there. */
function drawOverload(r, s) {
  const j = town.junctions[r.junction], [x, y] = at(j, s), idea = chosen?.junctions.length === 1 && r.ideas[chosen.idea || 0];
  for (const p of idea ? idea.parts : []) {
    pen.beginPath();
    if (p.kind === "ring") {
      const middle = at(p, s);
      pen.arc(...middle, p.across / 2 * s - 5, 0, 7);
      pen.lineWidth = 10;
    } else if (p.line) {
      trace(p.line, s);
      pen.lineWidth = 9;
    } else continue;
    pen.strokeStyle = colour.ok;
    pen.stroke();
  }
  if (idea) return;
  dot(x, y, 12, colour.bad, colour.ground, 3);
  pen.strokeStyle = colour.paper;
  pen.lineWidth = 2.4;
  pen.beginPath();
  pen.moveTo(x, y - 5.5);
  pen.lineTo(x, y + 1);
  pen.moveTo(x, y + 5);
  pen.lineTo(x, y + 5.1);
  pen.stroke();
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
  faint(labels, () => country.places.forEach((p, i) => {  // the biggest first, and only those: zooming in shows the names of more
    if (p !== chosen && !p.ready && p.residents * s * s < 330000) return;
    const [x1, y1, x2, y2] = taken[i], y = (y1 + y2) / 2, x = (x1 + x2) / 2, wide = pen.measureText(p.name).width;
    const spots = [[x2 + 5, y], [x1 - 5 - wide, y], [x - wide / 2, y2 + 11], [x - wide / 2, y1 - 11]].map(([a, b]) => [a, b - 8, a + wide, b + 8]);
    const box = spots.find(b => b[2] < w && !taken.some(o => b[0] < o[2] && b[2] > o[0] && b[1] < o[3] && b[3] > o[1]));
    if (!box) return;
    taken.push(box);
    write(p.name, box[0], box[1] + 13);
  }));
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
  stop();
  const [w, h] = size(), x = px ?? w / 2, y = py ?? h / 2, scale = Math.min(town ? 12 : 30, Math.max(town ? 0.02 : 0.5, view.scale * factor));
  view.x += x / view.scale - x / scale;
  view.y += y / view.scale - y / scale;
  view.scale = scale;
  draw();
}

let drag = null;
canvas.onpointerdown = e => { stop(); drag = { x: e.offsetX, y: e.offsetY, moved: 0 }; canvas.setPointerCapture(e.pointerId); };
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
  const next = await get("/api/town/" + slug);
  next.rebuild ||= [];  // towns calculated before there were rebuilding ideas
  if (view && !town) view = { scale: view.scale / 1000, x: (view.x - next.place[0]) * 1000, y: (view.y - next.place[1]) * 1000 };
  if (town && town.slug !== slug) view = null;
  town = next;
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
$("hour").onchange = e => {
  const lights = lightsShown();
  hour = Number(e.target.value);
  all = false;
  if (chosen) delete chosen.from;  // that street may need nothing at this time of day
  if (chosen?.junctions.length > 1) choose(null);
  else lights === lightsShown() ? panel() : choose(chosen);
};
window.onhashchange = route;

translate();
Promise.all([get("/api/towns"), get("/api/country"), document.fonts.load("16px 'Lampion Serif'")]).then(([list, map]) => {
  towns = list;
  country = { roads: map.roads, places: towns.map(x => Object.assign(x, { x: map.towns[x.slug][0], y: map.towns[x.slug][1] })) };
  $("town-names").replaceChildren(...towns.map(x => el("option", { value: x.name })));
  route();
});
