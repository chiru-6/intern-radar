// Intern Radar dashboard. Plain JS + SVG, no build step.
"use strict";

const CATEGORIES = ["Software", "AI/ML/Data", "Hardware", "Product", "Quant", "Other"];
const SERIES = Object.fromEntries(CATEGORIES.map((c, i) => [c, `var(--series-${i + 1})`]));
const SPONSOR = {
  sponsorship_available: { label: "Offers sponsorship", color: "var(--good)", icon: "✓" },
  unknown: { label: "Not stated", color: "var(--neutral)", icon: "–" },
  no_sponsorship: { label: "No sponsorship", color: "var(--serious)", icon: "✕" },
  citizenship_required: { label: "US citizens only", color: "var(--critical)", icon: "⚑" },
};
const PAGE_SIZE = 50;
const NS = "http://www.w3.org/2000/svg";

const state = { category: "All", us: true, summer: false, masters: false, sponsor: false, q: "", page: 0 };
let DATA = null;

// ------------------------------------------------------------------ helpers
const $ = (s) => document.querySelector(s);
const fmt = (n) => (n == null ? "–" : Number(n).toLocaleString("en-US"));
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

function el(tag, attrs = {}, parent) {
  const node = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) if (v != null) node.setAttribute(k, v);
  if (parent) parent.appendChild(node);
  return node;
}

function svg(container, width, height) {
  container.innerHTML = "";
  const s = el("svg", { viewBox: `0 0 ${width} ${height}`, role: "img" });
  container.appendChild(s);
  return s;
}

function empty(container, message) {
  container.innerHTML = `<div class="empty">${esc(message)}</div>`;
}

