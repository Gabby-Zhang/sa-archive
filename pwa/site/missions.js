// 塞若内行程汇总(二级页,入口在「行程」)。数据 missions.json 由 build_data.py 生成,底图 map.json 由 build_map.py 生成。
// 和 app.js 共用全局的 $ / esc / pd / iso / wd。用户定的样式:巴黎一律粉色、巴黎=法国国旗爱心、布鲁塞尔=欧盟黄星蓝边、英文国名。
"use strict";

let MIS = null, MAP = null, misLoading = false, misError = false;
const mis = { period: 0, view: "europe", paris: false, city: "", day: "" };

function loadMissions() {
  if (misLoading) return;
  misLoading = true;
  const get = f => fetch(f, { cache: "no-cache" }).then(r => { if (!r.ok) throw new Error(f); return r.json(); });
  Promise.all([get("missions.json"), get("map.json")])
    .then(([m, g]) => { MIS = m; MAP = g; misError = false; })
    .catch(() => { misError = true; })
    .finally(() => { misLoading = false; if (location.hash === "#missions") render(); });
}

// 时间段按数据自动分:每年一档(2024 只有 12 月,并进 2025);最新一年只到 6 月就叫「上半年」
function misPeriods() {
  const last = MIS.trips[MIS.trips.length - 1].t, ys = [...new Set(MIS.trips.map(x => x.f.slice(0, 4)))].filter(y => y > "2024").reverse();
  return ys.map(y => y === "2025" ? ["2024.12–2025", "2024", "2026"]
    : [y === last.slice(0, 4) && last.slice(5, 7) <= "06" ? y + " 上半年" : y, y, String(+y + 1)]).concat([["全部", "0", "9"]]);
}

// 手机竖屏窄,这几个国名在网页版的位置会叠在一起,挪开(纬度, 经度)
const LABEL_FIX = { Portugal: [41.6, -8.6], Spain: [38.6, -2.6], Netherlands: [53.4, 5.8], Belgium: [51.5, .4], Germany: [51.6, 11.2],
  Slovakia: [49.3, 21.5], Czechia: [50.3, 15.2], Switzerland: [47.0, 7.4], Hungary: [46.4, 19.0], Romania: [45.4, 26.2], Austria: [47.6, 14.8] };

const cityZh = c => MIS.cities[c][0];

