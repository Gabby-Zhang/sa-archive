// 离线缓存:页面外壳先缓存;data.json 网络优先(拿不到就用上次的);图片缓存优先。
const SHELL = "sa-shell-v2", DATA = "sa-data", IMG = "sa-img";
const SHELL_FILES = ["./", "index.html", "style.css", "app.js", "missions.js", "admin.js", "tour.js", "manifest.webmanifest",
  "icons/mark.svg", "icons/icon-192.png", "icons/apple-touch-icon.png", "icons/favicon-32.png"];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(SHELL).then(c => c.addAll(SHELL_FILES)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(
    keys.filter(k => ![SHELL, DATA, IMG].includes(k)).map(k => caches.delete(k))
  )).then(() => self.clients.claim()));
});

self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.pathname.startsWith("/api/")) return;   // 登录状态等接口不缓存

  if (url.origin === location.origin && url.pathname.endsWith("/data.json")) {
    e.respondWith(fetch(req).then(res => {
      const copy = res.clone();
      caches.open(DATA).then(c => c.put("data.json", copy));
      return res;
    }).catch(() => caches.match("data.json", { cacheName: DATA })));
    return;
  }

  if (req.destination === "image" && url.origin !== location.origin) {
    e.respondWith(caches.open(IMG).then(async c => {
      const hit = await c.match(req);
      if (hit) return hit;
      const res = await fetch(req);
      if (res.ok || res.type === "opaque") {
        c.put(req, res.clone());
        trim(c, 400);
      }
      return res;
    }));
    return;
  }

  if (url.origin === location.origin) {
    // 外壳:网络优先,保证更新后马上看到新版;断网用缓存
    e.respondWith(fetch(req).then(res => {
      const copy = res.clone();
      caches.open(SHELL).then(c => c.put(req, copy));
      return res;
    }).catch(() => caches.match(req).then(r => r || caches.match("index.html"))));
  }
});

// ── 访客提醒(visitor_push.py 发出)──
self.addEventListener("push", e => {
  let d = {};
  try { d = e.data.json(); } catch { /* 内容坏了也得弹一条,否则 iOS 会取消授权 */ }
  e.waitUntil(self.registration.showNotification(d.title || "S&A 档案馆", {
    body: d.body || "有新内容", tag: d.tag, icon: "icons/icon-192.png", badge: "icons/icon-192.png",
    data: { url: d.url || "#home" } }));
});

self.addEventListener("notificationclick", e => {
  e.notification.close();
  const url = new URL(e.notification.data.url, self.registration.scope);
  e.waitUntil((async () => {
    if (url.origin === location.origin) {
      const [win] = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
      if (win) {
        await win.focus();
        win.postMessage({ go: url.hash });
        return;
      }
    }
    await self.clients.openWindow(url.href);
  })());
});

async function trim(cache, max) {
  const keys = await cache.keys();
  for (let i = 0; i < keys.length - max; i++) await cache.delete(keys[i]);
}