// Bar with a 4px rounded data end, square at the baseline.
function barPath(x, y, w, h, horizontal = true) {
  const r = Math.min(4, horizontal ? w / 2 : h / 2, horizontal ? h / 2 : w / 2);
  if (w <= 0 || h <= 0) return "";
  if (horizontal) return `M${x},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h - r}Q${x + w},${y + h} ${x + w - r},${y + h}H${x}Z`;
  return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`;
}

const tip = {
  node: null,
  show(evt, html) {
    this.node ??= $("#tooltip");
    this.node.innerHTML = html;
    this.node.hidden = false;
    const pad = 14, r = this.node.getBoundingClientRect();
    let x = evt.clientX + pad, y = evt.clientY + pad;
    if (x + r.width > innerWidth - 8) x = evt.clientX - r.width - pad;
    if (y + r.height > innerHeight - 8) y = evt.clientY - r.height - pad;
    this.node.style.left = `${x}px`;
    this.node.style.top = `${y}px`;
  },
  hide() { if (this.node) this.node.hidden = true; },
};

function hover(node, html) {
  node.addEventListener("mousemove", (e) => tip.show(e, typeof html === "function" ? html() : html));
  node.addEventListener("mouseleave", () => tip.hide());
}

function niceMax(v) {
  if (v <= 0) return 1;
  const p = 10 ** Math.floor(Math.log10(v));
  return [1, 2, 2.5, 5, 10].map((m) => m * p).find((m) => m >= v);
}

// ---------------------------------------------------------- chart: h-bars
function hbars(container, rows, { valueKey = "value", labelKey = "label", color = "var(--seq)", fmtValue = fmt, tooltip, max } = {}) {
  if (!rows.length) return empty(container, "No postings match these filters.");
  const W = Math.max(container.clientWidth, 320), rowH = 24, labelW = Math.min(170, W * 0.38), valueW = 52;
  const H = rows.length * rowH + 4;
  const s = svg(container, W, H);
  const top = max ?? Math.max(...rows.map((r) => r[valueKey]));
  const plotW = W - labelW - valueW;
  rows.forEach((r, i) => {
    const y = i * rowH;
    const g = el("g", { class: "bar-row" }, s);
    const label = el("text", { x: labelW - 8, y: y + rowH / 2 + 4, "text-anchor": "end", class: "label" }, g);
    const name = String(r[labelKey]);
    label.textContent = name.length > 24 ? name.slice(0, 23) + "…" : name;
    const w = Math.max(2, (r[valueKey] / top) * plotW);
    el("path", { d: barPath(labelW, y + 5, w, rowH - 10), fill: typeof color === "function" ? color(r) : color, class: "bar" }, g);
    const v = el("text", { x: labelW + w + 6, y: y + rowH / 2 + 4 }, g);
    v.textContent = fmtValue(r[valueKey]);
    const hit = el("rect", { x: 0, y, width: W, height: rowH, class: "hit" }, g);
    g.insertBefore(hit, g.firstChild);
    hover(g, tooltip ? tooltip(r) : `<b>${esc(name)}</b><br>${fmtValue(r[valueKey])}`);
  });
}

// ----------------------------------------------------- chart: weekly stack
function weekly(container, rows, category) {
  const cats = category === "All" ? CATEGORIES : [category];
  const weeks = [...new Set(rows.map((r) => r.week_start))].sort();
  if (!weeks.length) return empty(container, "No data yet.");
  const byWeek = Object.fromEntries(weeks.map((w) => [w, {}]));
  rows.forEach((r) => { byWeek[r.week_start][r.category] = r.new_postings; });

  $("#weekly-legend").innerHTML = cats.map((c) => `<span><i class="swatch" style="background:${SERIES[c]}"></i>${esc(c)}</span>`).join("");

  const W = Math.max(container.clientWidth, 320), H = 240, m = { l: 40, r: 8, t: 8, b: 24 };
  const s = svg(container, W, H);
  const totals = weeks.map((w) => cats.reduce((a, c) => a + (byWeek[w][c] || 0), 0));
  const yMax = niceMax(Math.max(...totals));
  const y = (v) => m.t + (H - m.t - m.b) * (1 - v / yMax);
  const grid = el("g", { class: "grid" }, s);
  for (let i = 0; i <= 4; i++) {
    const v = (yMax / 4) * i;
    el("line", { x1: m.l, x2: W - m.r, y1: y(v), y2: y(v) }, grid);
    const t = el("text", { x: m.l - 6, y: y(v) + 4, "text-anchor": "end" }, s);
    t.textContent = fmt(v);
  }
  const band = (W - m.l - m.r) / weeks.length, bw = Math.max(3, band - 3);
  weeks.forEach((w, i) => {
    const x = m.l + i * band + (band - bw) / 2;
    let acc = 0;
    const g = el("g", {}, s);
    el("rect", { x: m.l + i * band, y: m.t, width: band, height: H - m.t - m.b, class: "hit" }, g);
    cats.forEach((c, ci) => {
      const v = byWeek[w][c] || 0;
      if (!v) return;
      const y0 = y(acc), y1 = y(acc + v);
      const isTop = cats.slice(ci + 1).every((c2) => !(byWeek[w][c2] || 0));
      const h = Math.max(0, y0 - y1 - (acc > 0 ? 2 : 0)); // 2px surface gap between segments
      el("path", { d: isTop ? barPath(x, y1, bw, h, false) : `M${x},${y1}h${bw}v${h}h${-bw}Z`, fill: SERIES[c] }, g);
      acc += v;
    });
    if (i % Math.ceil(weeks.length / 8) === 0) {
      const t = el("text", { x: x + bw / 2, y: H - 6, "text-anchor": "middle" }, s);
      t.textContent = new Date(w + "T00:00").toLocaleDateString("en-US", { month: "short", day: "numeric" });
    }
    hover(g, () => {
      const parts = cats.filter((c) => byWeek[w][c]).map((c) =>
        `<div class="t-row"><span><i class="swatch" style="background:${SERIES[c]}"></i> ${esc(c)}</span><b>${fmt(byWeek[w][c])}</b></div>`).join("");
      return `<b>Week of ${new Date(w + "T00:00").toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" })}</b>${parts}<div class="t-row"><span>Total</span><b>${fmt(totals[i])}</b></div>`;
    });
  });
  el("line", { x1: m.l, x2: W - m.r, y1: y(0), y2: y(0), class: "axis" }, s);
}