function misMap(trips) {
  const g = MAP[mis.view], eu = mis.view === "europe", u = g.w / 324;   // u = 手机上 1px 约等于多少 svg 单位
  const merc = lat => Math.log(Math.tan(Math.PI / 4 + lat * Math.PI / 360)) * 180 / Math.PI;
  const proj = (lat, lon) => [(lon - g.west) * g.k, (g.top - merc(lat)) * g.k];
  const at = c => proj(MIS.cities[c][1], MIS.cities[c][2]);
  const f = n => n.toFixed(1);

  // 同一段路只画一次,走得越多线越粗;碰到巴黎的段标粉。轻微弯一点,看得出是航线示意
  const legs = {}, visits = {};
  trips.forEach(x => {
    const path = [MIS.base, ...x.stops, MIS.base];
    for (let i = 1; i < path.length; i++) if (path[i] !== path[i - 1]) {
      const key = [path[i - 1], path[i]].sort().join("|");
      legs[key] = (legs[key] || 0) + 1;
    }
    new Set(x.stops).forEach(c => (visits[c] = (visits[c] || 0) + 1));
  });
  const line = ([key, n]) => {
    const [a, b] = key.split("|").map(at).sort((p, q) => p[0] - q[0]);
    const dx = b[0] - a[0], dy = b[1] - a[1];
    return `<path d="M${f(a[0])} ${f(a[1])}Q${f((a[0] + b[0]) / 2 + dy * .12)} ${f((a[1] + b[1]) / 2 - dx * .12)} ${f(b[0])} ${f(b[1])}" stroke-width="${f(Math.min(1 + Math.sqrt(n) * .5, 3.5) * u)}"/>`;
  };
  const all = Object.entries(legs), isP = ([k]) => k.split("|").includes("Paris");
  const been = new Set([MIS.base, ...Object.keys(visits)].map(c => MIS.country[c]));
  const labels = Object.entries(MIS.labels).filter(([n, l]) => been.has(n) && l[2] !== eu).map(([n, l]) => {
    const [x0, y] = proj(...(LABEL_FIX[n] || l)), half = n.length * (eu ? 2.9 : 2.6) * u;   // 靠边的国名往里挪,别被切掉
    const x = Math.max(half, Math.min(g.w - half, x0));
    return `<text x="${f(x)}" y="${f(y)}">${esc(n)}</text>`;
  }).join("");
  const dots = Object.keys(visits).filter(c => c !== "Paris" && c !== MIS.base).map(c => {
    const [x, y] = at(c);
    return `<circle cx="${f(x)}" cy="${f(y)}" r="${f((1.6 + Math.sqrt(visits[c]) * .9) * u * (eu ? 1 : .8))}"/>`;
  }).join("");

  let heart = "";
  if (visits.Paris) {
    const [x, y] = at("Paris"), s = (eu ? 17 : 16) * u / 29;
    heart = `<g transform="translate(${f(x)} ${f(y)}) scale(${s.toFixed(3)})"><g clip-path="url(#mis-heart)">
      <rect x="-17" y="-17" width="11.7" height="34" fill="#0055a4"/><rect x="-5.4" y="-17" width="10.8" height="34" fill="#fff"/><rect x="5.3" y="-17" width="11.7" height="34" fill="#ef4135"/></g>
      <path d="${HEART}" fill="none" stroke="#2b2d42" stroke-width="1.8"/></g>`;
  }
  const [bx, by] = at(MIS.base), R = (eu ? 8.5 : 4.5) * u;
  const star = Array.from({ length: 10 }, (_, i) => {
    const r = i % 2 ? R * .42 : R, a = Math.PI * (i / 5 - .5);
    return f(bx + r * Math.cos(a)) + "," + f(by + r * Math.sin(a));
  }).join(" ");
  const ring = visits[mis.city] ? `<circle class="ring" cx="${f(at(mis.city)[0])}" cy="${f(at(mis.city)[1])}" r="${f(12 * u)}" stroke-width="${f(2 * u)}"/>` : "";

  // 点地图时按这张表找最近的城市
  misMap.hits = Object.keys(visits).map(c => [c, ...at(c)]);
  misMap.unit = u;
  return `<svg class="mis-map" id="mis-map" viewBox="0 0 ${g.w} ${g.h}" role="img" aria-label="塞若内出差地图">
    <defs><clipPath id="mis-heart"><path d="${HEART}"/></clipPath></defs>
    <g stroke="#d8ccb6" stroke-width="${f(.6 * u)}"><path d="${g.paths.land}" fill="#f6f1e7"/><path d="${g.paths.FR}" fill="#fde2ee"/><path d="${g.paths.BE}" fill="#dbe6fb"/></g>
    <g class="lb" font-size="${f((eu ? 10 : 9) * u)}" stroke-width="${f(2.5 * u)}">${labels}</g>
    <g fill="none" stroke="#4f7bd9" stroke-linecap="round" opacity=".6">${all.filter(l => !isP(l)).map(line).join("")}</g>
    <g fill="none" stroke="#e8559b" stroke-linecap="round" opacity=".8">${all.filter(isP).map(line).join("")}</g>
    <g fill="#4f7bd9" stroke="#fff" stroke-width="${f(.8 * u)}">${dots}</g>
    ${heart}<polygon points="${star}" fill="#ffcc00" stroke="#003399" stroke-width="${f(1.2 * u)}" stroke-linejoin="round"/>${ring}</svg>`;
}

const HEART = "M" + Array.from({ length: 60 }, (_, k) => {
  const t = Math.PI * k / 30;
  return (16 * Math.sin(t) ** 3).toFixed(2) + " " + (-(13 * Math.cos(t) - 5 * Math.cos(2 * t) - 2 * Math.cos(3 * t) - Math.cos(4 * t)) - 2.5).toFixed(2);
}).join("L") + "Z";

