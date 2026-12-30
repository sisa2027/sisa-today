const CACHE_NAME = 'sisa-today-pwa-v1';
const APP_SHELL = [
  './',
  './index.html',
  './manifest.json',
  './icon-192.png',
  './icon-512.png',
  './apple-touch-icon.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(APP_SHELL))
      .catch(() => {})
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))
      ))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);

  // 외부 API(YouTube, Gemini, GitHub API) 및 외부 도메인은 가로채지 않고 네트워크 직통
  if (url.origin !== self.location.origin) return;

  const pathname = url.pathname;
  const isDataJson = pathname.endsWith('/channels.json') || pathname.endsWith('/analytics.json');
  const isHtmlNav = req.mode === 'navigate' || pathname.endsWith('/') || pathname.endsWith('/index.html');

  // 1) channels.json / analytics.json: 항상 네트워크 최우선(최신 데이터 보장), 오프라인일 때만 캐시 폴백
  if (isDataJson) {
    const cleanKey = new Request(url.origin + pathname);
    event.respondWith(
      fetch(req, { cache: 'no-store' })
        .then((res) => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(cleanKey, copy)).catch(() => {});
          }
          return res;
        })
        .catch(() => caches.match(cleanKey))
    );
    return;
  }

  // 2) index.html / 페이지 탐색: 네트워크 우선(GitHub 업데이트 즉시 반영), 오프라인 시 캐시 폴백
  if (isHtmlNav) {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put('./index.html', copy)).catch(() => {});
          }
          return res;
        })
        .catch(() => caches.match('./index.html').then((r) => r || caches.match('./')))
    );
    return;
  }

  // 3) 아이콘·매니페스트 등 정적 파일: 캐시 우선 + 백그라운드 갱신
  event.respondWith(
    caches.match(req).then((cached) => {
      const netFetch = fetch(req).then((res) => {
        if (res && res.ok) {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(req, copy)).catch(() => {});
        }
        return res;
      }).catch(() => cached);
      return cached || netFetch;
    })
  );
});
