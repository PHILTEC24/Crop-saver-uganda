// ============================================================
// CROP SAVER UGANDA — Service Worker (Offline-First PWA)
// ============================================================

const CACHE_NAME = 'cropsaver-ug-v1.2';
const STATIC_ASSETS = [
  './',
  './index.html',
  './login.html',
  './register.html',
  './farmer-dashboard.html',
  './admin.html',
  './delivery.html',
  './investor.html',
  './marketplace.html',
  './css/styles.css',
  './js/data.js',
  './js/auth.js',
  './js/pwa.js',
  './manifest.json',
];

// External CDN resources to cache
const CDN_ASSETS = [
  'https://cdn.tailwindcss.com',
  'https://unpkg.com/lucide@latest/dist/umd/lucide.js',
  'https://cdn.jsdelivr.net/npm/chart.js',
  'https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,800&family=DM+Sans:wght@400;500;600&display=swap',
];

// ─── Install ──────────────────────────────────────────────
self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE_NAME).then(cache => {
      console.log('[SW] Caching static assets');
      return cache.addAll(STATIC_ASSETS).catch(err => {
        console.warn('[SW] Some assets failed to cache:', err);
      });
    }).then(() => self.skipWaiting())
  );
});

// ─── Activate ─────────────────────────────────────────────
self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys().then(keys =>
      Promise.all(
        keys.filter(key => key !== CACHE_NAME).map(key => {
          console.log('[SW] Deleting old cache:', key);
          return caches.delete(key);
        })
      )
    ).then(() => self.clients.claim())
  );
});

// ─── Fetch Strategy: Cache-First with Network Fallback ────
self.addEventListener('fetch', event => {
  const { request } = event;
  const url = new URL(request.url);

  // Skip non-GET and cross-origin API calls
  if (request.method !== 'GET') return;
  if (url.hostname === 'api.anthropic.com') return;

  event.respondWith(
    caches.match(request).then(cached => {
      if (cached) {
        // Serve from cache, update in background
        const fetchPromise = fetch(request).then(response => {
          if (response.ok) {
            caches.open(CACHE_NAME).then(cache => cache.put(request, response.clone()));
          }
          return response;
        }).catch(() => cached);
        return cached;
      }

      // Not in cache — fetch from network
      return fetch(request).then(response => {
        if (response.ok && url.protocol !== 'chrome-extension:') {
          caches.open(CACHE_NAME).then(cache => cache.put(request, response.clone()));
        }
        return response;
      }).catch(() => {
        // Offline fallback
        if (request.headers.get('accept')?.includes('text/html')) {
          return caches.match('./farmer-dashboard.html');
        }
        return new Response(JSON.stringify({ error: 'Offline', cached: false }), {
          headers: { 'Content-Type': 'application/json' }
        });
      });
    })
  );
});

// ─── Background Sync ──────────────────────────────────────
self.addEventListener('sync', event => {
  if (event.tag === 'sync-orders') {
    event.waitUntil(syncOfflineOrders());
  }
});

async function syncOfflineOrders() {
  const queue = await getOfflineQueue();
  if (!queue.length) return;
  console.log('[SW] Syncing', queue.length, 'offline actions');
  // In production: POST to /api/sync with queue items
  await clearOfflineQueue();
}

async function getOfflineQueue() {
  // Read from IndexedDB in production; localStorage for demo
  return [];
}

async function clearOfflineQueue() {
  // Clear after successful sync
}

// ─── Push Notifications ───────────────────────────────────
self.addEventListener('push', event => {
  const data = (event.data && typeof event.data.json === 'function') ? event.data.json() : {};
  event.waitUntil(
    self.registration.showNotification(data.title || 'Crop Saver Uganda', {
      body: data.body || 'You have a new alert.',
      icon: './assets/icon-192.png',
      badge: './assets/icon-192.png',
      tag: data.tag || 'cropsaver',
      data: { url: data.url || '/' },
      actions: [
        { action: 'view', title: 'View' },
        { action: 'dismiss', title: 'Dismiss' },
      ],
    })
  );
});

self.addEventListener('notificationclick', event => {
  event.notification.close();
  if (event.action !== 'dismiss') {
    event.waitUntil(
    clients.openWindow(event.notification.data?.url || './')
    );
  }
});
