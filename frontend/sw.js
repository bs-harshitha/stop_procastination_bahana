// network first, cached page as fallback. New versions take over at once.
const CACHE = "bahana-v52";
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET" || e.request.mode !== "navigate") return;
  e.respondWith(fetch(e.request, { cache: "no-store" }).then(r => {
    const copy = r.clone(); caches.open(CACHE).then(c => c.put(e.request, copy)); return r;
  }).catch(() => caches.match(e.request)));
});
self.addEventListener("notificationclick", e => {
  const data = e.notification.data || {};
  const speakText = String(data.text || e.notification.body || "").slice(0, 240);
  const langCode = String(data.lang || "");
  e.notification.close();
  e.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then(cs => {
      const hit = cs.find(c => c.url.includes("/app.html")) || cs[0];
      if (hit) {
        if ("postMessage" in hit) {
          hit.postMessage({ type: "bahana_speak", text: speakText, lang: langCode });
        }
        if ("focus" in hit) return hit.focus();
      }
      if (self.clients.openWindow) {
        const qs = speakText ? "?speak=" + encodeURIComponent(speakText) : "";
        return self.clients.openWindow("/app.html" + qs);
      }
    })
  );
});
