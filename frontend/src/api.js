const API_BASE = import.meta.env.VITE_API_URL || '/api';

export function getStoredToken() {
  return localStorage.getItem('skillmap_token') || '';
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem('skillmap_token', token);
  } else {
    localStorage.removeItem('skillmap_token');
  }
}

export function getStoredGeminiKey() {
  return localStorage.getItem('skillmap_gemini_key') || '';
}

export function setStoredGeminiKey(key) {
  if (key) {
    localStorage.setItem('skillmap_gemini_key', key.trim());
  } else {
    localStorage.removeItem('skillmap_gemini_key');
  }
}

async function request(path, options = {}) {
  const token = getStoredToken();
  const geminiKey = getStoredGeminiKey();

  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  };

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  if (geminiKey) {
    headers['X-Gemini-Api-Key'] = geminiKey;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return data;
}

export const api = {
  health: () => request('/health'),
  register: (payload) => request('/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
  login: (payload) => request('/auth/login', { method: 'POST', body: JSON.stringify(payload) }),
  me: () => request('/auth/me'),
  listModules: () => request('/modules'),
  getModule: (id) => request(`/modules/${id}`),
  generateModule: (payload) => request('/modules/generate', { method: 'POST', body: JSON.stringify(payload) }),
  updateProgress: (id, payload) => request(`/modules/${id}/progress`, { method: 'PATCH', body: JSON.stringify(payload) }),
  chatTutor: (id, payload) => request(`/modules/${id}/chat`, { method: 'POST', body: JSON.stringify(payload) }),
  deleteModule: (id) => request(`/modules/${id}`, { method: 'DELETE' }),
};
