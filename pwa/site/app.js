// S&A 档案馆 · 手机网页(PWA)。数据来自同目录 data.json(pwa/build_data.py 定时生成)。
"use strict";

const WHO = { ss: "塞若内", ga: "阿塔尔", sa: "两人" };
const WD = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"];
const TITLES = { home: "档案馆", sched: "行程", news: "新闻", events: "大事记", album: "相册", me: "提醒与关于", digest: "每日简报", missions: "塞若内行程汇总" };
const $ = s => document.querySelector(s);
let DATA = null, schedWho = "all", schedView = "cal", calYM = "", calDay = "", newsWho = "all", evWho = "sa", albWho = "all", albTag = "", lbList = [], lbIdx = 0;

const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const bg = u => u ? `style="background-image:url('${esc(String(u).replace(/'/g, "%27").replace(/"/g, "%22"))}')"` : "";
const pd = s => { const [y, m, d] = s.split("-").map(Number); return new Date(y, m - 1, d); };
const today = () => { const t = new Date(); t.setHours(0, 0, 0, 0); return t; };
const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const mmdd = s => s.slice(5).replace("-", ".");
const wd = s => WD[pd(s).getDay()];
const daysFrom = s => Math.round((pd(s) - today()) / 86400000);
const vid = p => p.video ? " vid" : "";
const count = ps => { const v = ps.filter(p => p.video).length, n = ps.length - v; return [n && n + " 张", v && v + " 个视频"].filter(Boolean).join(" · "); };

function itemHTML(e, withDay = true) {
  const inner = `${withDay ? `<div class="day">${mmdd(e.date)}<small>${wd(e.date)}</small></div>` : ""}
    <div class="bar bg-${e.p}"></div>
    <div class="body">${esc(e.title)}
      <div class="meta">${WHO[e.p] || ""}${e.loc ? " · " + esc(e.loc) : ""}${e.src ? " · " + esc(e.src) : ""}</div>
      ${e.orig ? `<div class="orig">${esc(e.orig)}</div>` : ""}</div>`;
  const item = e.url ? `<a class="item" href="${esc(e.url)}" target="_blank" rel="noopener">${inner}</a>` : `<div class="item">${inner}</div>`;
  const edit = adminEditBtn(e);
  return edit ? `<div class="item-wrap">${item}${edit}</div>` : item;
}

function whoHTML(p, extra) {
  return `<div class="who">${p ? `<span class="dot bg-${p}"></span>${WHO[p]}` : ""}${extra ? (p ? " · " : "") + esc(extra) : ""}</div>`;
}

function onThisDay() {
  const t = iso(today()).slice(5), y = today().getFullYear();
  return DATA.moments.filter(m => m.date.slice(5) === t && Number(m.date.slice(0, 4)) < y);
}

