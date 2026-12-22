// Cloudflare Pages Function:/api/admin —— 手机网页的管理员登录 + 改各标签页的内容。
//   GET                       是否已登录;已登录时附最近 14 天的简报(含已撤下的)
//   POST {action:"login"|"logout"|ACTIONS 里的任一个, …}
// 只有一个密码(GitHub secret PWA_ADMIN_PASSWORD → pwa_deploy.yml 写成 Pages 变量 ADMIN_PASSWORD),
// 和 Streamlit 后台的账号无关。登录态是签名 cookie;改密码后旧登录全部失效。
// 行程修正的写法必须和 utils/schedule_overrides.py 一致(同一张 profile_items,Streamlit 后台也读写)。
const COOKIE = "sa_admin", DAYS = 30, MIN_PWD = 12;
const FAIL_MAX = 15, FAIL_MINUTES = 15;      // 全站合计,输错太多次先锁一会儿(已登录的不受影响)
const SS = "Stéphane Séjourné", PEOPLE = { ss: SS, ga: "Gabriel Attal", sa: "S&A" }, OV = { person: "S&A", section: "schedule_override" };
const enc = new TextEncoder();
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("");

const json = (status, body, headers = {}) => new Response(JSON.stringify(body), {
  status, headers: { "content-type": "application/json", "cache-control": "no-store", ...headers } });
class Bad extends Error {}

