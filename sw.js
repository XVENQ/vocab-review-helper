/* 背词助手 Service Worker —— deploy_pages.py 自动生成，勿手改 */
const CACHE = "beici-v20261229_1212";
const IMG_CACHE = "beici-imgs-v1";     // 词图独立持久缓存：不随版本更新清除（下次打开直接复用）
const SHELL = ["./", "index.html", "manifest.json", "icons/icon-192.png", "icons/icon-512.png"];
self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys()
    .then(ks => Promise.all(ks.filter(k => k !== CACHE && k !== IMG_CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET") return;               // POST（LAN 同步）全放行
  const url = new URL(e.request.url);
  if (url.origin !== location.origin) return;           // 跨源全放行：/api、api.github.com、有道
  const base = new URL(self.registration.scope).pathname;
  const p = url.pathname.startsWith(base) ? url.pathname.slice(base.length - 1) : url.pathname;
  if (p.startsWith("/data/") || p.startsWith("/api/") || p.startsWith("/tts/")) return;   // 数据与音频永不缓存（音频走浏览器直连 + IndexedDB）
  if (p.startsWith("/assets/dict/")) return;            // 扩展词典：页面自行存入 IndexedDB（跨版本持久），SW 不缓存
  if (p.startsWith("/tts_pack/")) return;               // 高频考纲词音频包：按 Range 取字节，绝不能被 SW 缓存拦截/存 206 片
  if (p.startsWith("/assets/words/")) {                  // 词图：独立持久缓存（cache-first，命中零请求）
    e.respondWith(caches.open(IMG_CACHE).then(c => c.match(e.request).then(hit => {
      if (hit) return hit;
      return fetch(e.request, { cache: "reload" }).then(r => {
        if (r.ok) { try { c.put(e.request, r.clone()).catch(() => {}); } catch (e2) {} }
        return r;
      });
    }).catch(() => fetch(e.request, { cache: "reload" }))));
    return;
  }
  if (p.startsWith("/assets/")) {                        // 其他静态资源 cache-first（随版本缓存）
    e.respondWith(caches.open(CACHE).then(c => c.match(e.request).then(hit => {
      if (hit) return hit;
      return fetch(e.request, { cache: "reload" }).then(r => {
        if (r.ok) { try { c.put(e.request, r.clone()).catch(() => {}); } catch (e2) {} }
        return r;
      });
    }).catch(() => fetch(e.request, { cache: "reload" }))));
    return;
  }
  if (e.request.mode === "navigate") {
    // 壳 SWR：有缓存壳立即返回（秒开，不再每次全量下载），后台静默校新；
    // 内容变了 → 更新缓存 + 通知页面提示刷新。无壳（首次）才走网络并落缓存。
    const bgCheck = (async () => {
      try {
        const c = await caches.open(CACHE);
        const hit = await c.match(base + "index.html");
        if (!hit) return;                     // 首次无壳：respondWith 自己会拉并落缓存，不重复下载
        const lc = await c.match(base + "__lastcheck__");
        if (lc && Date.now() - Number(await lc.text()) < 3600e3) return;   // 1 小时内校过：跳过（省 600KB+ 流量，打开更快）
        await c.put(base + "__lastcheck__", new Response(String(Date.now())));
        const r = await fetch(e.request, { cache: "no-store" });
        if (!r.ok) return;
        const fresh = await r.text();
        const oldText = await hit.clone().text();
        if (fresh !== oldText) {
          await c.put(base + "index.html", new Response(fresh, { headers: { "Content-Type": "text/html; charset=utf-8" } }));
          const cs = await self.clients.matchAll();
          cs.forEach(cl => cl.postMessage({ type: "app-update", v: CACHE }));
        }
      } catch (err) {}
    })();
    e.respondWith((async () => {
      try {
        const c = await caches.open(CACHE);
        const hit = await c.match(base + "index.html");
        if (hit) return hit;                  // 秒开：缓存壳直接回
        return await fetch(e.request, { cache: "no-store" });   // 首次：网络拉取
      } catch (err) {
        try {
          const c = await caches.open(CACHE);
          const hit = await c.match(base + "index.html");
          if (hit) return hit;
        } catch (e2) {}
        throw err;
      }
    })());
    e.waitUntil(bgCheck);
    return;
  }
  e.respondWith(caches.open(CACHE).then(c => c.match(e.request).then(hit => {   // 其余 SWR
    const f = fetch(e.request).then(r => { if (r.ok) c.put(e.request, r.clone()); return r; })
                               .catch(() => hit);
    return hit || f;
  })));
});