// ── 首页 ──
function home() {
  const t = iso(today()), out = [];
  const f = DATA.featured;
  if (f) {
    const gap = -daysFrom(f.date);
    out.push(`<div class="poster-wrap"><a class="poster" href="#events" ${bg(f.img)}>
      <div class="badge">距上次同框 · ${gap <= 0 ? "今天" : gap + " 天"}</div>
      <div class="txt"><div class="k">上一次同框</div><div class="t">${esc(f.title)}</div><div class="d">${f.date}</div></div></a>${adminBtn("poster", f.id, "编辑首页海报")}</div>`);
  }
  const upcoming = DATA.schedule.filter(e => e.date >= t);
  const next = upcoming[0];
  if (next) {
    const n = daysFrom(next.date);
    out.push(`<div class="next"><div class="row"><span class="k">下一站</span><span class="cd">${n === 0 ? "今天" : "还有 " + n + " 天"}</span></div>
      <div class="t">${esc(next.title)}</div>
      <div class="m">${+next.date.slice(5, 7)} 月 ${+next.date.slice(8)} 日 · ${wd(next.date)}${next.loc ? " · " + esc(next.loc) : ""} · ${WHO[next.p]}</div></div>`);
  }
  const week = upcoming.filter(e => daysFrom(e.date) <= 7).slice(0, 6);
  out.push(`<section class="sec"><div class="sec-head"><h2>本周行程</h2><a class="more" href="#sched">全部行程 ›</a></div>
    <div class="box">${week.length ? week.map(e => itemHTML(e)).join("") : `<p class="empty">未来 7 天暂无公开行程</p>`}</div></section>`);

  const dg = (DATA.digests || [])[0];
  if (dg) out.push(`<section class="sec"><div class="sec-head"><h2>${dg.day === t ? "今日简报" : "最新简报"}</h2><a class="more" href="#digest">往期 ›</a></div>
    ${digestCard(dg, 8)}</section>`);

  const top = topNews();
  if (top.length) out.push(`<section class="sec"><div class="sec-head"><h2>最新新闻</h2><a class="more" href="#news">全部新闻 ›</a></div>
    <div class="box">${top.map(n => newsHTML(n, true)).join("")}</div></section>`);

  const ph = DATA.photos;
  if (ph.length) {
    const extra = ph.length - 3;
    out.push(`<section class="sec"><div class="sec-head"><h2>最新照片</h2><a class="more" href="#album">全部照片 ›</a></div>
      <div class="box"><a href="#album" class="collage" aria-label="打开相册">
        ${ph.slice(0, 3).map((p, i) => `<div class="c${i === 2 && extra > 0 ? "" : vid(p)}" ${bg(p.url)}>${i === 2 && extra > 0 ? `<div class="plus">+${extra}</div>` : ""}</div>`).join("")}
      </a><div class="alb-foot">${whoHTML("", `共 ${count(ph)}`)}<a class="btn" href="#album">打开相册</a></div></div></section>`);
  }

  const otd = onThisDay();
  out.push(`<div class="otd"><div class="cal"><span>${today().getMonth() + 1}月</span><b>${String(today().getDate()).padStart(2, "0")}</b></div>
    <div><div class="k">那年今日</div><div class="v">${otd.length ? otd.map(m => `${m.date.slice(0, 4)} · ${esc(m.title)}`).join("<br>") : "这一天还没有两人的记录"}</div></div></div>`);

  const recent = DATA.schedule.filter(e => e.date < t).slice(-5).reverse();
  if (recent.length) out.push(`<section class="sec"><div class="sec-head"><h2>最近走过</h2><a class="more" href="#sched">更多 ›</a></div>
    <div class="box">${recent.map(e => itemHTML(e)).join("")}</div></section>`);
  return out.join("");
}

// ── 行程 ──
function sched() {
  const fl = [["all", "全部"], ["ss", "塞若内"], ["ga", "阿塔尔"]];
  const list = DATA.schedule.filter(e => schedWho === "all" || e.p === schedWho);
  const t = iso(today());
  const up = list.filter(e => e.date >= t), past = list.filter(e => e.date < t).reverse();
  const byDay = arr => {
    const g = {};
    arr.forEach(e => (g[e.date] = g[e.date] || []).push(e));
    return Object.entries(g).map(([d, es]) => `<div class="daylabel">${+d.slice(5, 7)} 月 ${+d.slice(8)} 日 · ${wd(d)}${d === t ? " · 今天" : ""}</div>
      <div class="box">${es.map(e => itemHTML(e, false)).join("")}</div>`).join("");
  };
  const views = `<div class="seg">${[["cal", "日历"], ["list", "列表"]].map(([k, l]) => `<button data-view="${k}" class="${schedView === k ? "on" : ""}" aria-pressed="${schedView === k}">${l}</button>`).join("")}</div>`;
  return `<div class="filters">${fl.map(([k, l]) => `<button data-who="${k}" class="${schedWho === k ? "on" : ""}">${l}</button>`).join("")}${views}</div>
    ${adminAdd("add-schedule", "添加行程")}
    ${schedView === "cal" ? calendar(list) : ""}
    ${schedWho === "ga" ? "" : `<a class="box mis-entry" href="#missions"><span class="ic">✈️</span><span><b>塞若内行程汇总</b><small>出差地图 · 每一天在哪 · 回了几次巴黎</small></span><span class="go">›</span></a>`}
    ${schedView === "cal" ? "" : `<section class="sec"><div class="sec-head"><h2>接下来</h2></div>${up.length ? byDay(up) : `<p class="empty">暂无</p>`}</section>
    <section class="sec"><div class="sec-head"><h2>最近 60 天</h2></div>${past.length ? byDay(past) : `<p class="empty">暂无</p>`}</section>`}`;
}