// 日历条:一行一个月、一格一天
function misCal(trips) {
  if (!trips.length) return "";
  const day = {}, rank = { away: 1, ptrip: 2, paris: 3 };
  trips.forEach(x => {
    for (const d = pd(x.f), end = pd(x.t); d <= end; d.setDate(d.getDate() + 1)) {
      const k = iso(d), cls = !x.role ? "away" : x.only || x.calp.includes(k) ? "paris" : "ptrip";
      if (!day[k] || rank[cls] > rank[day[k][0]]) day[k] = [cls, x];
    }
  });
  const rows = [], end = trips.reduce((m, x) => x.t > m ? x.t : m, "");
  for (let m = pd(trips[0].f.slice(0, 7) + "-01"); iso(m) <= end; m = new Date(m.getFullYear(), m.getMonth() + 1, 1)) {
    let cells = "";
    const n = new Date(m.getFullYear(), m.getMonth() + 1, 0).getDate();
    for (let i = 1; i <= n; i++) {
      const d = new Date(m.getFullYear(), m.getMonth(), i), k = iso(d), hit = day[k];
      cells += `<i data-mday="${k}" class="${d.getDay() % 6 ? "" : "we "}${hit ? hit[0] : ""}${mis.day === k ? " sel" : ""}"></i>`;
    }
    rows.push(`<div class="mc-row"><span>${iso(m).slice(2, 7).replace("-", ".")}</span>${cells}</div>`);
  }
  const nums = Array.from({ length: 31 }, (_, i) => `<span>${i === 0 || i % 5 === 4 && i < 30 ? i + 1 : ""}</span>`).join("");
  const sel = day[mis.day];
  const tip = !mis.day ? "点一格看那天在哪。" : `${mis.day} ${wd(mis.day)} · ` + (!sel ? "没有出差记录"
    : sel[0] === "paris" ? "在巴黎" : `行程中：${sel[1].stops.map(cityZh).join(" → ")}`);
  return `<section class="sec"><div class="sec-head"><h2>每一天在哪</h2></div><div class="box mc">
    <div class="mc-leg"><span><i class="paris"></i>在巴黎</span><span><i class="ptrip"></i>经过巴黎（哪天不确定）</span><span><i class="away"></i>其他出差</span><span><i class="we"></i>周末</span></div>
    <div class="mc-row mc-nums"><span></span>${nums}</div>${rows.join("")}
    <p class="mc-tip" aria-live="polite">${esc(tip)}</p></div></section>`;
}

function misTrip(x) {
  const d = s => `${s.replace(/-/g, ".")} ${wd(s)}`;
  const tags = [x.role, x.only && x.hotel === 0 && "🏠 住宿 €0", x.taxi && "✈️ 包机", `≈${x.km.toLocaleString("en")} km`].filter(Boolean);
  const calp = x.calp.map(k => `${mmdd(k)} ${wd(k)}`).join("、");
  return `<div class="box mt${x.role ? " p" : ""}"><div class="mt-d">${d(x.f)}${x.t !== x.f ? " → " + d(x.t) : "（当天）"}</div>
    <div class="mt-r">${x.stops.map(s => s === "Paris" ? `<b>${cityZh(s)}</b>` : esc(cityZh(s))).join(" → ")}</div>
    <div class="mt-t">${esc(tags.join(" · "))}</div>
    ${x.paris ? `<div><strong>在巴黎</strong>　${esc(x.paris)}</div>` : ""}
    ${x.other ? `<div><strong>${x.role ? "其他站" : "事由"}</strong>　${esc(x.other)}</div>` : ""}
    ${calp ? `<div class="mt-c">日历确认在巴黎：${calp}</div>` : ""}
    ${x.note ? `<div class="mt-t">备注：${esc(x.note)}</div>` : ""}</div>`;
}

