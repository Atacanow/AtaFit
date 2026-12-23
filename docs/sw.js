// AtaFit service worker: siteyi çevrimdışı da açılabilir yapar.
// Önce ağdan dener (her zaman en güncel sürüm), ağ yoksa son kaydedilen kopyayı verir.
// Yalnızca bu sitenin kendi dosyaları saklanır; sunucu (API) istekleri ve dış adresler hiç saklanmaz.
const SURUM = "atafit-v22";
const KABUK = [
  "./", "index.html", "style.css", "app.js", "yerel.js", "poz3d.js", "hareket3d.js", "yz.js", "config.js", "yazitipi/yazitipi.css",
  "veri/atafit.json", "veri/dogrulama.json", "veri/guncellemeler.json", "manifest.webmanifest", "ikon/ikon.svg", "ikon/ikon-192.png",
];

self.addEventListener("install", e => {
  // kurulumda HTTP önbelleği atlanır: yeni sürüm eski dosyalarla kurulmasın
  e.waitUntil(caches.open(SURUM).then(c => c.addAll(KABUK.map(u => new Request(u, { cache: "reload" })))).then(() => self.skipWaiting()));
});

self.addEventListener("activate", e => {
  e.waitUntil(caches.keys()
    .then(adlar => Promise.all(adlar.filter(a => a !== SURUM).map(a => caches.delete(a))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", e => {
  const istek = e.request;
  if (istek.method !== "GET" || new URL(istek.url).origin !== self.location.origin) return;
  e.respondWith(
    fetch(istek).then(yanit => {
      if (yanit.ok) { const kopya = yanit.clone(); caches.open(SURUM).then(c => c.put(istek, kopya)); }
      return yanit;
    }).catch(() => caches.match(istek, { ignoreSearch: true }).then(k => k || caches.match("index.html")))
  );
});
