// Cloudflare Pages Function:/api/push —— 访客开启(POST)/ 关闭(DELETE)提醒,存进 Supabase push_subs。
// 环境变量 SUPABASE_URL / SUPABASE_SERVICE_KEY 由 pwa_deploy.yml 自动写进 Pages 项目。
const TOPICS = ["sa", "start", "digest"];
// 只收各浏览器官方推送服务的地址:发送脚本会向 endpoint 发请求,不能让人塞任意网址
const HOSTS = /^(fcm\.googleapis\.com|([\w-]+\.)*push\.apple\.com|([\w-]+\.)*push\.services\.mozilla\.com|([\w-]+\.)*notify\.windows\.com)$/;
const B64 = /^[\w-]{16,120}={0,2}$/;

const json = (status, body) => new Response(JSON.stringify(body), {
  status, headers: { "content-type": "application/json", "cache-control": "no-store" } });

function okEndpoint(s) {
  if (typeof s !== "string" || s.length > 1000) return false;
  try {
    const u = new URL(s);
    return u.protocol === "https:" && !u.port && !u.username && HOSTS.test(u.hostname);
  } catch { return false; }
}

async function read(request) {
  if (request.headers.get("origin") !== new URL(request.url).origin) return null;
  const text = await request.text();
  if (text.length > 4000) return null;
  try { return JSON.parse(text); } catch { return null; }
}

const db = (env, path, init) => fetch(`${env.SUPABASE_URL.replace(/\/$/, "")}/rest/v1/push_subs${path}`, {
  ...init, headers: { apikey: env.SUPABASE_SERVICE_KEY, authorization: `Bearer ${env.SUPABASE_SERVICE_KEY}`,
    "content-type": "application/json", prefer: "resolution=merge-duplicates,return=minimal" } });

export async function onRequestPost({ request, env }) {
  if (!env.SUPABASE_URL || !env.SUPABASE_SERVICE_KEY) return json(503, { error: "not configured" });
  const b = await read(request);
  const topics = Array.isArray(b?.topics) ? TOPICS.filter(t => b.topics.includes(t)) : [];
  if (!b || !okEndpoint(b.endpoint) || !B64.test(b.keys?.p256dh || "") || !B64.test(b.keys?.auth || "") || !topics.length)
    return json(400, { error: "bad request" });
  const r = await db(env, "?on_conflict=endpoint", { method: "POST",
    body: JSON.stringify({ endpoint: b.endpoint, p256dh: b.keys.p256dh, auth: b.keys.auth, topics }) });
  return r.ok ? json(200, { ok: true }) : json(502, { error: "save failed" });
}

export async function onRequestDelete({ request, env }) {
  if (!env.SUPABASE_URL || !env.SUPABASE_SERVICE_KEY) return json(503, { error: "not configured" });
  const b = await read(request);
  if (!b || !okEndpoint(b.endpoint)) return json(400, { error: "bad request" });
  const r = await db(env, `?endpoint=eq.${encodeURIComponent(b.endpoint)}`, { method: "DELETE" });
  return r.ok ? json(200, { ok: true }) : json(502, { error: "delete failed" });
}