function missions() {
  if (!MIS || !MAP) {
    if (misError) { misError = false; return `<p class="empty">加载失败，请检查网络后刷新</p>`; }
    loadMissions();
    return `<p class="empty">加载中…</p>`;
  }
  const ps = misPeriods(), [, lo, hi] = ps[mis.period];
  const trips = MIS.trips.filter(x => x.f >= lo && x.f < hi), par = trips.filter(x => x.role), only = par.filter(x => x.only);
  const shown = mis.paris ? par : trips;
  if (mis.city && !shown.some(x => x.stops.includes(mis.city))) mis.city = "";
  const list = (mis.city ? shown.filter(x => x.stops.includes(mis.city)) : shown).slice().reverse();
  const km = trips.reduce((s, x) => s + x.km, 0);
  const btn = (attr, v, on, l) => `<button ${attr}="${v}" class="${on ? "on" : ""}" aria-pressed="${on}">${l}</button>`;
  const stat = (v, l) => `<div><b>${v}</b><span>${l}</span></div>`;
  return `<p class="intro">塞若内的欧委会出差记录，整理自官方报销表。巴黎标粉。</p>
    <div class="filters">${ps.map((p, i) => btn("data-mperiod", i, i === mis.period, p[0])).join("")}</div>
    <div class="box ms">${stat(trips.length, "次出差")}${stat(par.length, "次经过巴黎")}${stat((km / 10000).toFixed(1) + " 万", "公里（估算）")}
      ${stat(`${only.filter(x => x.hotel === 0).length}/${only.length}`, "只去巴黎 · 住宿 €0")}${stat(trips.filter(x => x.taxi).length, "次包机")}${stat(new Set(trips.flatMap(x => x.stops)).size, "个城市")}</div>
    <section class="sec"><div class="filters">${btn("data-mview", "europe", mis.view === "europe", "欧洲")}${btn("data-mview", "world", mis.view === "world", "全球")}${btn("data-mparis", "1", mis.paris, "只看巴黎相关")}</div>
      <div class="box">${misMap(shown)}</div>
      <p class="intro">爱心是巴黎，黄星是布鲁塞尔。点城市可以只看去那里的行程；圆点越大、线越粗，去得越多。</p></section>
    ${misCal(shown)}
    <section class="sec" id="mis-list"><div class="sec-head"><h2>${mis.city ? esc(cityZh(mis.city)) + "的行程" : "全部行程"}（${list.length}）</h2>${mis.city ? `<button class="btn" data-mcity="">看全部</button>` : ""}</div>
      ${list.map(misTrip).join("")}</section>
    <p class="foot">来源：欧委会公布的出差报销表（${esc(MIS.source.replace(/^.*published on /, "公布于 "))}）。日期是整趟起止日，报销表不写哪天在哪；里程按「布鲁塞尔 → 各站 → 布鲁塞尔」直线估算，连线只是示意。</p>`;
}

document.addEventListener("click", ev => {
  if (location.hash !== "#missions" || !MIS) return;
  const el = ev.target.closest("[data-mperiod],[data-mview],[data-mparis],[data-mcity],[data-mday],#mis-map");
  if (!el) return;
  const d = el.dataset;
  if (d.mperiod) { mis.period = +d.mperiod; mis.day = ""; }
  else if (d.mview) mis.view = d.mview;
  else if (d.mparis) mis.paris = !mis.paris;
  else if (d.mday) mis.day = mis.day === d.mday ? "" : d.mday;
  else if ("mcity" in d) mis.city = "";
  else {
    const p = new DOMPoint(ev.clientX, ev.clientY).matrixTransform(el.getScreenCTM().inverse());
    const near = misMap.hits.map(([c, x, y]) => [c, Math.hypot(x - p.x, y - p.y)]).sort((a, b) => a[1] - b[1])[0];
    const c = near && near[1] < 22 * misMap.unit ? near[0] : "";
    mis.city = c === mis.city ? "" : c;
  }
  const y = window.scrollY;
  render();
  window.scrollTo(0, y);
});