// ── 登录态 ──
async function hmac(env, text) {
  const k = await crypto.subtle.importKey("raw", enc.encode(`${env.ADMIN_PASSWORD}\n${env.SUPABASE_SERVICE_KEY}`),
    { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return hex(await crypto.subtle.sign("HMAC", k, enc.encode(text)));
}
function same(a, b) {
  let d = a.length ^ b.length;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i % (b.length || 1));
  return d === 0;
}
async function loggedIn(request, env) {
  const m = (request.headers.get("cookie") || "").match(/(?:^|;\s*)sa_admin=(\d+)\.([0-9a-f]{64})(?:;|$)/);
  return !!m && Number(m[1]) > Date.now() && same(m[2], await hmac(env, `session:${m[1]}`));
}
const cookie = (v, age) => ({ "set-cookie": `${COOKIE}=${v}; Path=/api/admin; Max-Age=${age}; HttpOnly; Secure; SameSite=Strict` });

// ── Supabase ──
async function db(env, method, table, params, body) {
  const q = new URLSearchParams(params || {});
  const r = await fetch(`${env.SUPABASE_URL.replace(/\/$/, "")}/rest/v1/${table}?${q}`, {
    method, body: body === undefined ? undefined : JSON.stringify(body),
    headers: { apikey: env.SUPABASE_SERVICE_KEY, authorization: `Bearer ${env.SUPABASE_SERVICE_KEY}`,
      "content-type": "application/json", prefer: "return=representation" } });
  if (!r.ok) throw new Error(`${table} HTTP ${r.status}`);
  return r.json();
}
const audit = (env, action, table, id, detail) => db(env, "POST", "audit_log", null, {
  admin_name: "手机网页", admin_role: "super", action, table_name: table,
  record_id: id == null ? null : String(id), detail: detail.slice(0, 200) }).catch(() => {});

// ── 行程修正(= utils/schedule_overrides.py)──
async function fingerprint(person, day, title) {
  const norm = (title || "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
  return hex(await crypto.subtle.digest("MD5", enc.encode(`${person}|${day}|${norm}`)));
}
const ovWhere = key => ({ person: `eq.${OV.person}`, section: `eq.${OV.section}`, key: `eq.${key}` });
async function saveOverride(env, person, day, title, hide, to) {
  const key = await fingerprint(person, day, title);
  await db(env, "DELETE", "profile_items", ovWhere(key));
  await db(env, "POST", "profile_items", null, { ...OV, key,
    value: JSON.stringify({ person, date: day, title, hide, ...(to ? { to } : {}) }) });
}

const isDay = s => typeof s === "string" && /^\d{4}-\d{2}-\d{2}$/.test(s) && !isNaN(Date.parse(s));
const line = (s, max) => {
  if (typeof s !== "string" || s.length > max) throw new Bad("内容太长或格式不对");
  return s.replace(/\s+/g, " ").trim();
};
const need = (s, what) => { if (!s) throw new Bad(`${what}不能为空`); return s; };
const asDay = s => { if (!isDay(s)) throw new Bad("日期不对"); return s; };
const asPerson = p => { if (!Object.hasOwn(PEOPLE, p)) throw new Bad("人物不对"); return PEOPLE[p]; };
const link = s => {                                                  // 网页会把它变成可点的链接,只收 http(s)
  s = line(s ?? "", 2000);
  if (s && !/^https?:\/\/[^\s"'<>]+$/i.test(s)) throw new Bad("链接要以 http 开头");
  return s;
};
const intId = (v, what) => { if (!Number.isSafeInteger(v)) throw new Bad(`找不到这${what}`); return v; };

// 只收改动过的字段:网页上显示的是机翻,没动的不能拿去覆盖原文
function changes(b) {
  const c = {};
  if (b.date !== undefined) { if (!isDay(b.date)) throw new Bad("日期不对"); c.date = b.date; }
  if (b.title !== undefined) { c.title = line(b.title, 500); if (!c.title) throw new Bad("标题不能为空"); }
  if (b.location !== undefined) c.location = line(b.location, 300);
  return c;
}

// ref:{id} = schedule 表的行;{orig:[日期, 标题]} = 官方日历条目(改不了源,只记修正)
async function scheduleRow(env, id) {
  if (!Number.isSafeInteger(id)) throw new Bad("找不到这条行程");
  const [row] = await db(env, "GET", "schedule", { select: "id,person,event_date,title,location", id: `eq.${id}` });
  if (!row) throw new Bad("这条行程已经不在了，等网页更新后再看");
  return { ...row, day: String(row.event_date).slice(0, 10), title: row.title || "" };
}
function origRef(o) {
  if (!Array.isArray(o) || !isDay(o[0]) || typeof o[1] !== "string" || !o[1] || o[1].length > 1000) throw new Bad("找不到这条行程");
  return o;
}

async function scheduleSave(env, b) {
  const c = changes(b);
  if (!Object.keys(c).length) throw new Bad("没有改动");
  if (b.id != null) {
    const r = await scheduleRow(env, b.id);
    const day = c.date || r.day, title = c.title || r.title;
    await db(env, "PATCH", "schedule", { id: `eq.${r.id}` },
      { event_date: day, title, ...(c.location !== undefined ? { location: c.location } : {}) });
    const oldKey = await fingerprint(r.person, r.day, r.title), newKey = await fingerprint(r.person, day, title);
    await db(env, "DELETE", "profile_items", ovWhere(newKey));      // 改回曾经隐藏过的写法时,别把自己藏掉
    if (newKey !== oldKey)
      await saveOverride(env, r.person, r.day, r.title, true, { date: day, title, location: c.location ?? r.location ?? "" });
    await audit(env, "update", "schedule", r.id, `${r.person} ${r.day} ${r.title.slice(0, 60)} → ${day} ${title}`);
  } else {
    const [day, title] = origRef(b.orig);
    const [old] = await db(env, "GET", "profile_items", { select: "value", ...ovWhere(await fingerprint(SS, day, title)) });
    let prev = {};
    try { prev = JSON.parse(old.value).to || {}; } catch { /* 之前没改过 */ }
    const to = { date: day, title, ...prev, ...c };
    await saveOverride(env, SS, day, title, false, to);
    await audit(env, "update", "schedule", null, `${SS} ${day} ${title.slice(0, 60)} → ${to.date} ${to.title}`);
  }
}

async function scheduleDelete(env, b) {
  if (b.id != null) {
    const r = await scheduleRow(env, b.id);
    await db(env, "DELETE", "schedule", { id: `eq.${r.id}` });
    await saveOverride(env, r.person, r.day, r.title, true);
    await audit(env, "delete", "schedule", r.id, `${r.person} ${r.day} ${r.title}`);
  } else {
    const [day, title] = origRef(b.orig);
    await saveOverride(env, SS, day, title, true);
    await audit(env, "delete", "schedule", null, `${SS} ${day} ${title}`);
  }
}

async function scheduleAdd(env, b) {
  const row = { person: asPerson(b.p), event_date: asDay(b.date), title: need(line(b.title, 500), "标题"),
    location: line(b.location ?? "", 300), source_url: link(b.url), description: "[MANUAL] 手机网页" };
  const dup = await db(env, "GET", "schedule", { select: "id", person: `eq.${row.person}`, event_date: `eq.${row.event_date}`,
    title: `eq.${row.title}`, limit: "1" });
  if (dup.length) throw new Bad("这条行程已经有了");
  const [r] = await db(env, "POST", "schedule", null, row);
  await audit(env, "insert", "schedule", r.id, `${row.person} ${row.event_date} ${row.title}`);
  return { id: r.id };
}

// ── 大事记 ──
const EV_COLS = "id,date,person,title,note,tag,image_url,source_url";
function eventFields(b) {      // 只收传来的字段;note / 图片可多行
  const c = {}, text = (s, max) => { if (typeof s !== "string" || s.length > max) throw new Bad("内容太长或格式不对"); return s.trim(); };
  if (b.date !== undefined) c.date = asDay(b.date);
  if (b.p !== undefined) c.person = asPerson(b.p);
  if (b.title !== undefined) c.title = need(line(b.title, 500), "标题");
  if (b.tag !== undefined) c.tag = line(b.tag, 60);
  if (b.note !== undefined) c.note = text(b.note, 5000);
  if (b.url !== undefined) c.source_url = link(b.url);
  if (b.img !== undefined) c.image_url = text(b.img, 8000).split(/[\n,，]+/).map(link).filter(Boolean).join("\n");
  return c;
}
async function eventRow(env, b) {
  const [row] = await db(env, "GET", "events", { select: EV_COLS, id: `eq.${intId(b.id, "条大事记")}` });
  if (!row) throw new Bad("这条大事记已经不在了，等网页更新后再看");
  return row;
}
async function eventAdd(env, b) {
  const row = { person: PEOPLE.sa, tag: "", note: "", source_url: "", image_url: "", ...eventFields(b), source: "手机网页" };
  asDay(row.date); need(row.title, "标题");
  const dup = await db(env, "GET", "events", { select: "id", date: `eq.${row.date}`, person: `eq.${row.person}`, title: `eq.${row.title}`, limit: "1" });
  if (dup.length) throw new Bad("这条大事记已经有了");
  const [r] = await db(env, "POST", "events", null, row);
  await audit(env, "insert", "events", r.id, row.title);
  return { row: r };
}
async function eventSave(env, b) {
  const c = eventFields(b), old = await eventRow(env, b);
  if (!Object.keys(c).length) throw new Bad("没有改动");
  const [r] = await db(env, "PATCH", "events", { id: `eq.${old.id}` }, c);
  await audit(env, "update", "events", old.id, `${old.title.slice(0, 80)} → ${Object.values(c).join(" · ")}`);
  return { row: r };
}
async function eventDelete(env, b) {
  const old = await eventRow(env, b);
  await db(env, "DELETE", "events", { id: `eq.${old.id}` });
  await audit(env, "delete", "events", old.id, `${old.date} ${old.title}`);
}

// 首页海报置顶(= utils/database.set_featured_sa_event_id);id 为 null = 恢复自动取最新
async function featuredSet(env, b) {
  const where = { person: "S&A", section: "featured_moment", key: "event_id" };
  const row = b.id === null ? null : await eventRow(env, b);
  await db(env, "DELETE", "profile_items", Object.fromEntries(Object.entries(where).map(([k, v]) => [k, `eq.${v}`])));
  if (row) await db(env, "POST", "profile_items", null, { ...where, value: String(row.id) });
  await audit(env, "update", "profile_items", "featured_moment", row ? `置顶「上一次同框」为事件 ${row.id}` : "清除「上一次同框」置顶");
}

// ── 相册 ──
function photoIds(b) {
  const ids = Array.isArray(b.ids) ? [...new Set(b.ids)] : [];
  if (!ids.length || ids.length > 500) throw new Bad("找不到照片");
  ids.forEach(i => intId(i, "张照片"));
  return `in.(${ids.join(",")})`;
}
async function photosSave(env, b) {
  const id = photoIds(b), c = {};
  if (b.hide === true) c.miniapp = false;
  if (b.date !== undefined) c.date = asDay(b.date);
  if (b.p !== undefined) c.person = asPerson(b.p);
  if (b.title !== undefined) c.title = line(b.title, 200);
  if (b.credit !== undefined) c.credit = line(b.credit, 200) || null;
  if (b.album !== undefined) c.album = line(b.album, 60).replace(/^[#＃]+\s*/, "") || null;
  if (!Object.keys(c).length) throw new Bad("没有改动");
  const rows = await db(env, "PATCH", "images", { id }, c);
  if (!rows.length) throw new Bad("照片已经不在了，等网页更新后再看");
  await audit(env, "update", "images", rows[0].id, `${rows.length} 张 · ${b.hide === true ? "移出网页相册" : Object.values(c).join(" · ")}`);
}
async function photosDelete(env, b) {
  const rows = await db(env, "DELETE", "images", { id: photoIds(b) });
  if (!rows.length) return;                                         // 已经删过了
  await audit(env, "delete", "images", rows[0].id, `${rows.length} 张 · ${rows.map(r => r.title).filter(Boolean).join(" / ")}`);
  // 顺手清掉照片机器人存的原文件,省图库空间;别处还在用的留着。清不掉也不影响结果
  for (const url of rows.flatMap(r => [r.drive_url, r.video_url])) {
    const path = (url || "").match(/\/storage\/v1\/object\/public\/gallery\/(miniapp\/[\w.-]+)$/)?.[1];
    if (!path) continue;
    try {
      const used = await Promise.all([db(env, "GET", "events", { select: "id", image_url: `like.*${path}*`, limit: "1" }),
        db(env, "GET", "images", { select: "id", drive_url: `like.*${path}*`, limit: "1" })]);
      if (used.some(u => u.length)) continue;
      await fetch(`${env.SUPABASE_URL.replace(/\/$/, "")}/storage/v1/object/gallery/${path}`, { method: "DELETE",
        headers: { apikey: env.SUPABASE_SERVICE_KEY, authorization: `Bearer ${env.SUPABASE_SERVICE_KEY}` } });
    } catch { /* 残留文件无害 */ }
  }
}

// ── 每日简报 ──
async function digests(env) {
  const rows = await db(env, "GET", "daily_digest", { select: "day,draft,final,status", order: "day.desc", limit: "14" });
  return rows.map(r => ({ day: String(r.day).slice(0, 10), text: r.final || r.draft || "", status: r.status }));
}
async function digestSave(env, b) {
  if (!isDay(b.day)) throw new Bad("日期不对");
  let data, what;
  if (b.withdraw === true) { data = { status: "rejected" }; what = "撤下"; }
  else {
    if (typeof b.text !== "string" || !b.text.trim() || b.text.length > 20000) throw new Bad("内容是空的或太长");
    data = { final: b.text.trim(), status: "published", published_at: new Date().toISOString() };
    what = "修改 / 发布";
  }
  const rows = await db(env, "PATCH", "daily_digest", { day: `eq.${b.day}` }, data);
  if (!rows.length) throw new Bad("找不到这天的简报");
  await audit(env, "update", "daily_digest", b.day, `简报 ${what}`);
}

// ── 新闻 ──
function newsIds(b) {
  const ids = [...new Set(Array.isArray(b.ids) ? b.ids : [])];
  if (!ids.length || ids.length > 200 || !ids.every(i => typeof i === "string" && /^[\w-]{1,64}$/.test(i))) throw new Bad("找不到这条新闻");
  return ids;
}
// 改中文标题 / 人物:自动抓取会按 id 覆盖 news 表,所以记成修正。格式和 utils/news_overrides.py 一致
async function newsOverride(env, ids, set) {
  const where = { person: "eq.S&A", section: "eq.news_override", key: `in.(${ids.join(",")})` };
  const old = {};
  for (const r of await db(env, "GET", "profile_items", { select: "key,value", ...where }))
    try { old[r.key] = JSON.parse(r.value); } catch { /* 坏掉的行直接换掉 */ }
  await db(env, "DELETE", "profile_items", where);
  await db(env, "POST", "profile_items", null, ids.map(i => ({ person: "S&A", section: "news_override", key: i,
    value: JSON.stringify({ ...old[i], ...set }) })));
}
async function newsSave(env, b) {
  const ids = newsIds(b), set = {};
  if (b.title !== undefined) set.title = need(line(b.title, 500), "标题");
  if (b.p !== undefined) set.person = asPerson(b.p);
  if (!Object.keys(set).length) throw new Bad("没有改动");
  await newsOverride(env, ids, set);
  if (set.person) await db(env, "PATCH", "news", { id: `in.(${ids.join(",")})` }, { person: set.person });
  await audit(env, "update", "news", ids[0], `${ids.length > 1 ? `同一件事 ${ids.length} 条 · ` : ""}${Object.values(set).join(" · ")}`);
}
async function newsAdd(env, b) {
  const url = need(link(b.url), "链接"), title = need(line(b.title, 500), "标题");
  const row = { id: hex(await crypto.subtle.digest("MD5", enc.encode(url))), title, url, person: asPerson(b.p),
    source: line(b.source ?? "", 100) || new URL(url).hostname.replace(/^www\./, ""), published_at: asDay(b.date), summary: "" };
  if ((await db(env, "GET", "news", { select: "id", id: `eq.${row.id}` })).length) throw new Bad("这篇已经收录过了");
  await db(env, "POST", "news", null, row);
  await newsOverride(env, [row.id], { title, person: row.person });  // 之后自动抓到同一篇也保留现在填的
  // 以前删过、现在自己加回来:解除拦截(规则同 utils/news_deleted.unblock_keys)
  const norm = t => { t = (t || "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ""); return t.length >= 15 ? t : ""; };
  const where = { person: "eq.S&A", section: "eq.news_deleted" };
  const keys = (await db(env, "GET", "profile_items", { select: "key,value", ...where, order: "id.desc" })).filter(r => {
    let t = "";
    try { t = norm(JSON.parse(r.value).title); } catch { /* 只认 id */ }
    return r.key === row.id || (t && t === norm(title));
  }).map(r => r.key);
  if (keys.length) await db(env, "DELETE", "profile_items", { ...where, key: `in.(${keys.join(",")})` });
  await audit(env, "insert", "news", row.id, title);
  return { id: row.id, source: row.source };
}
// 删行之外再记一笔,否则下次自动抓取又写回来。格式和 utils/news_deleted.py 一致
async function newsDelete(env, b) {
  const ids = newsIds(b);
  const inIds = `in.(${ids.join(",")})`, where = { person: "eq.S&A", section: "eq.news_deleted" };
  const rows = await db(env, "GET", "news", { select: "id,title", id: inIds });
  if (!rows.length) return;                                         // 已经删过了
  const has = `in.(${rows.map(r => r.id).join(",")})`;
  await db(env, "DELETE", "profile_items", { ...where, key: has });
  await db(env, "POST", "profile_items", null, rows.map(r => ({ person: "S&A", section: "news_deleted",
    key: String(r.id), value: JSON.stringify({ title: r.title || "" }) })));
  await db(env, "DELETE", "news", { id: has });
  await audit(env, "delete", "news", rows[0].id, `${rows.length > 1 ? `同一件事 ${rows.length} 条 · ` : ""}${rows[0].title}`);
}

// ── 入口 ──
const ACTIONS = { schedule_add: scheduleAdd, schedule_save: scheduleSave, schedule_delete: scheduleDelete,
  event_get: async (env, b) => ({ row: await eventRow(env, b) }), event_add: eventAdd, event_save: eventSave, event_delete: eventDelete,
  featured_set: featuredSet, photos_save: photosSave, photos_delete: photosDelete,
  news_add: newsAdd, news_save: newsSave, news_delete: newsDelete, digest_save: digestSave };
const ready = env => env.SUPABASE_URL && env.SUPABASE_SERVICE_KEY && (env.ADMIN_PASSWORD || "").length >= MIN_PWD;

export async function onRequestGet({ request, env }) {
  if (!ready(env) || !(await loggedIn(request, env))) return json(200, { admin: false });
  try { return json(200, { admin: true, digests: await digests(env) }); }
  catch { return json(200, { admin: true, digests: null }); }
}

async function login(env, b) {
  const since = new Date(Date.now() - FAIL_MINUTES * 60000).toISOString();
  const fails = await db(env, "GET", "audit_log", { select: "id", action: "eq.login_fail", table_name: "eq.pwa_admin",
    created_at: `gte.${since}`, limit: String(FAIL_MAX) });
  if (fails.length >= FAIL_MAX) return json(429, { error: `输错次数太多，${FAIL_MINUTES} 分钟后再试` });
  const pwd = typeof b.password === "string" ? b.password.slice(0, 200) : "";
  if (!same(await hmac(env, `pwd:${pwd}`), await hmac(env, `pwd:${env.ADMIN_PASSWORD}`))) {
    // 这条写不进去就等于没有次数限制,所以失败要报错,不能像普通审计那样吞掉
    await db(env, "POST", "audit_log", null, { admin_name: "未知", admin_role: "", action: "login_fail",
      table_name: "pwa_admin", detail: "手机网页管理员密码错误" });
    return json(401, { error: "密码不对" });
  }
  const exp = Date.now() + DAYS * 86400000;
  return json(200, { ok: true }, cookie(`${exp}.${await hmac(env, `session:${exp}`)}`, DAYS * 86400));
}

export async function onRequestPost({ request, env }) {
  if (request.headers.get("origin") !== new URL(request.url).origin) return json(403, { error: "来源不对" });
  if (!ready(env)) return json(503, { error: `还没设置管理员密码（至少 ${MIN_PWD} 位）` });
  const text = await request.text();
  let b;
  try { b = text.length <= 60000 && JSON.parse(text); } catch { /* 下面统一报错 */ }
  if (!b || typeof b !== "object") return json(400, { error: "请求格式不对" });
  try {
    if (b.action === "login") return await login(env, b);
    if (b.action === "logout") return json(200, { ok: true }, cookie("", 0));
    if (!(await loggedIn(request, env))) return json(401, { error: "登录已过期，请重新登录" });
    if (!Object.hasOwn(ACTIONS, b.action)) return json(400, { error: "不认识的操作" });
    return json(200, { ok: true, ...await ACTIONS[b.action](env, b) });
  } catch (e) {
    if (e instanceof Bad) return json(400, { error: e.message });
    console.error(e.message);
    return json(502, { error: "保存失败，请稍后再试" });
  }
}
