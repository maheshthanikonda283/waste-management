const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

export function getStoredToken() {
  return localStorage.getItem("ecosort_token");
}

export function setStoredToken(token) {
  if (token) localStorage.setItem("ecosort_token", token);
  else localStorage.removeItem("ecosort_token");
}

async function request(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  const token = getStoredToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let errText = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      errText = data.detail || errText;
    } catch {
      // ignore parse errors
    }
    throw new Error(errText);
  }
  return res.json();
}

export const api = {
  health: () => request("/api/health"),
  login: (email, password) =>
    request("/api/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  dashboard: () => request("/api/dashboard/summary"),
  categories: () => request("/api/detection/categories"),
  detectionHistory: () => request("/api/detection/history"),
  detectImage: (file, source = "upload", autoSort = false) => {
    const fd = new FormData();
    fd.append("file", file);
    return request(`/api/detection/image?source=${source}&auto_sort=${autoSort}`, {
      method: "POST",
      body: fd,
    });
  },
  sortingStatus: () => request("/api/sorting/status"),
  sortingHistory: () => request("/api/sorting/history"),
  sortingSimulate: (body) =>
    request("/api/sorting/simulate", { method: "POST", body: JSON.stringify(body) }),
  sortingOverride: (body) =>
    request("/api/sorting/manual-override", { method: "POST", body: JSON.stringify(body) }),
  bins: () => request("/api/bins"),
  binDetail: (id) => request(`/api/bins/${id}`),
  pushBinReading: (body) =>
    request("/api/bins/readings", { method: "POST", body: JSON.stringify(body) }),
  predictBins: () => request("/api/bins/predict", { method: "POST" }),
  cityOverview: () => request("/api/city/overview"),
  cityWards: () => request("/api/city/wards"),
  cityHotspots: () => request("/api/city/hotspots"),
  reports: () => request("/api/citizen/reports"),
  createReport: (body) =>
    request("/api/citizen/reports", { method: "POST", body: JSON.stringify(body) }),
  updateReportStatus: (id, status) =>
    request(`/api/citizen/reports/${id}`, { method: "PATCH", body: JSON.stringify({ status }) }),
  centers: () => request("/api/recycling-centers"),
  tasks: () => request("/api/collection/tasks"),
  completeTask: (id, collected_weight_kg) =>
    request(`/api/collection/tasks/${id}/complete`, {
      method: "POST",
      body: JSON.stringify({ collected_weight_kg }),
    }),
  routes: () => request("/api/collection/routes"),
  optimizeRoutes: (body) =>
    request("/api/collection/routes/optimize", { method: "POST", body: JSON.stringify(body) }),
  sustainability: () => request("/api/sustainability/overview"),
  models: () => request("/api/models/performance"),
  trainModels: () => request("/api/models/train", { method: "POST" }),
  notifications: () => request("/api/notifications"),
  markRead: (id) => request(`/api/notifications/${id}/read`, { method: "PATCH" }),
  users: () => request("/api/users"),
  auditLogs: () => request("/api/audit-logs"),
  config: () => request("/api/config"),
  updateConfig: (body) =>
    request("/api/config", { method: "PATCH", body: JSON.stringify(body) }),
};
