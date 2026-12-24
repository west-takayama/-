// 画面は常に最新を取りに行き、圏外のときだけ保存版を出す。
// 外部データや画像には手を出さない（失敗を成功に見せないため）。
const CACHE_NAME = 'bridge-radio-v3';
const HOME = '/index.html';

self.addEventListener('install', e => {
  e.waitUntil(
    caches.open(CACHE_NAME)
      .then(cache => cache.add(new Request(HOME, { cache: 'reload' })))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k.startsWith('bridge-radio-') && k !== CACHE_NAME).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', e => {
  if (e.request.mode !== 'navigate') return;
  e.respondWith(
    fetch(e.request).then(res => {
      const path = new URL(e.request.url).pathname;
      if (res.ok && (path === '/' || path === HOME)) {
        const copy = res.clone();
        e.waitUntil(caches.open(CACHE_NAME).then(cache => cache.put(HOME, copy)));
      }
      return res;
    }).catch(() => caches.match(HOME))
  );
});
