// Project Lampion UI prototype: language switch, network map, per-intersection what-if and report.
{
  const M = window.LAMPION_MODEL;
  const root = document.documentElement;
  const store = { get(k) { try { return JSON.parse(localStorage.getItem(k)); } catch (e) { return null; } }, set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* storage off */ } } };

  const EN = {
    skip: 'Skip to content', navLabel: 'Navigation', navBench: 'Workbench', navImport: 'Import', navReport: 'Report', langLabel: 'Language',
    planLabel: 'Signal plan', planCur: 'Current', planNew: 'Proposed', legend: 'Legend', lgFree: 'Free', lgBusy: 'Heavy', lgJam: 'Over capacity', lgWidth: 'Width: volume',
    mapLabel: 'Road network', mapCredit: 'Schematic, from the existing SUMO model', resTitle: 'Delay', unitSpv: 's/veh', chipCalc: 'Webster formula', perArm: 'By approach',
    chipModel: 'Estimated: existing model', trafficTitle: 'Traffic', reset: 'Reset', colArm: 'Approach', colVol: 'Veh/h', colSat: 'Saturation', from: 'from', over: 'over',
    limits: 'Cycle: 60 to 120 s. Yellow: 3 s. Pedestrians: min. 15 s.', offTitle: 'No signal plan', offText: 'Flashing yellow in the model.', offAction: 'Add signal plan',
    simTitle: 'Simulation', simIdle: 'Not run.', simLoading: 'Running…', chipSim: 'Simulated', simDone: 'Done.', simError: 'SUMO did not start: SUMO_HOME is missing.', simEmpty: 'No map.',
    run: 'Run', protoNote: 'Prototype', ssIdle: 'Not run', ssLoading: 'Running', ssDone: 'Done', ssError: 'Error', ssEmpty: 'Empty', keep: 'No change: the current plan fits.',
    phase: 'Phase', unitS: 's',
    // report
    repTitle: 'Signal plan proposal', repStatus: 'Draft', repChanges: 'Changes', repImpact: 'Impact', repTrust: 'Reliability', repMethod: 'Calculation method', repNext: 'Next steps',
    kCycle: 'Cycle', kDelay: 'Delay', thPhase: 'Phase', thNow: 'Current', thNew: 'Proposed', thDiff: 'Change', thInter: 'Yellow', thArm: 'Approach',
    trVol: 'Measured traffic', trPlan: 'Signal plan', trSim: 'Simulation', trVolV: 'none, model estimate', trPlanV: 'from the existing model', trSimV: 'not run',
    meth1: 'Webster formula: cycle time and green split from the load of each approach.', meth2: 'Fine-tuning in steps of a few seconds while the average delay drops; never worse than the current plan.', meth3: 'Delay per vehicle: Webster delay formula. SUMO simulation checks the network vehicle by vehicle.',
    next1: 'Video count at this intersection, morning peak, 15 minutes.', next2: 'Live speeds from TomTom for one week on the approaches.', next3: 'Current signal plans from the city, by public-data request.',
    exportPdf: 'PDF', shareLink: 'Copy link', noPlanRep: 'This intersection has no signal plan in the model.',
    // import
    impTitle: 'Import', stArea: 'Area', stTraffic: 'Traffic', stLights: 'Signals', stCheck: 'Check', search: 'Place', searchBtn: 'Search', factArea: 'Area', factLights: 'Signals', factRoads: 'Roads',
    include: 'Include', incPeds: 'Pedestrians', incBus: 'Buses', incBikes: 'Cyclists', srcTitle: 'Sources', covTitle: 'Coverage', covNone: '0 of 4 intersections measured.', covJ: 'Intersection', covStatus: 'Status', noData: 'Estimate', next: 'Next',
    s1t: 'TomTom live speeds', s1p: 'Speed and confidence per road section. 20,000 requests a month free.', s1b: 'API key',
    s2t: 'Video count', s2p: 'Vehicles and turns per intersection. The only free source of volumes.', s2b: 'Upload',
    s3t: 'Magyar Közút counts', s3p: 'Daily totals on national roads, yearly.', s3b: 'Load',
    s4t: 'HERE live speeds', s4p: 'Second opinion on speeds. Card needed for the free plan.', s4b: 'API key',
    s5t: 'Estimate', s5p: 'From the road network. For trying things out.', s5b: 'Generate',
    tSpeed: 'speed', tVol: 'volume', tLive: 'live', tYear: 'yearly', tBest: 'recommended', tEst: 'estimate'
  };

  let lang = store.get('lampion-lang') === 'en' ? 'en' : 'hu';
  const t = (k, hu) => (lang === 'en' && EN[k]) ? EN[k] : hu;
  const fmt = (n, d = 0) => n.toLocaleString(lang === 'en' ? 'en-GB' : 'hu-HU', { minimumFractionDigits: d, maximumFractionDigits: d });
  const sign = (n) => (n > 0 ? '+' : '') + fmt(n);
  const $ = (s) => document.querySelector(s);
  const out = (k, v) => document.querySelectorAll(`[data-out="${k}"]`).forEach((el) => { el.textContent = v; });
  const fromName = (a) => (lang === 'en' ? `${t('from', 'from')} ${a.from}` : `${a.from} felől`);
  const huText = [...document.querySelectorAll('[data-i18n]')].map((el) => [el, el.textContent]);
  const huAria = [...document.querySelectorAll('[data-i18n-aria]')].map((el) => [el, el.getAttribute('aria-label')]);

  /* ---------- Model: Webster cycle and delay, per intersection ---------- */
  const SAT = 1800; // vehicles per hour of green per lane
  const volumes = store.get('lampion-volumes') || {};
  const q = (a) => volumes[a.edge] ?? a.q;
  const cap = (a) => SAT * Math.min(a.lanes, 2);
  const minGreen = (s) => (s.peds ? 15 : 8);
  const cycleOf = (j, g) => g.reduce((s, v) => s + v, 0) + j.stages.reduce((s, st) => s + st.intergreen, 0);

  function evaluate(j, g) {
    const C = cycleOf(j, g);
    const per = j.arms.filter((a) => a.stage !== null).map((a) => {
      const lam = g[a.stage] / C, c = lam * cap(a), x = q(a) / c, T = 0.25;
      const d1 = (C * (1 - lam) ** 2) / (2 * (1 - lam * Math.min(x, 1)));
      const d2 = 900 * T * ((x - 1) + Math.sqrt((x - 1) ** 2 + (4 * x) / (c * T)));
      return { arm: a, d: d1 + d2, x };
    });
    const tot = per.reduce((s, r) => s + q(r.arm), 0) || 1;
    return { C, per, avg: per.reduce((s, r) => s + r.d * q(r.arm), 0) / tot };
  }

  function propose(j) {
    const cur = j.stages.map((s) => s.green);
    const y = j.stages.map((s, k) => Math.max(0, ...j.arms.filter((a) => a.stage === k).map((a) => q(a) / cap(a))));
    const Y = y.reduce((s, v) => s + v, 0);
    const I = j.stages.reduce((s, st) => s + st.intergreen, 0);
    const L = j.stages.reduce((s, st) => s + st.intergreen + 2, 0);
    const C = Math.min(120, Math.max(60, Y > 0 && Y < 0.95 ? (1.5 * L + 5) / (1 - Y) : 120));
    const ok = (g) => g.every((v, k) => v >= minGreen(j.stages[k])) && cycleOf(j, g) >= 60 && cycleOf(j, g) <= 120;
    const webster = j.stages.map((s, k) => Math.max(minGreen(s), Math.round((C - I) * (Y ? y[k] / Y : 1 / y.length))));
    let g = ok(cur) && evaluate(j, cur).avg <= evaluate(j, webster).avg ? [...cur] : webster;
    let best = evaluate(j, g).avg;
    for (let more = true, n = 0; more && n < 300; n++) {
      more = false;
      for (let k = 0; k < g.length; k++) for (const step of [-3, -1, 1, 3]) {
        const c = g.map((v, i) => (i === k ? v + step : v));
        if (!ok(c)) continue;
        const a = evaluate(j, c).avg;
        if (a < best - 1e-9) { g = c; best = a; more = true; }
      }
    }
    return g;
  }

  /* ---------- Selection ---------- */
  const controlled = M.junctions;
  const byId = (id) => controlled.find((j) => j.id === id);
  let sel = byId(location.hash.slice(1)) || byId(store.get('lampion-junction')) || controlled[0];
  let mapPlan = 'cur';
  function select(id) { const j = byId(id); if (!j) return; sel = j; store.set('lampion-junction', j.id); if (location.hash !== `#${j.id}`) history.replaceState(null, '', `#${j.id}`); render(); }
  window.addEventListener('hashchange', () => select(location.hash.slice(1)));

  /* ---------- Map ---------- */
  const svg = $('[data-map]');
  const NS = 'http://www.w3.org/2000/svg';
  const el = (name, attrs, parent) => { const n = document.createElementNS(NS, name); Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, v)); parent?.append(n); return n; };
  const P = (n) => [n.y, -n.x]; // the network runs north-south; lay it on its side to fit the panel
  function buildMap() {
    if (!svg) return;
    const pts = Object.values(M.nodes).map(P);
    const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]), pad = 70;
    svg.setAttribute('viewBox', `${Math.min(...xs) - pad} ${Math.min(...ys) - pad * 1.6} ${Math.max(...xs) - Math.min(...xs) + pad * 2} ${Math.max(...ys) - Math.min(...ys) + pad * 3.2}`);
    svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
    M.edges.forEach((e) => { const [a, b] = [P(M.nodes[e.from]), P(M.nodes[e.to])]; e.path = el('path', { class: 'road road--free', d: `M${a[0]} ${a[1]} L${b[0]} ${b[1]}`, 'stroke-width': (2 + e.q / 220).toFixed(1) }, svg); });
    Object.values(M.nodes).forEach((n) => {
      if (!n.name) return;
      // push the label away from the nearest signal, along the road
      const [x, y] = P(n);
      const near = controlled.map(P).sort((a, b) => Math.hypot(a[0] - x, a[1] - y) - Math.hypot(b[0] - x, b[1] - y))[0];
      const len = Math.hypot(x - near[0], y - near[1]) || 1;
      el('text', { class: 'place-label', x: x + (x - near[0]) / len * 34, y: y + (y - near[1]) / len * 34 + 5, 'text-anchor': 'middle' }, svg).textContent = n.name;
    });
    controlled.forEach((j, i) => {
      const [x, y] = P(j);
      const a = el('a', { href: `#${j.id}`, class: 'node-hit', 'aria-label': j.name }, svg);
      a.addEventListener('click', (ev) => { ev.preventDefault(); select(j.id); });
      j.dot = el('circle', { class: `node${j.stages.length ? '' : ' node--off'}`, cx: x, cy: y, r: 11 }, a);
      el('circle', { cx: x, cy: y, r: 24, fill: 'transparent' }, a);
      const lines = j.name.split(' / ');
      const ty = i % 2 ? y - 22 - (lines.length - 1) * 18 : y + 34;
      const label = el('text', { class: 'jn-label', x, y: ty, 'text-anchor': 'middle' }, a);
      lines.forEach((l, k) => { el('tspan', { x, dy: k ? 18 : 0 }, label).textContent = l; });
    });
  }

  /* ---------- Rendering ---------- */
  function drawCycle(box, j, g) {
    if (!box) return;
    const parts = [];
    j.stages.forEach((s, k) => { parts.push([g[k], `g${(k % 3) + 1}`, String(g[k])]); parts.push([s.intergreen, 'y', '']); });
    box.replaceChildren(...parts.map(([d, cls, txt]) => { const s = document.createElement('span'); s.className = `cycle__seg cycle__seg--${cls}`; s.style.flexGrow = d; s.textContent = txt; return s; }));
    box.setAttribute('aria-label', `${t('planLabel', 'Jelzőterv')}: ${g.join(', ')} ${t('unitS', 'mp')}`);
  }

  let armRows = [];
  function buildArms() {
    const body = $('[data-arms]');
    if (!body) return;
    armRows = sel.arms.map((a) => {
      const tr = document.createElement('tr');
      tr.innerHTML = '<th scope="row"></th><td><div class="vol"><input type="range" min="0" max="2000" step="10"><input type="number" min="0" max="3000" step="10" inputmode="numeric"></div></td><td class="num"><span class="sat fig"></span></td>';
      const [range, num] = tr.querySelectorAll('input');
      num.name = `q-${a.edge}`;
      const set = (v) => { volumes[a.edge] = Math.max(0, Math.min(3000, Math.round(Number(v) || 0))); if (volumes[a.edge] === a.q) delete volumes[a.edge]; store.set('lampion-volumes', volumes); render(); };
      range.addEventListener('input', () => set(range.value));
      num.addEventListener('change', () => set(num.value));
      return { a, tr, range, num };
    });
    body.replaceChildren(...armRows.map((r) => r.tr));
  }

  let built = null;
  function render() {
    root.lang = lang;
    huText.forEach(([n, hu]) => { n.textContent = t(n.dataset.i18n, hu); });
    huAria.forEach(([n, hu]) => n.setAttribute('aria-label', t(n.dataset.i18nAria, hu)));
    if (built !== sel.id) { buildArms(); built = sel.id; }
    const j = sel, on = j.stages.length > 0;
    out('jName', j.name); out('jId', j.id);
    document.querySelectorAll('[data-plan-section]').forEach((n) => { n.hidden = !on; });
    document.querySelectorAll('[data-off-section]').forEach((n) => { n.hidden = on; });
    controlled.forEach((k) => k.dot?.classList.toggle('node--selected', k === j));

    const cur = on ? evaluate(j, j.stages.map((s) => s.green)) : null;
    const g = on ? propose(j) : null;
    const nxt = on ? evaluate(j, g) : null;

    armRows.forEach((r) => {
      const v = q(r.a), res = cur?.per.find((p) => p.arm === r.a);
      r.tr.children[0].textContent = fromName(r.a);
      r.range.value = v; r.num.value = v;
      r.range.setAttribute('aria-label', `${fromName(r.a)}, ${t('colVol', 'jármű/óra')}`);
      r.num.setAttribute('aria-label', `${fromName(r.a)}, ${t('colVol', 'jármű/óra')}`);
      r.num.classList.toggle('is-edited', v !== r.a.q);
      const sat = r.tr.querySelector('.sat');
      sat.textContent = res ? (res.x >= 1 ? `${fmt(res.x, 2)} ${t('over', 'túl')}` : fmt(res.x, 2)) : '';
      sat.classList.toggle('sat--over', !!res && res.x >= 1);
    });

    if (on) {
      const pct = Math.round((nxt.avg / cur.avg - 1) * 100);
      out('dCur', fmt(cur.avg, 1)); out('dNew', fmt(nxt.avg, 1));
      document.querySelectorAll('[data-out="dDelta"]').forEach((n) => { n.textContent = `${sign(pct)}%`; n.className = `fig ${pct < 0 ? 'delta--good' : ''}`; });
      out('cCur', `${cur.C} ${t('unitS', 'mp')}`); out('cNew', `${nxt.C} ${t('unitS', 'mp')}`);
      drawCycle($('[data-cycle="cur"]'), j, j.stages.map((s) => s.green));
      drawCycle($('[data-cycle="new"]'), j, g);
      const moves = g.map((v, k) => v - j.stages[k].green);
      const k = moves.reduce((b, m, i) => (Math.abs(m) > Math.abs(moves[b]) ? i : b), 0);
      out('why', moves[k] === 0 ? t('keep', 'Nincs változás: a jelenlegi terv megfelel.')
        : lang === 'en' ? `Phase ${k + 1}: ${sign(moves[k])} s green` : `${k + 1}. fázis: ${sign(moves[k])} mp zöld`);
      const bars = $('[data-bars]');
      if (bars) {
        const max = Math.max(1, ...cur.per.map((r) => Math.min(r.d, 300)), ...nxt.per.map((r) => Math.min(r.d, 300)));
        bars.replaceChildren(...cur.per.map((r, i) => {
          const li = document.createElement('li');
          li.innerHTML = '<span></span><span class="bars__track" aria-hidden="true"><i class="bars__bar bars__bar--was"></i><i class="bars__bar bars__bar--now"></i></span><span class="bars__val fig"></span>';
          li.children[0].textContent = r.arm.from;
          const [was, now] = li.querySelectorAll('i');
          was.style.width = now.style.width = '100%';
          was.style.transform = `scaleX(${Math.min(r.d, 300) / max})`;
          now.style.transform = `scaleX(${Math.min(nxt.per[i].d, 300) / max})`;
          li.children[2].textContent = `${fmt(r.d)} → ${fmt(nxt.per[i].d)}`;
          return li;
        }));
      }
    } else {
      ['dCur', 'dNew', 'dDelta', 'cCur', 'cNew', 'why'].forEach((k) => out(k, ''));
      $('[data-bars]')?.replaceChildren();
    }

    // Map colours: each approach by its saturation under the plan shown, for every intersection.
    M.edges.forEach((e) => { if (!e.path) return; e.path.classList.remove('road--busy', 'road--jam'); e.path.classList.add('road--free'); });
    controlled.filter((k) => k.stages.length).forEach((k) => {
      const res = evaluate(k, mapPlan === 'cur' ? k.stages.map((s) => s.green) : propose(k));
      res.per.forEach((r) => {
        const e = M.edges.find((x) => x.ids.includes(r.arm.edge));
        if (!e?.path) return;
        const cls = r.x >= 1 ? 'road--jam' : r.x >= 0.75 ? 'road--busy' : null;
        if (cls && !e.path.classList.contains('road--jam')) { e.path.classList.remove('road--free', 'road--busy'); e.path.classList.add(cls); }
      });
    });

    renderReport(j, on, cur, g, nxt);
  }

  /* ---------- Report ---------- */
  function renderReport(j, on, cur, g, nxt) {
    const rep = $('[data-report]');
    if (!rep) return;
    out('rName', j.name);
    rep.querySelectorAll('[data-needs-plan]').forEach((n) => { n.hidden = !on; });
    rep.querySelectorAll('[data-no-plan]').forEach((n) => { n.hidden = on; });
    if (!on) return;
    out('kCycle', `${cur.C} → ${nxt.C} ${t('unitS', 'mp')}`);
    out('kDelay', `${fmt(cur.avg, 1)} → ${fmt(nxt.avg, 1)} ${t('unitSpv', 'mp/jármű')}`);
    const rows = (sel, list) => { const b = $(sel); if (b) b.replaceChildren(...list.map((cells) => { const tr = document.createElement('tr'); cells.forEach((c, i) => { const td = document.createElement(i ? 'td' : 'th'); if (!i) td.scope = 'row'; else td.className = 'num fig'; td.textContent = c; tr.append(td); }); return tr; })); };
    rows('[data-changes]', [
      ...j.stages.map((s, k) => [lang === 'en' ? `Phase ${k + 1}` : `${k + 1}. fázis`, s.green, g[k], sign(g[k] - s.green)]),
      [t('thInter', 'Sárga'), j.stages.reduce((s, x) => s + x.intergreen, 0), j.stages.reduce((s, x) => s + x.intergreen, 0), '0'],
      [t('kCycle', 'Ciklus'), cur.C, nxt.C, sign(nxt.C - cur.C)]
    ]);
    rows('[data-impact]', cur.per.map((r, i) => [fromName(r.arm), `${fmt(r.d)} ${t('unitS', 'mp')}`, `${fmt(nxt.per[i].d)} ${t('unitS', 'mp')}`]));
  }

  /* ---------- Controls ---------- */
  document.querySelectorAll('[data-lang-switch] input').forEach((i) => { i.checked = i.value === lang; i.addEventListener('change', () => { lang = i.value; store.set('lampion-lang', lang); render(); }); });
  document.querySelectorAll('[data-plan-switch] input').forEach((i) => i.addEventListener('change', () => { mapPlan = i.value; render(); }));
  $('[data-reset]')?.addEventListener('click', () => { sel.arms.forEach((a) => delete volumes[a.edge]); store.set('lampion-volumes', volumes); render(); });
  const sim = $('#sim');
  const setSim = (s) => { if (!sim) return; sim.querySelectorAll('[data-when]').forEach((n) => { n.hidden = n.dataset.when !== s; }); document.querySelectorAll('[data-state-switch] input').forEach((i) => { i.checked = i.value === s; }); const run = $('[data-run]'); if (run) { run.disabled = s === 'empty'; run.setAttribute('aria-busy', String(s === 'loading')); } };
  document.querySelectorAll('[data-state-switch] input').forEach((i) => i.addEventListener('change', () => setSim(i.value)));
  $('[data-run]')?.addEventListener('click', () => { setSim('loading'); setTimeout(() => setSim('done'), 1600); });

  buildMap();
  render();
}
