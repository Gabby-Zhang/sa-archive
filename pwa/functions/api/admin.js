// Cloudflare Pages Function:/api/admin —— 手机网页的管理员登录 + 改行程 / 改每日简报。
//   GET                       是否已登录;已登录时附最近 14 天的简报(含已撤下的)
//   POST {action:"login"|"logout"|"schedule_save"|"schedule_delete"|"digest_save"|"news_delete", …}
// 只有一个密码(GitHub secret PWA_ADMIN_PASSWORD → pwa_deploy.yml 写成 Pages 变量 ADMIN_PASSWORD),
// 和 Streamlit 后台的账号无关。登录态是签名 cookie;改密码后旧登录全部失效。
// 行程修正的写法必须和 utils/schedule_overrides.py 一致(同一张 profile_items,Streamlit 后台也读写)。
const COOKIE = "sa_admin", DAYS = 30, MIN_PWD = 12;
const FAIL_MAX = 15, FAIL_MINUTES = 15;      // 全站合计,输错太多次先锁一会儿(已登录的不受影响)
const SS = "Stéphane Séjourné", OV = { person: "S&A", section: "schedule_override" };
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
// 删行之外再记一笔,否则下次自动抓取又写回来。格式和 utils/news_deleted.py 一致
async function newsDelete(env, b) {
  const ids = [...new Set(Array.isArray(b.ids) ? b.ids : [])];
  if (!ids.length || ids.length > 200 || !ids.every(i => typeof i === "string" && /^[\w-]{1,64}$/.test(i))) throw new Bad("找不到这条新闻");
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
    const fn = { schedule_save: scheduleSave, schedule_delete: scheduleDelete, digest_save: digestSave, news_delete: newsDelete }[b.action];
    if (!fn) return json(400, { error: "不认识的操作" });
    await fn(env, b);
    return json(200, { ok: true });
  } catch (e) {
    if (e instanceof Bad) return json(400, { error: e.message });
    console.error(e.message);
    return json(502, { error: "保存失败，请稍后再试" });
  }
}
