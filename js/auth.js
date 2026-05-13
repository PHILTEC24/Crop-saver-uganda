// ============================================================
// CROP SAVER UGANDA — Auth & Utilities
// ============================================================

const CropSaverAuth = {
  // Simulated user store (extends CropSaverDB.users)
  getUsers() {
    const stored = localStorage.getItem('cs_users');
    const base = window.CropSaverDB ? window.CropSaverDB.users : [];
    return stored ? [...base, ...JSON.parse(stored)] : base;
  },

  register(data) {
    const users = this.getUsers();
    if (users.find(u => u.phone === data.phone || u.email === data.email)) {
      return { success: false, error: 'Phone or email already registered.' };
    }
    const newUser = {
      id: 'USR' + Date.now(),
      name: data.name,
      phone: data.phone,
      email: data.email,
      role: 'farmer',
      district: data.district,
      districtName: data.districtName,
      language: data.language || 'english',
      joined: new Date().toISOString().split('T')[0],
      orders: 0,
      favoritecrops: [],
      avatar: data.name.split(' ').map(n => n[0]).join('').toUpperCase().slice(0, 2),
      verified: false,
      lastLogin: new Date().toISOString().split('T')[0],
      password: data.password, // In production: bcrypt hash
    };
    const extra = JSON.parse(localStorage.getItem('cs_users') || '[]');
    extra.push(newUser);
    localStorage.setItem('cs_users', JSON.stringify(extra));
    return { success: true, user: newUser };
  },

  login(identifier, password) {
    // Admin shortcut
    if (identifier === 'cropsaver_admin' && password === 'uganda2026') {
      const admin = { id: 'ADM001', name: 'CropSaver Admin', role: 'admin', avatar: 'CA', email: 'admin@cropsaver.ug' };
      localStorage.setItem('cs_session', JSON.stringify(admin));
      return { success: true, user: admin };
    }
    const users = this.getUsers();
    const user = users.find(u => (u.phone === identifier || u.email === identifier));
    if (!user) return { success: false, error: 'No account found with that phone/email.' };
    // In demo mode, password 'demo1234' works for all seeded users
    if (password !== 'demo1234' && user.password && user.password !== password) {
      return { success: false, error: 'Incorrect password.' };
    }
    const session = { ...user };
    delete session.password;
    localStorage.setItem('cs_session', JSON.stringify(session));
    return { success: true, user: session };
  },

  logout() {
    localStorage.removeItem('cs_session');
    window.location.href = 'index.html';
  },

  getSession() {
    const s = localStorage.getItem('cs_session');
    return s ? JSON.parse(s) : null;
  },

  requireAuth(allowedRoles = []) {
    const user = this.getSession();
    if (!user) { window.location.href = 'login.html'; return null; }
    if (allowedRoles.length && !allowedRoles.includes(user.role)) {
      window.location.href = 'index.html'; return null;
    }
    return user;
  },
};

// ─── Utility Functions ────────────────────────────────────
const CropSaverUtils = {
  formatCurrency(amount) {
    return new Intl.NumberFormat('en-UG', { style: 'currency', currency: 'UGX', minimumFractionDigits: 0 }).format(amount);
  },
  formatDate(dateStr) {
    if (!dateStr) return '—';
    return new Date(dateStr).toLocaleDateString('en-UG', { day: 'numeric', month: 'short', year: 'numeric' });
  },
  timeSince(dateStr) {
    const now = new Date(), d = new Date(dateStr);
    const diff = Math.floor((now - d) / 86400000);
    if (diff === 0) return 'Today';
    if (diff === 1) return 'Yesterday';
    if (diff < 30) return `${diff} days ago`;
    if (diff < 365) return `${Math.floor(diff / 30)} months ago`;
    return `${Math.floor(diff / 365)} years ago`;
  },
  statusBadge(status) {
    const map = {
      pending: 'bg-amber-100 text-amber-800',
      shipped: 'bg-blue-100 text-blue-800',
      delivered: 'bg-green-100 text-green-800',
      cancelled: 'bg-red-100 text-red-800',
      available: 'bg-green-100 text-green-800',
      limited: 'bg-amber-100 text-amber-800',
      paid: 'bg-green-100 text-green-800',
    };
    return map[status] || 'bg-gray-100 text-gray-800';
  },
  getRatingStars(rating) {
    const full = Math.floor(rating);
    const half = rating % 1 >= 0.5;
    let html = '';
    for (let i = 0; i < full; i++) html += '<span class="text-amber-400">★</span>';
    if (half) html += '<span class="text-amber-400">½</span>';
    for (let i = full + (half ? 1 : 0); i < 5; i++) html += '<span class="text-gray-300">★</span>';
    return html;
  },
  getRecommendedCrops(districtId) {
    const db = window.CropSaverDB;
    return db.crops.filter(c => c.recommended.includes(districtId))
      .sort((a, b) => b.droughtScore - a.droughtScore);
  },
  // Offline queue management
  queueAction(action) {
    const queue = JSON.parse(localStorage.getItem('cs_offline_queue') || '[]');
    queue.push({ ...action, queued: Date.now() });
    localStorage.setItem('cs_offline_queue', JSON.stringify(queue));
  },
  syncOfflineQueue() {
    const queue = JSON.parse(localStorage.getItem('cs_offline_queue') || '[]');
    if (queue.length === 0) return;
    // In production: POST to backend API
    console.log('Syncing offline queue:', queue.length, 'actions');
    localStorage.removeItem('cs_offline_queue');
    CropSaverUtils.showToast(`Synced ${queue.length} offline actions`, 'success');
  },
  showToast(message, type = 'info') {
    const colors = { success: '#16a34a', error: '#dc2626', info: '#0369a1', warning: '#d97706' };
    const toast = document.createElement('div');
    toast.className = 'fixed bottom-6 right-6 z-50 flex items-center gap-3 px-5 py-3 rounded-xl text-white text-sm font-medium shadow-2xl';
    toast.style.cssText = `background:${colors[type]};animation:slideUp 0.3s ease;max-width:320px`;
    toast.innerHTML = `<span>${message}</span>`;
    document.body.appendChild(toast);
    setTimeout(() => { toast.style.opacity = '0'; toast.style.transition = 'opacity 0.3s'; setTimeout(() => toast.remove(), 300); }, 3500);
  },
};

// Listen for online/offline events
window.addEventListener('online', () => {
  CropSaverUtils.showToast('Back online — syncing data...', 'success');
  setTimeout(CropSaverUtils.syncOfflineQueue, 1000);
});
window.addEventListener('offline', () => {
  CropSaverUtils.showToast('You are offline — app still works!', 'warning');
});

if (typeof module !== 'undefined') { module.exports = { CropSaverAuth, CropSaverUtils }; }
else { window.CropSaverAuth = CropSaverAuth; window.CropSaverUtils = CropSaverUtils; }
