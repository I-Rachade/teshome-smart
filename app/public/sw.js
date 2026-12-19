/*
 * Service worker Smart Energy.
 * - Garde sur le téléphone les fichiers de l'app (pages, JS, CSS, icônes) pour qu'elle s'ouvre vite, comme une app.
 * - Sans réseau, montre /hors-ligne/.
 * - Ne met JAMAIS en cache /api/, /hub/ ni le back-office /admin.
 */
const VERSION = "v1";
const SHELL = `teshome-shell-${VERSION}`;
const STATIC = `teshome-static-${VERSION}`;
const PRECACHE = ["/", "/hors-ligne/", "/manifest.webmanifest", "/icons/icon.svg", "/icons/icon-192.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(SHELL).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== SHELL && k !== STATIC).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/") || url.pathname.startsWith("/hub/") || url.pathname.startsWith("/admin")) return;

  // Fichiers de build (nom avec empreinte) : le cache d'abord.
  if (url.pathname.startsWith("/_next/static/") || url.pathname.startsWith("/icons/")) {
    event.respondWith(
      caches.match(req).then(
        (hit) =>
          hit ||
          fetch(req).then((res) => {
            if (res.ok) {
              const copy = res.clone();
              caches.open(STATIC).then((c) => c.put(req, copy));
            }
            return res;
          }),
      ),
    );
    return;
  }

  // Pages : le réseau d'abord (toujours la dernière version), le cache si pas de réseau.
  if (req.mode === "navigate") {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (res.ok) {
            const copy = res.clone();
            caches.open(SHELL).then((c) => c.put(req, copy));
          }
          return res;
        })
        .catch(() => caches.match(req).then((hit) => hit || caches.match("/hors-ligne/"))),
    );
  }
});
