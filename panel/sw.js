// Canlı alarm bildirimleri için en küçük service worker (Android Chrome bildirimi yalnızca bununla gösterir).
// Önbellek tutmaz, ağ isteklerine karışmaz; sadece bildirime dokununca paneli öne getirir.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("notificationclick", e => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({type: "window", includeUncontrolled: true}).then(l => {
    const w = l.find(c => c.url.includes("botlar.html")) || l[0];
    return w ? w.focus() : self.clients.openWindow("botlar.html#alarm");
  }));
});