// ------------------------------------------------------- chart: pay ranges
function pay(container, rows, category) {
  rows = rows.filter((r) => r.postings_with_pay > 0 && r.category !== "All" && (category === "All" || r.category === category));
  if (!rows.length) {
    $("#pay-note").textContent = "Pay comes from full job descriptions (Greenhouse and Lever boards).";
    return empty(container, "No pay ranges yet for this selection. They fill in from the daily scheduled run.");
  }
  rows.sort((a, b) => CATEGORIES.indexOf(a.category) - CATEGORIES.indexOf(b.category));
  const W = Math.max(container.clientWidth, 320), rowH = 30, labelW = 96, m = { r: 16, b: 22 };
  const H = rows.length * rowH + m.b;
  const s = svg(container, W, H);
  const lo = Math.floor(Math.min(...rows.map((r) => r.p10_hourly)) / 10) * 10;
  const hi = Math.ceil(Math.max(...rows.map((r) => r.p90_hourly)) / 10) * 10;
  const x = (v) => labelW + ((v - lo) / Math.max(1, hi - lo)) * (W - labelW - m.r);
  const grid = el("g", { class: "grid" }, s);
  for (let v = lo; v <= hi; v += Math.max(5, Math.round((hi - lo) / 50) * 10)) {
    el("line", { x1: x(v), x2: x(v), y1: 0, y2: H - m.b }, grid);
    const t = el("text", { x: x(v), y: H - 6, "text-anchor": "middle" }, s);
    t.textContent = `$${v}`;
  }
  rows.forEach((r, i) => {
    const y = i * rowH, c = SERIES[r.category] || "var(--seq)";
    const g = el("g", {}, s);
    el("rect", { x: 0, y, width: W, height: rowH, class: "hit" }, g);
    const t = el("text", { x: labelW - 8, y: y + rowH / 2 + 4, "text-anchor": "end", class: "label" }, g);
    t.textContent = r.category;
    el("line", { x1: x(r.p10_hourly), x2: x(r.p90_hourly), y1: y + rowH / 2, y2: y + rowH / 2, stroke: c, "stroke-width": 2, opacity: 0.5 }, g);
    el("rect", { x: x(r.p25_hourly), y: y + 8, width: Math.max(2, x(r.p75_hourly) - x(r.p25_hourly)), height: rowH - 16, rx: 4, fill: c }, g);
    el("rect", { x: x(r.median_hourly) - 1.5, y: y + 4, width: 3, height: rowH - 8, fill: "var(--text-primary)", stroke: "var(--surface-1)", "stroke-width": 2 }, g);
    hover(g, `<b>${esc(r.category)}</b> · ${fmt(r.postings_with_pay)} postings<br>Median $${r.median_hourly}/hr<br>Middle 50%: $${r.p25_hourly}–$${r.p75_hourly}<br>10th–90th: $${r.p10_hourly}–$${r.p90_hourly}`);
  });
}

// --------------------------------------------------- chart: sponsorship bar
function sponsorship(container, postings) {
  const counts = {};
  postings.forEach((p) => { counts[p.sponsorship] = (counts[p.sponsorship] || 0) + 1; });
  const total = postings.length;
  if (!total) return empty(container, "No postings match these filters.");
  const keys = Object.keys(SPONSOR).filter((k) => counts[k]);
  const W = Math.max(container.clientWidth, 320), H = 34;
  const s = svg(container, W, H);
  let x = 0;
  keys.forEach((k, i) => {
    const w = (counts[k] / total) * W - (i < keys.length - 1 ? 2 : 0);
    const r = el("rect", { x, y: 4, width: Math.max(1, w), height: H - 8, rx: 4, fill: SPONSOR[k].color }, s);
    hover(r, `<b>${SPONSOR[k].icon} ${SPONSOR[k].label}</b><br>${fmt(counts[k])} postings (${((counts[k] / total) * 100).toFixed(1)}%)`);
    x += w + 2;
  });
  const list = document.createElement("div");
  list.className = "legend";
  list.style.marginTop = "8px";
  list.innerHTML = keys.map((k) =>
    `<span><i class="swatch" style="background:${SPONSOR[k].color}"></i>${SPONSOR[k].icon} ${SPONSOR[k].label}: <b style="color:var(--text-primary)">${fmt(counts[k])}</b> (${((counts[k] / total) * 100).toFixed(1)}%)</span>`).join("");
  container.appendChild(list);
  const note = document.createElement("p");
  note.className = "muted";
  note.textContent = "Most listings don't say either way, so read the posting before assuming. Sponsorship language is detected in full descriptions and Simplify's own flags.";
  container.appendChild(note);
}

