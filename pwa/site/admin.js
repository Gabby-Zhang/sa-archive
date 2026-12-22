// 管理员:登录、改行程、改每日简报、删新闻(接口 functions/api/admin.js)。普通访客只会看到「提醒与关于」页底部的登录入口。
"use strict";

let ADMIN = false, ADMIN_DIGESTS = null, adminMsg = "";
const store = (k, v) => { try { if (v === undefined) return JSON.parse(localStorage.getItem(k)); v === null ? localStorage.removeItem(k) : localStorage.setItem(k, JSON.stringify(v)); } catch { return null; } };

async function adminApi(body) {
  const r = await fetch("/api/admin", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const d = await r.json().catch(() => ({}));
  if (r.status === 401 && body.action !== "login") { ADMIN = false; store("admin", null); }
  if (!r.ok) throw new Error(d.error || "没有成功，请稍后再试");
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
  for (const p of ps) {
    if (p.news) { d.news = (d.news || []).filter(n => n.ids[0] !== p.news); continue; }
    if (p.del) d.schedule = d.schedule.filter(e => refOf(e) !== p.ref);
    else d.schedule.filter(e => refOf(e) === p.ref).forEach(e => {
      if (p.set.date) e.date = p.set.date;
      if (p.set.title) { e.title = p.set.title; e.orig = ""; }
      if (p.set.location !== undefined) e.loc = p.set.location;
    });
  }
  d.schedule.sort((a, b) => a.date.localeCompare(b.date));
  if (ADMIN && ADMIN_DIGESTS) d.digests = ADMIN_DIGESTS.filter(x => x.status === "published");
}
function addPatch(p) { store("patches", [...(store("patches") || []), { ...p, at: Date.now() }]); adminApply(DATA); }

// ── 页面上的入口 ──
const adminEditBtn = e => ADMIN && refOf(e) ? `<button class="edit" data-edit="${esc(refOf(e))}" aria-label="编辑这条行程">✏️</button>` : "";
const adminNewsBtn = n => ADMIN && n.ids ? `<button class="edit" data-news="${esc(n.ids[0])}" aria-label="删除这条新闻">🗑️</button>` : "";
function adminBox() {
  const msg = adminMsg ? `<p class="msg" role="status">${esc(adminMsg)}</p>` : "";
  if (ADMIN) return `<div class="box install push admin"><h3>👑 管理员已登录</h3>
      行程：在「行程」页点每条右边的 ✏️<br>新闻：每条右边的 🗑️ 可删除<br>简报：<a href="#digest">每日简报</a>里点「编辑」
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

function editSchedule(ref) {
  const e = DATA.schedule.find(x => refOf(x) === ref);
  if (!e) return;
  const key = e.id != null ? { id: e.id } : { orig: e.o };
  openDlg(`<form method="dialog"><h3>编辑行程</h3>
    <label>日期<input type="date" name="date" value="${esc(e.date)}" required></label>
    <label>标题<textarea name="title" rows="4" required>${esc(e.title)}</textarea></label>
    ${e.orig ? `<p class="hint">原文：${esc(e.orig)}</p>` : ""}
    <label>地点<input type="text" name="location" value="${esc(e.loc)}"></label>
    ${e.id == null ? `<p class="hint">来自官方日历：只改档案馆和手机网页，不动原日历。</p>` : ""}
    <div class="btns"><button type="button" data-do="save">保存</button><button type="button" class="ghost" data-do="close">取消</button>
      <button type="button" class="ghost danger" data-do="del">删除</button></div></form>`);
  const f = dlg().querySelector("form"), del = f.querySelector("[data-do=del]");
  f.querySelector("[data-do=save]").onclick = () => {
    const set = {}, v = n => f.elements[n].value.trim();
    if (v("date") !== e.date) set.date = v("date");
    if (v("title") !== e.title) set.title = v("title");
    if (v("location") !== (e.loc || "")) set.location = v("location");
    if (!Object.keys(set).length) { dlg().close(); return; }
    if (!v("date") || !v("title")) { dlg().querySelector(".msg").textContent = "日期和标题不能为空"; return; }
    run(() => adminApi({ action: "schedule_save", ...key, ...set }), () => addPatch({ ref, set }));
  };
  del.onclick = () => {
    if (!del.dataset.sure) { del.dataset.sure = "1"; del.textContent = "再点一次确认删除"; return; }
    run(() => adminApi({ action: "schedule_delete", ...key }), () => addPatch({ ref, del: true }));
  };
}

function deleteNews(id) {
  const n = (DATA.news || []).find(x => x.ids[0] === id);
  if (!n) return;
  const more = (n.others || []).length;
  openDlg(`<form method="dialog"><h3>删除这条新闻？</h3><p>${esc(n.title)}</p>
    <p class="hint">${more ? `合并在一起的另外 ${more} 家报道也会删除。` : ""}档案馆里也会一起删，以后自动抓取不会再收进来。已经发到 Telegram 的消息不受影响。</p>
    <div class="btns"><button type="button" data-do="del">删除</button><button type="button" class="ghost" data-do="close">取消</button></div></form>`);
  dlg().querySelector("[data-do=del]").onclick = () => run(() => adminApi({ action: "news_delete", ids: n.ids }), () => addPatch({ news: id }));
}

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
  else if (t.dataset.news) deleteNews(t.dataset.news);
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
