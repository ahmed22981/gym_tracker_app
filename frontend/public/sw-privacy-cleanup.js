const LEGACY_PRIVATE_CACHES = [
  "gym-api-data-cache",
  "gym-videos-offline-cache",
];

self.addEventListener("activate", (event) => {
  event.waitUntil(
    Promise.all(
      LEGACY_PRIVATE_CACHES.map((cacheName) => self.caches.delete(cacheName)),
    ),
  );
});