// 月历:每天按人各一排圆点(最多 3 个),点某天在下面看当天行程;有两人大事记的日子整格标红
const addMonth = (ym, n) => iso(new Date(+ym.slice(0, 4), +ym.slice(5) - 1 + n, 1)).slice(0, 7);
function calRange() {   // 能翻到的月份,以及行程数据从哪天开始(更早的不是没行程,是没收录)
  const ds = DATA.schedule.map(e => e.date), t = iso(today());
  const lo = ds[0] && ds[0] < t ? ds[0] : t, hi = ds.length && ds[ds.length - 1] > t ? ds[ds.length - 1] : t;
  return { from: lo, lo: lo.slice(0, 7), hi: hi.slice(0, 7) };
}
function calendar(list) {
  const t = iso(today()), r = calRange();
  calDay = calDay || t;
  calYM = calYM || calDay.slice(0, 7);
  const byDate = {}, sa = {};
  list.forEach(e => (byDate[e.date] = byDate[e.date] || []).push(e));
  if (schedWho === "all") DATA.moments.forEach(m => (sa[m.date] = sa[m.date] || []).push(m));
  const y = +calYM.slice(0, 4), m = +calYM.slice(5), lead = (new Date(y, m - 1, 1).getDay() + 6) % 7, n = new Date(y, m, 0).getDate();
  const cells = Array(lead).fill("<span></span>");
  for (let i = 1; i <= n; i++) {
    const d = `${calYM}-${String(i).padStart(2, "0")}`, es = byDate[d] || [];
    const num = p => es.filter(e => e.p === p).length;
    const dots = ["sa", "ss", "ga"].filter(num).map(p => `<i>${`<b class="bg-${p}"></b>`.repeat(Math.min(3, num(p)))}</i>`).join("");
    const cls = [d === t && "today", d === calDay && "sel", d < r.from && "off", sa[d] && "sa"].filter(Boolean).join(" ");
    const label = `${m} 月 ${i} 日,${["sa", "ss", "ga"].filter(num).map(p => WHO[p] + " " + num(p) + " 条").join(",") || "无行程"}${sa[d] ? ",有两人大事记" : ""}`;
    cells.push(`<button data-day="${d}" class="${cls}" aria-label="${label}" aria-pressed="${d === calDay}"><em>${i}</em><span class="dots">${dots}</span></button>`);
  }
  const es = byDate[calDay] || [], ms = sa[calDay] || [], nx = list.find(e => e.date > calDay);
  const nav = (step, ch, l, ok) => `<button data-month="${step}" aria-label="${l}" ${ok ? "" : "disabled"}>${ch}</button>`;
  return `<div class="box cal-box" id="cal"><div class="cal-head">${nav(-1, "‹", "上个月", calYM > r.lo)}
      <h2>${y} 年 ${m} 月</h2>${nav(1, "›", "下个月", calYM < r.hi)}</div>
    <div class="cal-grid cal-wd" aria-hidden="true">${["一", "二", "三", "四", "五", "六", "日"].map(x => `<span>${x}</span>`).join("")}</div>
    <div class="cal-grid">${cells.join("")}</div>
    <div class="cal-legend">${schedWho === "ga" ? "" : `<span><b class="bg-ss"></b>塞若内</span>`}${schedWho === "ss" ? "" : `<span><b class="bg-ga"></b>阿塔尔</span>`}${schedWho === "all" ? `<span><b class="lg-sa"></b>两人大事记</span>` : ""}
      ${calDay !== t || calYM !== t.slice(0, 7) ? `<button data-day="${t}">回到今天</button>` : ""}</div></div>
    <section class="sec"><div class="sec-head"><h2>${+calDay.slice(5, 7)} 月 ${+calDay.slice(8)} 日 <small>${wd(calDay)}${calDay === t ? " · 今天" : ""}</small></h2>${es.length ? `<span class="cal-n">${es.length} 条</span>` : ""}</div>
      ${ms.map(x => `<a class="cal-sa" href="#events"><small>两人大事记</small>${esc(x.title)}</a>`).join("")}
      ${es.length ? `<div class="box">${es.map(e => itemHTML(e, false)).join("")}</div>`
        : `<p class="empty">${calDay < r.from ? "这天的行程已不在网页保留范围内" : "这天没有公开行程"}</p>`}
      ${!es.length && nx ? `<button class="btn cal-next" data-day="${nx.date}">下一个有行程的日子：${+nx.date.slice(5, 7)} 月 ${+nx.date.slice(8)} 日 ›</button>` : ""}</section>`;
}
function calRedraw() { const y = window.scrollY; $("#view").innerHTML = sched(); window.scrollTo(0, y); }
function calGo(n) {
  const ym = addMonth(calYM, n), r = calRange();
  if (ym >= r.lo && ym <= r.hi) { calYM = ym; calRedraw(); }
}

