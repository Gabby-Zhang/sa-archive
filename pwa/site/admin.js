// 管理员:登录,改首页海报 / 行程 / 新闻 / 大事记 / 相册 / 每日简报(接口 functions/api/admin.js)。普通访客只会看到「提醒与关于」页底部的登录入口。
"use strict";

let ADMIN = false, ADMIN_DIGESTS = null, adminMsg = "";
const store = (k, v) => { try { if (v === undefined) return JSON.parse(localStorage.getItem(k)); v === null ? localStorage.removeItem(k) : localStorage.setItem(k, JSON.stringify(v)); } catch { return null; } };

async function adminApi(body) {
  const r = await fetch("/api/admin", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const d = await r.json().catch(() => ({}));
  if (r.status === 401 && body.action !== "login") { ADMIN = false; store("admin", null); }
  if (!r.ok) throw new Error(d.error || "没有成功，请稍后再试");
  return d;
}

// 只有登录过的手机才去问接口,普通访客不发这个请求
async function adminCheck() {
  if (!store("admin")) return;
  try {
    const d = await (await fetch("/api/admin", { cache: "no-store" })).json();
    ADMIN = d.admin === true;
    ADMIN_DIGESTS = d.digests || null;
    if (!ADMIN) store("admin", null);
  } catch { return; }
  if (DATA) { adminApply(DATA); keepScroll(); }
}
function keepScroll() { const y = window.scrollY; render(); window.scrollTo(0, y); }

// ── 改完先在本机生效:data.json 要等下次部署(约 30 分钟)才更新 ──
const refOf = e => e.id != null ? "id:" + e.id : e.o ? "o:" + e.o.join("|") : "";
function adminApply(d) {
  const ps = (store("patches") || []).filter(p => !(Date.parse(d.generated_at) >= p.at));   // 数据比修改新 = 已经包含了
  store("patches", ps.length ? ps : null);
  d.solo = d.solo || [];
  for (const p of ps) {
    if (p.news) {
      if (!p.set) d.news = (d.news || []).filter(n => n.ids[0] !== p.news);
      else (d.news || []).filter(n => n.ids[0] === p.news).forEach(n => {
        if (p.set.title && p.set.title !== n.title) { n.orig = n.orig || n.title; n.title = p.set.title; }
        if (p.set.p) n.p = p.set.p;
      });
      continue;
    }
    if (p.add) {
      const list = d[p.add] = d[p.add] || [], id = x => p.add === "news" ? x.ids[0] : x.id;
      if (!list.some(x => id(x) === id(p.row))) list.push({ ...p.row });
      continue;
    }
    if (p.moment != null) {      // 盖在原条目上:「相关内容」链接等这里改不到的字段要留着
      const old = [...d.moments, ...d.solo].find(m => m.id === p.moment), other = m => m.id !== p.moment;
      d.moments = d.moments.filter(other);
      d.solo = d.solo.filter(other);
      if (p.row) (["ss", "ga"].includes(p.row.p) ? d.solo : d.moments).push({ ...old, ...p.row });
      continue;
    }
    if (p.pin !== undefined) { d.pinned = p.pin !== null; if (d.pinned) d.featured = { id: p.pin }; continue; }
    if (p.photos) {
      const hit = x => p.photos.includes(x.id), all = d.albums.flatMap(a => a.photos.map(ph => ({ ...ph, al: a.name })));
      if (p.set) all.filter(hit).forEach(x => { const { album = x.al, ...rest } = p.set; Object.assign(x, rest, { al: album }); });
      d.albums = groupAlbums(p.set ? all : all.filter(x => !hit(x)));
      continue;
    }
    if (p.del) d.schedule = d.schedule.filter(e => refOf(e) !== p.ref);
    else d.schedule.filter(e => refOf(e) === p.ref).forEach(e => {
      if (p.set.date) e.date = p.set.date;
      if (p.set.title) { e.title = p.set.title; e.orig = ""; }
      if (p.set.location !== undefined) e.loc = p.set.location;
    });
  }
  if (ps.length) {
    d.schedule.sort((a, b) => a.date.localeCompare(b.date));
    [d.moments, d.solo].forEach(l => l.sort((a, b) => b.date.localeCompare(a.date)));
    (d.news || []).sort((a, b) => b.at.localeCompare(a.at));
    const top = d.pinned && d.moments.find(m => m.id === d.featured?.id);
    d.pinned = !!top;
    d.featured = top || d.moments[0] || null;
  }
  if (ADMIN && ADMIN_DIGESTS) d.digests = ADMIN_DIGESTS.filter(x => x.status === "published");
}
function addPatch(p) { store("patches", [...(store("patches") || []), { ...p, at: Date.now() }]); adminApply(DATA); }

// ── 页面上的入口 ──
const adminEditBtn = e => ADMIN && refOf(e) ? `<button class="edit" data-edit="${esc(refOf(e))}" aria-label="编辑这条行程">✏️</button>` : "";
const adminNewsBtn = n => ADMIN && n.ids ? `<button class="edit" data-news="${esc(n.ids[0])}" aria-label="编辑这条新闻">✏️</button>` : "";
const adminBtn = (kind, id, label, text = "✏️") => ADMIN && id != null ? `<button class="edit" data-ed="${kind}" data-id="${esc(id)}" aria-label="${label}">${text}</button>` : "";
const adminAdd = (kind, label) => ADMIN ? `<button class="btn add" data-ed="${kind}">＋ ${label}</button>` : "";
const EDITORS = { poster: () => editPoster(), event: id => editEvent(+id), photo: id => editPhoto(+id), album: id => editAlbum(id),
  "add-schedule": () => addSchedule(), "add-news": () => addNews(), "add-event": () => addEvent() };
function adminBox() {
  const msg = adminMsg ? `<p class="msg" role="status">${esc(adminMsg)}</p>` : "";
  if (ADMIN) return `<div class="box install push admin"><h3>👑 管理员已登录</h3>
      行程、新闻、大事记：点每条的 ✏️ 改或删，页面上方「＋」添加<br>
      相册：合集里点「编辑合集」；单张点开大图再点 ✏️<br>首页海报：点海报左上角 ✏️<br>
      简报：<a href="#digest">每日简报</a>里点「编辑」<br>改完自己马上看到，访客约 30 分钟后看到。
      <div class="btns"><button class="ghost" id="admin-out">退出登录</button></div>${msg}</div>`;
  return `<details class="box install push admin" ${adminMsg ? "open" : ""}><summary>管理员登录</summary>
      <form id="admin-form"><input type="text" name="username" value="sa-archive" autocomplete="username" hidden>
      <input type="password" name="password" autocomplete="current-password" placeholder="密码" aria-label="密码" required>
      <div class="btns"><button>登录</button></div></form>${msg}</details>`;
}
function adminDigest() {
  const ds = ADMIN_DIGESTS || [];
  return ds.map(d => `<div class="box digest"><div class="dg-day">${esc(d.day)} · ${wd(d.day)}${d.status === "published" ? "" : " · 🚫 已撤下"}
      <button class="edit" data-digest="${esc(d.day)}">✏️ 编辑</button></div>${esc(d.text)}</div>`).join("") || `<p class="empty">还没有简报</p>`;
}

// ── 编辑弹窗 ──
const dlg = () => document.querySelector("#admin-dlg");
function openDlg(html) { dlg().innerHTML = html + `<p class="msg" role="alert"></p>`; dlg().showModal(); }
async function run(job, done) {
  const bs = dlg().querySelectorAll("button");
  bs.forEach(b => (b.disabled = true));
  dlg().querySelector(".msg").textContent = "正在保存…";
  try { await job(); done(); dlg().close(); keepScroll(); }
  catch (e) { dlg().querySelector(".msg").textContent = e.message; }
  bs.forEach(b => (b.disabled = false));
}

// 通用表单。fields: [name, 标签, 类型, 现值, 附加(下拉选项 / 占位文字)];save 只拿到改动过的字段
// (网页显示的是机翻,没动的不能拿去覆盖原文;新增时 isNew=true,全部字段都给)
const PEOPLE_OPT = [["sa", "两人"], ["ss", "塞若内"], ["ga", "阿塔尔"]];
function fieldHTML([name, label, type, value, extra]) {
  const v = esc(value ?? ""), ph = typeof extra === "string" ? ` placeholder="${esc(extra)}"` : "";
  const input = type === "area" ? `<textarea name="${name}" rows="${name === "title" ? 3 : 4}"${ph}>${v}</textarea>`
    : type === "select" ? `<select name="${name}">${extra.map(([k, l]) => `<option value="${esc(k)}" ${k === (value ?? "") ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`
      : `<input type="${type}" name="${name}" value="${v}"${ph}>`;
  return `<label>${label}${input}</label>`;
}
function formDlg({ head, fields, hint = [], need = [], isNew = false, save, extra = [], del }) {
  openDlg(`<form method="dialog"><h3>${esc(head)}</h3>${fields.map(fieldHTML).join("")}
    ${hint.filter(Boolean).map(h => `<p class="hint">${esc(h)}</p>`).join("")}
    <div class="btns"><button type="button" data-do="save">${isNew ? "添加" : "保存"}</button><button type="button" class="ghost" data-do="close">取消</button>
      ${extra.map((x, i) => `<button type="button" class="ghost" data-x="${i}">${esc(x.label)}</button>`).join("")}
      ${del ? `<button type="button" class="ghost danger" data-do="del">删除</button>` : ""}</div></form>`);
  const f = dlg().querySelector("form"), v = n => f.elements[n].value.trim();
  const was = Object.fromEntries(fields.map(([n]) => [n, v(n)]));      // 从控件里读,免得换行写法不同被当成改动
  f.querySelector("[data-do=save]").onclick = () => {
    const miss = fields.find(([n]) => need.includes(n) && !v(n));
    if (miss) { dlg().querySelector(".msg").textContent = `${miss[1]}不能为空`; return; }
    const set = {};
    fields.forEach(([n]) => { if (isNew || v(n) !== was[n]) set[n] = v(n); });
    if (!Object.keys(set).length) { dlg().close(); return; }
    run(() => save(set), () => {});
  };
  extra.forEach((x, i) => (f.querySelector(`[data-x="${i}"]`).onclick = () => run(x.run, () => {})));
  if (del) f.querySelector("[data-do=del]").onclick = ev => {
    if (!ev.target.dataset.sure) { ev.target.dataset.sure = "1"; ev.target.textContent = "再点一次确认删除"; return; }
    run(del, () => {});
  };
}

// ── 行程 ──
function editSchedule(ref) {
  const e = DATA.schedule.find(x => refOf(x) === ref);
  if (!e) return;
  const key = e.id != null ? { id: e.id } : { orig: e.o };
  formDlg({ head: "编辑行程", need: ["date", "title"],
    fields: [["date", "日期", "date", e.date], ["title", "标题", "area", e.title], ["location", "地点", "text", e.loc]],
    hint: [e.orig && `原文：${e.orig}`, e.id == null && "来自官方日历：只改档案馆和手机网页，不动原日历。"],
    save: async set => { await adminApi({ action: "schedule_save", ...key, ...set }); addPatch({ ref, set }); },
    del: async () => { await adminApi({ action: "schedule_delete", ...key }); addPatch({ ref, del: true }); } });
}
function addSchedule() {
  formDlg({ head: "添加行程", isNew: true, need: ["date", "title"],
    fields: [["p", "人物", "select", schedWho === "all" ? "ss" : schedWho, PEOPLE_OPT], ["date", "日期", "date", schedView === "cal" && calDay || iso(today())],
      ["title", "标题", "area", "", "写上时间（如 20:15，巴黎时间）就会在开始前提醒访客"], ["location", "地点", "text", ""], ["url", "链接（可不填）", "url", ""]],
    hint: ["网页只显示前后 60 天的行程。"],
    save: async s => {
      const { id } = await adminApi({ action: "schedule_add", ...s });
      addPatch({ add: "schedule", row: { id, date: s.date, p: s.p, title: s.title, orig: "", loc: s.location, src: "手动", url: s.url } });
    } });
}

// ── 新闻 ──
function editNews(id) {
  const n = (DATA.news || []).find(x => x.ids[0] === id);
  if (!n) return;
  const more = (n.others || []).length;
  formDlg({ head: "编辑新闻", need: ["title"],
    fields: [["title", "中文标题", "area", n.title], ["p", "人物", "select", n.p, PEOPLE_OPT]],
    hint: [n.orig && `原文：${n.orig}`, "标题只改手机网页上的中文，原文不动。",
      `删除后档案馆里也没有了，自动抓取不会再收进来${more ? `；合并在一起的另外 ${more} 家报道一起删` : ""}。已经发到 Telegram 的不受影响。`],
    save: async set => { await adminApi({ action: "news_save", ids: n.ids, ...set }); addPatch({ news: id, set }); },
    del: async () => { await adminApi({ action: "news_delete", ids: n.ids }); addPatch({ news: id }); } });
}
function addNews() {
  formDlg({ head: "添加新闻", isNew: true, need: ["url", "title", "date"],
    fields: [["url", "链接", "url", "", "https://"], ["title", "标题", "area", ""], ["p", "人物", "select", newsWho === "all" ? "sa" : newsWho, PEOPLE_OPT],
      ["source", "媒体（可不填）", "text", ""], ["date", "日期", "date", iso(today())]],
    hint: ["两人和塞若内的留 30 天，阿塔尔的留 7 天，更早的网页不显示。"],
    save: async s => {
      const { id, source } = await adminApi({ action: "news_add", ...s });
      addPatch({ add: "news", row: { ids: [id], at: s.date, p: s.p, title: s.title, orig: "", src: source, url: s.url } });
    } });
}

// ── 大事记 ──
// 和 app_pages/1_📅_大事记.py 的 EVENT_TAG_OPTIONS 一致,加新标签要一起改
const EVENT_TAGS = ["📰 新闻报道", "📅 大事记", "🗓️ 日常行程", "⭐ 重要行程/事件", "📣 重大宣布", "💌 重要分享", "📸 IG 快拍", "📷 IG 帖子",
  "🎵 TikTok", "🐦 X/Twitter", "▶️ YouTube", "🎙️ 采访", "💬 互相提及", "📋 官方声明", "⚪ 其他"];
const WHO_DB = { "Stéphane Séjourné": "ss", "Gabriel Attal": "ga", "S&A": "sa", "两人": "sa" };
const firstImg = raw => {     // = build_data.img_url
  const u = (raw || "").split(/[\n,]/)[0].trim(), m = u.match(/\/file\/d\/([^/]+)/) || (u.includes("drive.google.com") && u.match(/id=([^&]+)/));
  return m ? "https://lh3.googleusercontent.com/d/" + m[1] : u;
};
const toMoment = r => ({ id: r.id, p: WHO_DB[r.person], date: String(r.date).slice(0, 10), title: r.title, note: r.note || "",
  tag: (r.tag || "").split(" · ")[0].trim(), img: firstImg(r.image_url), url: r.source_url || "" });
// 网页上放不放:= build_data.moments(单人的自动同步日常行程不放)
const eventShown = r => WHO_DB[r.person] === "sa" || (WHO_DB[r.person] && !((r.tag || "").startsWith("🗓️ 日常行程") && r.source === "行程同步"));
const eventForm = r => [["date", "日期", "date", String(r.date).slice(0, 10)], ["title", "标题", "area", r.title],
  ["tag", "类型", "select", r.tag || "", [["", "（不选）"], ...[...new Set([...EVENT_TAGS, r.tag].filter(Boolean))].map(t => [t, t])]],
  ["note", "备注", "area", r.note], ["url", "链接", "url", r.source_url], ["img", "图片链接（一行一个，网页显示第一张）", "area", r.image_url]];
async function editEvent(id) {
  // 网页上的标签、图片是处理过的,编辑要用库里的原样
  openDlg(`<form method="dialog"><p>正在读取…</p><div class="btns"><button type="button" class="ghost" data-do="close">取消</button></div></form>`);
  const box = dlg().firstElementChild;
  let r;
  try { ({ row: r } = await adminApi({ action: "event_get", id })); }
  catch (e) { if (box.isConnected) { box.querySelector("p").textContent = "没有读到"; dlg().querySelector(".msg").textContent = e.message; } return; }
  if (!dlg().open || !box.isConnected) return;       // 等的时候点了取消
  const isTop = DATA.pinned && DATA.featured?.id === id;
  formDlg({ head: "编辑大事记", need: ["date", "title"],
    fields: [...eventForm(r), ["p", "人物", "select", WHO_DB[r.person] || "", PEOPLE_OPT]],
    hint: ["人物改成一个人，会移到大事记里那个人的分类，首页和月历不再显示。"],
    save: async set => { const { row } = await adminApi({ action: "event_save", id, ...set }); addPatch(eventShown(row) ? { moment: id, row: toMoment(row) } : { moment: id }); },
    extra: WHO_DB[r.person] !== "sa" ? [] : [isTop ? { label: "取消首页置顶", run: () => pin(null) } : { label: "放到首页海报", run: () => pin(id) }],
    del: async () => { await adminApi({ action: "event_delete", id }); addPatch({ moment: id }); } });
}
function addEvent() {
  formDlg({ head: "添加大事记", isNew: true, need: ["date", "title"],
    fields: [["p", "人物", "select", evWho, PEOPLE_OPT], ...eventForm({ date: iso(today()), title: "", tag: "📅 大事记", note: "", source_url: "", image_url: "" })],
    hint: ["档案馆里也有。只有两人的会上首页和月历。"],
    save: async s => { const { row } = await adminApi({ action: "event_add", ...s }); addPatch({ moment: row.id, row: toMoment(row) }); evWho = WHO_DB[row.person]; } });
}
async function pin(id) { await adminApi({ action: "featured_set", id }); addPatch({ pin: id }); }
function editPoster() {
  const top = DATA.pinned ? String(DATA.featured.id) : "";
  formDlg({ head: "首页海报", fields: [["id", "显示哪一条", "select", top, [["", "自动：最新的一条"], ...DATA.moments.map(m => [String(m.id), `${m.date} ${m.title.slice(0, 40)}`])]]],
    hint: ["要改标题或换图，点「编辑这条」。首页其他内容来自各个标签页，在那边改。"],
    save: s => pin(s.id ? +s.id : null) });
  const b = document.createElement("button");
  Object.assign(b, { type: "button", className: "ghost", textContent: "编辑这条", onclick: () => { dlg().close(); editEvent(DATA.featured.id); } });
  dlg().querySelector(".btns").append(b);
}

// ── 相册 ──
const allPhotos = () => DATA.albums.flatMap(a => a.photos.map(ph => ({ ...ph, al: a.name })));
const isLoose = name => /^\d{4}-\d{2} 零散$/.test(name);         // 没有合集名的按月归在一起
const photoOpts = () => [["", "待定"], ...PEOPLE_OPT];
function groupAlbums(photos) {      // = build_data.albums
  const g = new Map();
  photos.sort((a, b) => b.date.localeCompare(a.date) || b.id - a.id).forEach(({ al, ...ph }) => {
    const name = !al || isLoose(al) ? `${ph.date.slice(0, 7)} 零散` : al;
    g.set(name, [...(g.get(name) || []), ph]);
  });
  return [...g].map(([name, ps]) => {
    const who = [...new Set(ps.map(x => x.p).filter(Boolean))], cr = [...new Set(ps.map(x => x.credit).filter(Boolean))].sort();
    return { name, p: who.length > 1 ? "sa" : who[0] || "", credit: cr.slice(0, 2).join(" / "), date: ps[0].date, photos: ps };
  }).sort((a, b) => b.date.localeCompare(a.date));
}
// 改完后原来的合集可能没了(改名 / 移走最后一张),换到照片现在所在的合集
function afterPhotos(ids, patch) {
  $("#lb-close").click();
  addPatch({ photos: ids, ...patch });
  const cur = decodeURIComponent(location.hash.slice(1)).replace(/^album\//, "");
  if (DATA.albums.some(a => a.name === cur)) return;
  const to = DATA.albums.find(a => a.photos.some(x => ids.includes(x.id)));
  history.replaceState(null, "", to ? albumHref(to) : "#album");
}
const cleanAlbum = set => set.album === undefined ? set : { ...set, album: set.album.replace(/^[#＃]+\s*/, "") };
function editPhoto(id) {
  const ph = allPhotos().find(x => x.id === id);
  if (!ph) return;
  const what = ph.video ? "视频" : "照片";
  formDlg({ head: `编辑${what}`, need: ["date"].concat(ph.p ? ["p"] : []),
    fields: [["title", "说明", "area", ph.title], ["p", "人物", "select", ph.p, photoOpts()], ["date", "日期", "date", ph.date],
      ["credit", "来源", "text", ph.credit, "© European Union / @gabrielattal"], ["album", "合集（留空 = 零散）", "text", isLoose(ph.al) ? "" : ph.al]],
    hint: [`「移出网页」只是不在这里显示，档案馆图库里还在；「删除」连图库一起删，找不回来。`],
    save: async set => { set = cleanAlbum(set); await adminApi({ action: "photos_save", ids: [id], ...set }); afterPhotos([id], { set }); },
    extra: [{ label: "移出网页", run: async () => { await adminApi({ action: "photos_save", ids: [id], hide: true }); afterPhotos([id], {}); } }],
    del: async () => { await adminApi({ action: "photos_delete", ids: [id] }); afterPhotos([id], {}); } });
}
function editAlbum(name) {
  const a = DATA.albums.find(x => x.name === name);
  if (!a) return;
  const ids = a.photos.map(x => x.id), one = k => new Set(a.photos.map(x => x[k])).size === 1 ? a.photos[0][k] : null;
  const p = one("p"), credit = one("credit");
  formDlg({ head: `编辑合集（${count(a.photos)}）`, need: isLoose(name) ? [] : ["album"],
    fields: [["album", "合集名", "text", isLoose(name) ? "" : name], ["p", "人物", "select", p ?? "-", p === null ? [["-", "（各张不同，不改）"], ...PEOPLE_OPT] : p ? PEOPLE_OPT : photoOpts()],
      ["credit", "来源", "text", credit, credit === null ? "各张不同，填了就全部换成这个" : ""]],
    hint: ["会改到合集里的每一张。改成已有的合集名就会并到一起。单张点开大图再点 ✏️。"],
    save: async set => { set = cleanAlbum(set); await adminApi({ action: "photos_save", ids, ...set }); afterPhotos(ids, { set }); },
    extra: [{ label: "整个移出网页", run: async () => { await adminApi({ action: "photos_save", ids, hide: true }); afterPhotos(ids, {}); } }] });
}

// ── 每日简报 ──
function editDigest(day) {
  const d = ADMIN_DIGESTS.find(x => x.day === day);
  if (!d) return;
  const on = d.status === "published", drop = new Set();
  let lines = d.text.split("\n");
  openDlg(`<form method="dialog"><h3>${esc(day)} 简报</h3><p class="hint">点有错的行划掉，保存后就删除；要改字点「改文字」。</p>
    <div class="lines"></div><textarea name="text" rows="14" aria-label="简报全文" hidden></textarea>
    <div class="btns"><button type="button" data-do="save">${on ? "保存" : "保存并发布"}</button>
      <button type="button" class="ghost" data-do="text">改文字</button><button type="button" class="ghost" data-do="close">取消</button>
      ${on ? `<button type="button" class="ghost danger" data-do="off">从网页撤下</button>` : ""}</div></form>`);
  const f = dlg().querySelector("form"), ta = f.elements.text, box = f.querySelector(".lines"), tb = f.querySelector("[data-do=text]");
  const left = () => lines.filter((_, i) => !drop.has(i)).join("\n");
  const draw = () => (box.innerHTML = lines.map((l, i) => l.trim() ? `<button type="button" data-i="${i}" aria-pressed="${drop.has(i)}">${esc(l)}</button>` : "").join(""));
  draw();
  box.onclick = ev => {
    const b = ev.target.closest("[data-i]");
    if (!b) return;
    const i = +b.dataset.i;
    drop.has(i) ? drop.delete(i) : drop.add(i);
    b.setAttribute("aria-pressed", drop.has(i));
  };
  tb.onclick = () => {
    if (ta.hidden) ta.value = left();
    else { lines = ta.value.split("\n"); drop.clear(); draw(); }
    ta.hidden = !ta.hidden; box.hidden = !ta.hidden;
    tb.textContent = ta.hidden ? "改文字" : "按行删";
  };
  const save = (body, patch) => run(() => adminApi({ action: "digest_save", day, ...body }), () => { Object.assign(d, patch); adminApply(DATA); });
  f.querySelector("[data-do=save]").onclick = () => {
    const text = (ta.hidden ? left() : ta.value).trim();
    if (!text) { dlg().querySelector(".msg").textContent = "全删光了，要整篇不要请点「从网页撤下」"; return; }
    save({ text }, { text, status: "published" });
  };
  if (on) f.querySelector("[data-do=off]").onclick = () => save({ withdraw: true }, { status: "rejected" });
}

document.addEventListener("click", async ev => {
  const t = ev.target.closest("button");
  if (!t) return;
  if (t.dataset.edit) { ev.preventDefault(); editSchedule(t.dataset.edit); }
  else if (t.dataset.news) editNews(t.dataset.news);
  else if (t.dataset.ed) EDITORS[t.dataset.ed](t.dataset.id);
  else if (t.dataset.digest) editDigest(t.dataset.digest);
  else if (t.dataset.do === "close") dlg().close();
  else if (t.id === "admin-out") {
    t.disabled = true;
    try { await adminApi({ action: "logout" }); ADMIN = false; ADMIN_DIGESTS = null; store("admin", null); adminMsg = "已退出登录"; }
    catch (e) { adminMsg = e.message; }
    keepScroll();
  }
});
document.addEventListener("submit", async ev => {
  if (ev.target.closest("#admin-dlg")) { ev.preventDefault(); return; }   // 输入框里按回车不关弹窗
  if (ev.target.id !== "admin-form") return;
  ev.preventDefault();
  const b = ev.target.querySelector("button");
  b.disabled = true;
  try {
    await adminApi({ action: "login", password: ev.target.elements.password.value });
    store("admin", 1);
    adminMsg = "";
    await adminCheck();
    if (!ADMIN) { adminMsg = "登录没有保存下来，请检查浏览器是否禁用了 Cookie"; keepScroll(); }
  } catch (e) { adminMsg = e.message; keepScroll(); }
});