// ------------------------------------------------------------------ table
function renderTable(postings) {
  const pages = Math.max(1, Math.ceil(postings.length / PAGE_SIZE));
  state.page = Math.min(state.page, pages - 1);
  const slice = postings.slice(state.page * PAGE_SIZE, (state.page + 1) * PAGE_SIZE);
  $("#postings tbody").innerHTML = slice.map((p) => {
    const sp = SPONSOR[p.sponsorship] || SPONSOR.unknown;
    const terms = (p.terms || []).filter((t) => t !== "N/A").join(", ");
    return `<tr>
      <td>${esc(p.company)}</td>
      <td>${esc(p.title)}<div class="dim">${esc(p.category)}${terms ? " · " + esc(terms) : ""}</div></td>
      <td>${esc(p.locations)}</td>
      <td class="num">${p.posted ? new Date(p.posted + "T00:00").toLocaleDateString("en-US", { month: "short", day: "numeric" }) : "–"}</td>
      <td><span class="badge"><i class="swatch" style="background:${sp.color}"></i>${sp.icon} ${sp.label}</span></td>
      <td class="num">${p.pay ? "$" + p.pay.toFixed(0) : "–"}</td>
      <td class="apply"><a href="${esc(p.url)}" target="_blank" rel="noopener">Apply ↗</a></td></tr>`;
  }).join("");
  $("#table-count").textContent = `${fmt(postings.length)} postings match, newest first`;
  $("#page").textContent = `${state.page + 1} / ${pages}`;
  $("#prev").disabled = state.page === 0;
  $("#next").disabled = state.page >= pages - 1;
}

// ------------------------------------------------------------------ render
function filtered() {
  const q = state.q.trim().toLowerCase();
  return DATA.postings.filter((p) =>
    (state.category === "All" || p.category === state.category) &&
    (!state.us || (p.states && p.states.length) || /United States/.test(p.locations)) &&
    (!state.summer || (p.terms || []).includes("Summer 2027")) &&
    (!state.masters || p.masters === true) &&
    (!state.sponsor || !["no_sponsorship", "citizenship_required"].includes(p.sponsorship)) &&
    (!q || p.company.toLowerCase().includes(q) || p.title.toLowerCase().includes(q)));
}

function countBy(list, keyFn) {
  const m = new Map();
  list.forEach((p) => [].concat(keyFn(p)).forEach((k) => k && m.set(k, (m.get(k) || 0) + 1)));
  return [...m].map(([label, value]) => ({ label, value })).sort((a, b) => b.value - a.value || a.label.localeCompare(b.label));
}

function render() {
  const { charts } = DATA;
  const posts = filtered();
  const cat = state.category;

  weekly($("#weekly"), charts.weekly, cat);
  hbars($("#companies"), countBy(posts, (p) => p.company).slice(0, 15), {
    tooltip: (r) => `<b>${esc(r.label)}</b><br>${fmt(r.value)} open postings`,
  });
  hbars($("#states"), countBy(posts, (p) => p.states || []).slice(0, 15), {
    tooltip: (r) => `<b>${esc(r.label)}</b><br>${fmt(r.value)} open postings`,
  });

  const skills = charts.skills.filter((r) => r.category === cat).slice(0, 15);
  if (skills.length) {
    $("#skills-note").textContent = `Share of the ${fmt(skills[0].described_postings)} open ${cat === "All" ? "" : cat + " "}postings with a full description that mention each skill.`;
    hbars($("#skills"), skills.map((r) => ({ ...r, label: r.skill, value: r.pct_of_postings })), {
      fmtValue: (v) => `${v}%`, max: 100,
      tooltip: (r) => `<b>${esc(r.skill)}</b> (${esc(r.skill_group)})<br>${fmt(r.postings)} of ${fmt(r.described_postings)} postings · ${r.pct_of_postings}%`,
    });
  } else {
    empty($("#skills"), "Skills come from full job descriptions (Greenhouse and Lever boards). None for this selection yet.");
  }

  pay($("#pay"), charts.pay, cat);
  sponsorship($("#sponsorship"), posts);

  const ttc = charts.time_to_close.filter((r) => r.category !== "All" && r.closed_postings >= 5 && (cat === "All" || r.category === cat));
  if (ttc.length) {
    hbars($("#ttc"), ttc.map((r) => ({ ...r, label: r.category, value: r.median_days })), {
      fmtValue: (v) => `${v} d`, color: (r) => SERIES[r.category],
      tooltip: (r) => `<b>${esc(r.category)}</b> · ${fmt(r.closed_postings)} closed<br>Median ${r.median_days} days open (middle 50%: ${r.p25_days}–${r.p75_days})<br>${r.pct_closed_within_14d}% closed within 2 weeks`,
    });
  } else {
    empty($("#ttc"), `Collecting. Each daily run records which postings close; this fills in after the pipeline has watched postings go from open to closed (running since ${DATA.summary.daily[0]?.run_date ?? "today"}).`);
  }
  renderTable(posts);
}

