/*
 * Servis çalışanı (service worker): oyunu "uygulama gibi" kurulabilir yapar ve
 * dokuları/kodu önbellekte tutar (ikinci açılış çok hızlı olur).
 * - Sayfa (HTML): önce ağ, olmazsa önbellek (güncellemeler hemen gelsin).
 * - Diğer dosyalar (adları içerik özetiyle değişen JS/CSS, dokular): önce önbellek.
 * Oyun sunucusuna giden istekler (WebSocket, /health) hiç önbelleğe alınmaz.
 */
const CACHE = "siper-v1";

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.endsWith("/health") || url.pathname.includes("/matchmake/")) return;

  if (req.mode === "navigate") {
    e.respondWith(
      fetch(req)
        .then((res) => {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(req, copy));
          return res;
        })
        .catch(() => caches.match(req).then((r) => r || caches.match("./"))),
    );
    return;
  }
  e.respondWith(
    caches.match(req).then((hit) =>
      hit ||
      fetch(req).then((res) => {
        if (res.ok) {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(req, copy));
        }
        return res;
      }),
    ),
  );
});
