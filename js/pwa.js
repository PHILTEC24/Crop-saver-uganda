// ─── PWA Registration ────────────────────────────────────
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('./sw.js').then(reg => {
      console.log('[PWA] Service Worker registered:', reg.scope);
    }).catch(err => console.warn('[PWA] SW registration failed:', err));
  });
}

// ─── Offline Detection ────────────────────────────────────
function updateOnlineStatus() {
  const banner = document.getElementById('offline-banner');
  if (banner) banner.style.display = navigator.onLine ? 'none' : 'block';
}
window.addEventListener('online', updateOnlineStatus);
window.addEventListener('offline', updateOnlineStatus);
updateOnlineStatus();

// ─── Install Prompt (Add to Home Screen) ─────────────────
let deferredPrompt;
window.addEventListener('beforeinstallprompt', e => {
  e.preventDefault();
  deferredPrompt = e;
  // Show install banner after 30 seconds
  setTimeout(() => {
    const banner = document.createElement('div');
    banner.className = 'fixed bottom-20 left-4 right-4 md:left-auto md:right-6 md:w-80 bg-green-900 text-white rounded-2xl p-4 z-50 shadow-2xl flex items-center gap-3';
    banner.innerHTML = `
      <div class="w-10 h-10 rounded-xl bg-green-600 flex items-center justify-center text-lg flex-shrink-0">🌱</div>
      <div class="flex-1">
        <div class="font-700 text-sm">Install Crop Saver</div>
        <div class="text-green-300 text-xs">Works offline · No app store needed</div>
      </div>
      <div class="flex gap-2 flex-shrink-0">
        <button onclick="installApp()" class="bg-green-500 text-white text-xs font-700 px-3 py-1.5 rounded-lg">Install</button>
        <button onclick="this.closest('[class*=fixed]').remove()" class="text-green-400 text-xs px-2">✕</button>
      </div>`;
    document.body.appendChild(banner);
  }, 30000);
});

function installApp() {
  if (deferredPrompt) {
    deferredPrompt.prompt();
    deferredPrompt.userChoice.then(choice => {
      if (choice.outcome === 'accepted') console.log('[PWA] App installed');
      deferredPrompt = null;
    });
  }
}