function renderStatic() {
  const { kpis, daily, sources, fetched_at } = DATA.summary;
  const tiles = [
    [kpis.open_postings, "open postings"],
    [kpis.companies_hiring, "companies hiring"],
    [kpis.new_last_7d, "new in the last 7 days"],
    [kpis.summer_2027_open, "open for Summer 2027"],
    [kpis.masters_ok_open, "open to Master's students"],
    [kpis.duplicates_merged, "duplicate listings merged"],
  ];
  $("#kpis").innerHTML = tiles.map(([v, l]) => `<div class="kpi"><div class="v">${fmt(v)}</div><div class="l">${l}</div></div>`).join("");
  if (fetched_at) $("#updated").textContent = ` Updated ${new Date(fetched_at).toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" })}.`;

  $("#category-chips").innerHTML = ["All", ...CATEGORIES.filter((c) => c !== "Other")].map((c) =>
    `<button class="chip" data-cat="${esc(c)}" aria-pressed="${c === state.category}">${c === "All" ? "" : `<i class="swatch" style="background:${SERIES[c]}"></i>`}${esc(c)}</button>`).join("");

  const runs = daily.length;
  $("#health").innerHTML = `<table class="health"><thead><tr><th>Source</th><th class="num">Postings</th><th class="num">Endpoints OK</th><th class="num">Failed</th><th class="num">Seconds</th></tr></thead><tbody>${
    sources.map((s) => `<tr><td>${esc(s.source)}</td><td class="num">${fmt(s.records)}</td><td class="num">${fmt(s.endpoints_ok)}</td><td class="num ${s.endpoints_failed ? "fail" : ""}">${fmt(s.endpoints_failed)}</td><td class="num">${s.seconds}</td></tr>`).join("")
  }</tbody></table><p class="muted">${fmt(kpis.postings_tracked)} unique postings tracked across ${fmt(runs)} daily run${runs === 1 ? "" : "s"}.</p>`;
}

function bind() {
  $("#category-chips").addEventListener("click", (e) => {
    const b = e.target.closest(".chip");
    if (!b) return;
    state.category = b.dataset.cat;
    state.page = 0;
    document.querySelectorAll(".chip").forEach((c) => c.setAttribute("aria-pressed", c === b));
    render();
  });
  for (const [id, key] of [["#f-us", "us"], ["#f-summer", "summer"], ["#f-masters", "masters"], ["#f-sponsor", "sponsor"]]) {
    $(id).addEventListener("change", (e) => { state[key] = e.target.checked; state.page = 0; render(); });
  }
  let t;
  $("#f-search").addEventListener("input", (e) => { clearTimeout(t); t = setTimeout(() => { state.q = e.target.value; state.page = 0; render(); }, 150); });
  $("#prev").addEventListener("click", () => { state.page--; renderTable(filtered()); });
  $("#next").addEventListener("click", () => { state.page++; renderTable(filtered()); });
  let rt;
  addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(render, 120); });
}

async function main() {
  const get = (f) => fetch(`data/${f}`).then((r) => { if (!r.ok) throw new Error(`${f}: ${r.status}`); return r.json(); });
  try {
    const [summary, charts, table] = await Promise.all([get("summary.json"), get("charts.json"), get("postings.json")]);
    const postings = table.rows.map((row) => Object.fromEntries(table.columns.map((c, i) => [c, row[i]])));
    DATA = { summary, charts, postings };
  } catch (err) {
    document.querySelector("main").innerHTML = `<div class="empty">Couldn't load data (${esc(err.message)}).</div>`;
    return;
  }
  renderStatic();
  bind();
  render();
}

main();