// ── 新闻 ──
const newsDate = n => n.at.length > 10 ? new Date(n.at) : pd(n.at);   // 带钟点的是 UTC,按访客手机时区显示
const hhmm = d => `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;

function newsHTML(n, withDay = false) {
  const d = newsDate(n), o = n.others || [];
  const when = [withDay && `${d.getMonth() + 1} 月 ${d.getDate()} 日`, n.at.length > 10 && hhmm(d)].filter(Boolean).join(" ");
  return `<div class="nw ${n.p}"><div class="bar bg-${n.p}"></div><div class="body">
    <a href="${esc(n.url)}" target="_blank" rel="noopener"><div class="t">${esc(n.title)}</div>
      ${n.orig ? `<div class="orig">${esc(n.orig)}</div>` : ""}
      <div class="meta"><b>${WHO[n.p]}</b>${n.src ? " · " + esc(n.src) : ""}${when ? " · " + when : ""}</div></a>
    ${o.length ? `<details><summary>另有 ${o.length} 家报道</summary>${o.map(x => `<a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.src)} ›</a>`).join("")}</details>` : ""}
  </div>${adminNewsBtn(n)}</div>`;
}

// 首页 3 条:7 天内有两人的新闻就放第一条(免得被阿塔尔的竞选新闻挤掉),其余按时间
function topNews() {
  const all = DATA.news || [];
  const sa = all.find(n => n.p === "sa" && Date.now() - newsDate(n) < 7 * 86400000);
  return (sa ? [sa, ...all.filter(n => n !== sa)] : all).slice(0, 3);
}

function news() {
  const fl = [["all", "全部"], ["sa", "两人"], ["ss", "塞若内"], ["ga", "阿塔尔"]];
  const g = {}, t = iso(today()), dg = (DATA.digests || [])[0];
  (DATA.news || []).filter(n => newsWho === "all" || n.p === newsWho).forEach(n => { const d = iso(newsDate(n)); (g[d] = g[d] || []).push(n); });
  const days = Object.keys(g).sort().reverse();
  return `<div class="filters">${fl.map(([k, l]) => `<button data-nw="${k}" class="${newsWho === k ? "on" : ""}">${l}</button>`).join("")}</div>
    ${adminAdd("add-news", "添加新闻")}
    ${dg && newsWho === "all" ? digestCard(dg, 4) : ""}
    ${days.map(d => `<div class="daylabel">${+d.slice(5, 7)} 月 ${+d.slice(8)} 日 · ${wd(d)}${d === t ? " · 今天" : ""}</div>
      <div class="box">${g[d].map(n => newsHTML(n)).join("")}</div>`).join("") || `<p class="empty">最近没有新闻</p>`}
    <p class="foot">两人留最近 30 天，阿塔尔 7 天；塞若内标题点名的 30 天，只在正文提到的 7 天。中文标题是机器翻译，以原文为准。</p>`;
}

// ── 大事记(默认两人;单人的在 DATA.solo,首页和月历不用)──
function events() {
  const g = {};
  (evWho === "sa" ? DATA.moments : (DATA.solo || []).filter(m => m.p === evWho)).forEach(m => (g[m.date.slice(0, 4)] = g[m.date.slice(0, 4)] || []).push(m));
  const years = Object.keys(g).sort().reverse();
  const head = `<div class="filters">${["sa", "ss", "ga"].map(k => `<button data-ew="${k}" class="${evWho === k ? "on" : ""}">${WHO[k]}</button>`).join("")}</div>${adminAdd("add-event", "添加大事记")}`;
  if (!years.length) return `${head}<p class="empty">还没有${WHO[evWho]}的记录</p>`;
  return `${head}<p class="intro">${evWho === "sa" ? "两人的时刻：同框、互动、重要的日子。" : `${WHO[evWho]}自己的大事记。日常行程在「行程」页。`}</p>` + years.map(y => `<section class="sec${evWho === "sa" ? "" : " solo"}"><div class="year">${y}</div><div class="tl">
    ${g[y].map(m => `<div class="tl-row"><div class="tl-rail"><i class="bg-${evWho}"></i><span></span></div><div class="tl-body">
      <div class="tl-top"><span class="tl-date">${mmdd(m.date)}</span>${m.tag ? `<span class="tag">${esc(m.tag.replace(/^\S+\s/, ""))}</span>` : ""}${adminBtn("event", m.id, "编辑这条大事记")}</div>
      <div class="tl-title">${m.url ? `<a href="${esc(m.url)}" target="_blank" rel="noopener">${esc(m.title)}</a>` : esc(m.title)}</div>
      ${m.note ? `<div class="tl-note">${esc(m.note)}</div>` : ""}
      ${m.img ? `<img class="tl-img" src="${esc(m.img)}" loading="lazy" alt="" onerror="this.remove()">` : ""}
      ${(m.links || []).map(l => `<a class="tl-link" href="${esc(l.url)}" target="_blank" rel="noopener">${l.src ? `<small>${esc(l.src)}</small>` : ""}${esc(l.t || (l.src ? "" : "相关链接"))} ›</a>`).join("")}
    </div></div>`).join("")}</div></section>`).join("");
}

// ── 相册 ──
// 人物(两人同框的在 SS、GA 下都出现)+ 标签,可以叠加
const ofWho = p => albWho === "all" || (albWho === "none" ? !p.p : p.p === albWho || p.p === "sa");
function album() {
  if (!DATA.photos.length) return `<p class="empty">还没有照片</p>`;
  if (albWho === "none" && !(ADMIN && DATA.photos.some(p => !p.p))) albWho = "all";
  const mine = DATA.photos.filter(ofWho), n = {}, g = {};
  mine.forEach(p => p.tags.forEach(t => (n[t] = (n[t] || 0) + 1)));
  if (albTag && !n[albTag]) n[albTag] = 0;      // 选中的始终显示,才能取消
  const tags = Object.keys(n).sort((a, b) => n[b] - n[a] || a.localeCompare(b));
  lbList = mine.filter(p => !albTag || p.tags.includes(albTag));
  lbList.forEach((p, i) => (g[p.date.slice(0, 7)] = g[p.date.slice(0, 7)] || []).push([p, i]));
  const whos = [["all", "全部"], ["ss", "SS"], ["ga", "GA"]];
  if (ADMIN && DATA.photos.some(p => !p.p)) whos.push(["none", "没标人物"]);
  return `<div class="alb-f"><div class="alb-who">${whos.map(([v, l]) => `<button data-aw="${v}" class="${albWho === v ? "on" : ""}" aria-pressed="${albWho === v}">${l}</button>`).join("")}</div>
    ${tags.length ? `<div class="alb-tags">${tags.map(t => `<button data-at="${esc(t)}" class="${albTag === t ? "on" : ""}" aria-pressed="${albTag === t}">#${esc(t)}<small>${n[t]}</small></button>`).join("")}</div>` : ""}
    ${lbList.length && (albTag || albWho !== "all") ? adminBtn("photos", "all", "批量编辑", `✏️ 批量编辑这 ${count(lbList)}`) : ""}</div>`
    + (Object.entries(g).map(([ym, ps]) => `<section class="sec"><div class="month">${ym.slice(0, 4)} 年 ${+ym.slice(5)} 月</div>
      <div class="photos">${ps.map(([p, i]) => `<button data-i="${i}" class="${vid(p).trim()}" ${bg(p.url)} aria-label="${p.video ? "播放视频" : "看大图"} ${i + 1}"></button>`).join("")}</div></section>`).join("")
      || `<p class="empty">这个组合还没有照片</p>`);
}

// ── 每日简报 ──
// 首页 / 新闻页的摘要卡片:去掉和卡片日期重复的标题行、压掉空行,只露前几行
function digestCard(d, lines) {
  const text = d.text.replace(/^📋[^\n]*\n+/, "").replace(/\n{2,}/g, "\n");
  return `<a class="box digest" href="#digest"><div class="dg-day">${+d.day.slice(5, 7)} 月 ${+d.day.slice(8)} 日 · 看全文 ›</div><div class="clamp" style="-webkit-line-clamp:${lines}">${esc(text)}</div></a>`;
}

function digest() {
  if (ADMIN && ADMIN_DIGESTS) return adminDigest();
  const ds = DATA.digests || [];
  if (!ds.length) return `<p class="empty">还没有简报</p>`;
  return ds.map(d => `<div class="box digest"><div class="dg-day">${+d.day.slice(5, 7)} 月 ${+d.day.slice(8)} 日 · ${wd(d.day)}</div>${esc(d.text)}</div>`).join("")
    + `<p class="foot">简报根据当天公开报道和行程整理，仅供参考。</p>`;
}

// ── 访客提醒 ──
const TOPICS = { sa: "两人有新动态", start: "节目 / 活动开始前（约 15–45 分钟）", digest: "每日简报" };
const IOS = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
const STANDALONE = matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
let pushMsg = "", pushBusy = false;
function savedTopics() { try { return JSON.parse(localStorage.getItem("push")); } catch { return null; } }
function saveTopics(t) { try { t ? localStorage.setItem("push", JSON.stringify(t)) : localStorage.removeItem("push"); } catch { /* 隐私模式 */ } }

function pushHTML() {
  if (!DATA.push_key) return "";
  let inner;
  if (!("serviceWorker" in navigator && "PushManager" in window && "Notification" in window))
    inner = IOS && !STANDALONE ? "iPhone 要先把本页添加到主屏幕（见下方说明，需 iOS 16.4 以上），再从桌面图标打开，这里就会出现开关。"
      : "这个浏览器不支持提醒。安卓请用 Chrome 或三星浏览器打开。";
  else if (Notification.permission === "denied")
    inner = "通知权限被关掉了。请到手机设置里允许本应用（或浏览器）发送通知，再回来开启。";
  else {
    const on = Notification.permission === "granted" && savedTopics(), pick = on || Object.keys(TOPICS);
    inner = Object.entries(TOPICS).map(([k, v]) =>
      `<label><input type="checkbox" name="topic" value="${k}" ${pick.includes(k) ? "checked" : ""}> ${v}</label>`).join("")
      + `<div class="btns"><button id="push-on" ${pushBusy ? "disabled" : ""}>${on ? "保存选择" : "开启提醒"}</button>
        ${on ? `<button id="push-off" class="ghost" ${pushBusy ? "disabled" : ""}>关闭提醒</button>` : ""}</div>`;
  }
  return `<div class="box install push"><h3>🔔 提醒</h3>${inner}${pushMsg ? `<p class="msg">${esc(pushMsg)}</p>` : ""}</div>`;
}

const pushApi = (method, body) => fetch("/api/push", { method, headers: { "content-type": "application/json" }, body: JSON.stringify(body) })
  .then(r => { if (!r.ok) throw new Error("HTTP " + r.status); });
const keyBytes = s => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0));

async function subscribe(topics) {
  const reg = await navigator.serviceWorker.ready;
  const key = keyBytes(DATA.push_key);
  let sub = await reg.pushManager.getSubscription();
  // 密钥换过的旧订阅收不到,退掉重订
  if (sub && sub.options.applicationServerKey && String(new Uint8Array(sub.options.applicationServerKey)) !== String(key)) {
    await sub.unsubscribe();
    sub = null;
  }
  sub = sub || await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key });
  await pushApi("POST", { ...sub.toJSON(), topics });
}

async function pushOn(topics) {
  if (!topics.length) return "至少勾选一种提醒；不想收了请点「关闭提醒」。";
  if (await Notification.requestPermission() !== "granted") return "没有得到通知权限，提醒未开启。";
  await subscribe(topics);
  saveTopics(topics);
  return "已保存，有新内容会提醒你。";
}

async function pushOff() {
  const sub = await (await navigator.serviceWorker.ready).pushManager.getSubscription();
  if (sub) {
    await pushApi("DELETE", { endpoint: sub.endpoint }).catch(() => {});   // 删不掉也没关系:退订后发送时会自动清理
    await sub.unsubscribe();
  }
  saveTopics(null);
  return "提醒已关闭。";
}

async function pushDo(job) {
  if (pushBusy) return;
  pushBusy = true;
  document.querySelectorAll(".push button").forEach(b => (b.disabled = true));
  try { pushMsg = await job(); } catch (e) { console.error(e); pushMsg = "没有成功，请检查网络后再试一次。"; }
  pushBusy = false;
  const box = $(".push");
  if (box) box.outerHTML = pushHTML();
}

// 浏览器偶尔会自己换推送地址,每次打开时重新登记一遍
let pushSynced = false;
function pushSync() {
  const t = savedTopics();
  if (pushSynced || !DATA.push_key || !t || !("Notification" in window) || Notification.permission !== "granted") return;
  pushSynced = true;
  subscribe(t).catch(e => console.warn("提醒登记失败", e));
}

// ── 提醒与关于(右上角圆章进来;那年今日在首页)──
function me() {
  return `${pushHTML()}
    <div class="box install"><h3>添加到主屏幕</h3>
      ${installHTML()}<br>
      添加后从桌面图标打开，就像一个 App。</div>
    <button class="btn" id="tour-open">📖 再看一遍使用指引</button>
    <div class="box about"><h3>关于与免责声明</h3><ol>
      <li>本网页由个人出于兴趣整理，非商业用途，不以任何形式盈利，不收费、无广告。</li>
      <li>本网页不代表任何立场。</li>
      <li>日程、图片和记录都整理自公开渠道，图片来源见标注或水印。</li>
      <li>公开日程可能临时变动，请以官方发布为准。</li>
      <li>如有侵权，请来信联系，核实后会尽快删除。</li>
      <li>本网页不收集个人信息。开启提醒时，只保存浏览器生成的推送地址和你勾选的类型，关闭后即删除。</li></ol></div>
    ${adminBox()}
    <p class="foot">数据更新于 ${esc((DATA.generated_at || "").replace("T", " ").replace("+00:00", " UTC"))}</p>`;
}

// ── 路由 ──
function render() {
  const h = decodeURIComponent(location.hash.slice(1) || "home");
  if (h.startsWith("album/")) { albWho = "all"; albTag = h.slice(6); history.replaceState(null, "", "#album"); }   // 直达某个标签
  const tab = h.split("/")[0];
  const view = $("#view");
  document.querySelectorAll(".tabs a").forEach(a => a.classList.toggle("on", a.dataset.tab === (tab === "missions" ? "sched" : tab)));   // 行程汇总算「行程」的二级页
  $("#back").hidden = tab !== "digest" && tab !== "missions" && tab !== "me";
  $("#mark").hidden = tab === "me";
  $("#title").textContent = TITLES[tab] || TITLES.home;
  if (!DATA) return;
  const fn = { home, sched, events, album, me, digest, missions, news }[tab] || home;
  view.innerHTML = fn();
  window.scrollTo(0, 0);
}

document.addEventListener("click", ev => {
  const w = ev.target.closest("[data-who]");
  if (w) { schedWho = w.dataset.who; render(); return; }
  const sv = ev.target.closest("[data-view]");
  if (sv) { schedView = sv.dataset.view; render(); return; }
  const cd = ev.target.closest("[data-day]");
  if (cd) { calDay = cd.dataset.day; calYM = calDay.slice(0, 7); calRedraw(); return; }
  const cm = ev.target.closest("[data-month]");
  if (cm) { calGo(+cm.dataset.month); return; }
  const nw = ev.target.closest("[data-nw]");
  if (nw) { newsWho = nw.dataset.nw; render(); return; }
  const ew = ev.target.closest("[data-ew]");
  if (ew) { evWho = ew.dataset.ew; render(); return; }
  const aw = ev.target.closest("[data-aw]");
  if (aw) {
    albWho = aw.dataset.aw;
    if (albTag && !DATA.photos.some(p => ofWho(p) && p.tags.includes(albTag))) albTag = "";   // 这个人没有这个标签
    render(); return;
  }
  const at = ev.target.closest("[data-at]");
  if (at) {
    const t = at.dataset.at, inLB = at.closest(".lightbox");
    albTag = !inLB && albTag === t ? "" : t;
    if (inLB) $("#lb-close").click();
    render(); return;
  }
  if (ev.target.id === "push-on") {
    const topics = [...document.querySelectorAll(".push input:checked")].map(i => i.value);
    pushDo(() => pushOn(topics));
  }
  if (ev.target.id === "tour-open") openTour();
  if (ev.target.id === "push-off") pushDo(pushOff);
  const ph = ev.target.closest(".photos [data-i]");
  if (ph) openLB(+ph.dataset.i);
});
$("#back").onclick = () => (history.length > 1 ? history.back() : (location.hash = "#home"));

function openLB(i) {
  lbIdx = (i + lbList.length) % lbList.length;
  const p = lbList[lbIdx];
  const v = $("#lb-vid");
  v.pause();
  v.hidden = !p.video;
  $("#lb-img").hidden = !!p.video;
  if (p.video) { v.poster = p.url; v.src = p.video; }
  else { v.removeAttribute("src"); $("#lb-img").src = p.url; }
  $("#lb-cap").innerHTML = esc([p.title, p.date, p.credit && "来源：" + p.credit].filter(Boolean).join(" · "))
    + (p.tags.length ? `<div>${p.tags.map(t => `<button data-at="${esc(t)}">#${esc(t)}</button>`).join("")}</div>` : "");
  $("#lb-edit").hidden = !ADMIN || p.id == null;
  $("#lb-edit").dataset.id = p.id;
  $("#lb").hidden = false;
}
$("#lb-close").onclick = () => { $("#lb-vid").pause(); $("#lb").hidden = true; };
$("#lb-prev").onclick = () => openLB(lbIdx - 1);
$("#lb-next").onclick = () => openLB(lbIdx + 1);
let tx = null;
$("#lb").addEventListener("touchstart", e => (tx = e.target.id === "lb-vid" ? null : e.touches[0].clientX), { passive: true });
$("#lb").addEventListener("touchend", e => {
  if (tx === null) return;
  const dx = e.changedTouches[0].clientX - tx;
  if (Math.abs(dx) > 50) openLB(lbIdx + (dx < 0 ? 1 : -1));
  tx = null;
});

// 月历左右划翻月
let cx = null, cy = 0;
document.addEventListener("touchstart", e => { cx = e.target.closest("#cal") && e.touches.length === 1 ? e.touches[0].clientX : null; cy = e.touches[0].clientY; }, { passive: true });
document.addEventListener("touchend", e => {
  if (cx === null) return;
  const dx = e.changedTouches[0].clientX - cx, dy = e.changedTouches[0].clientY - cy;
  cx = null;
  if (Math.abs(dx) > 50 && Math.abs(dx) > 2 * Math.abs(dy)) calGo(dx < 0 ? 1 : -1);
}, { passive: true });

window.addEventListener("hashchange", render);
let bootVer = null;   // 本次打开时的代码版本
function load() {
  return fetch("data.json", { cache: "no-cache" }).then(r => r.json()).then(d => {
    bootVer = bootVer || d.app_ver;
    if (d.app_ver && d.app_ver !== bootVer && !busy()) { location.reload(); return "正在换新版…"; }
    if (DATA && DATA.generated_at === d.generated_at) return "已是最新";
    const y = DATA ? window.scrollY : 0;   // 后台刷新时别把正在看的位置弹回顶部
    DATA = d;
    adminApply(d);
    render();
    window.scrollTo(0, y);
    pushSync();
    return "已更新";
  }).catch(() => { if (!DATA) $("#view").innerHTML = `<p class="empty">加载失败，请检查网络后刷新</p>`; return "没有网络，稍后再试"; });
}
// 正在看大图、填表单时不打断,下次切回来再更新
const busy = () => !$("#lb").hidden || $("#admin-dlg").open || !$("#tour").hidden || pushBusy || /^(INPUT|TEXTAREA)$/.test(document.activeElement?.tagName);
load().then(tourFirst);
adminCheck();
// 装到桌面的 PWA 从后台切回来不会重新加载页面,不主动拉一次就一直停在旧数据(看照片/视频时不打断)
document.addEventListener("visibilitychange", () => { if (!document.hidden && $("#lb").hidden) load(); });
render();

// ── 下拉更新 ──
// 只在从桌面图标打开时启用:浏览器里自带下拉刷新,iPhone 桌面版没有
if (STANDALONE) {
  document.documentElement.classList.add("ptr-on");   // 关掉安卓自带的,免得刷两次
  const el = $("#ptr"), NEED = 70;
  let y0 = null, x0 = 0, dist = 0, loading = false;
  const show = (d, text) => { el.style.transform = `translate(-50%, ${d}px)`; el.style.opacity = d ? 1 : 0; if (text) el.textContent = text; };
  const reset = () => { y0 = null; dist = 0; el.classList.remove("drag"); };
  addEventListener("touchstart", e => {
    if (loading || e.touches.length !== 1 || window.scrollY > 0 || busy() || e.target.closest("dialog, .lightbox")) return;
    y0 = e.touches[0].clientY; x0 = e.touches[0].clientX; dist = 0;
  }, { passive: true });
  addEventListener("touchmove", e => {
    if (y0 === null) return;
    const dy = e.touches[0].clientY - y0;
    if (window.scrollY > 0 || e.touches.length !== 1 || (!dist && Math.abs(e.touches[0].clientX - x0) > Math.abs(dy))) { reset(); show(0); return; }   // 横划、双指不算
    dist = Math.max(0, dy);
    el.classList.add("drag");
    show(Math.min(dist * .5, 56), dist >= NEED ? "松开更新" : "下拉更新");
  }, { passive: true });
  addEventListener("touchcancel", () => { if (y0 !== null) { reset(); show(0); } });
  addEventListener("touchend", async () => {
    if (y0 === null) return;
    const go = dist >= NEED;
    reset();
    if (!go) { show(0); return; }
    loading = true;
    show(44, "更新中…");
    show(44, await load());
    setTimeout(() => { show(0); loading = false; }, 900);
  });
}
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("sw.js");
  navigator.serviceWorker.addEventListener("message", e => { if (e.data && e.data.go) location.hash = e.data.go; });
}
