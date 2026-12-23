const BASE = import.meta.env.VITE_API_BASE_URL || "";

function getCookie(name) {
  const prefix = `${name}=`;
  const parts = document.cookie.split(";");
  for (const raw of parts) {
    const c = raw.trim();
    if (c.startsWith(prefix)) {
      return decodeURIComponent(c.slice(prefix.length));
    }
  }
  return "";
}

export class ApiError extends Error {
  constructor(message, status, data) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

export async function apiRequest(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = { ...(options.headers || {}) };

  const isUnsafe = ["POST", "PUT", "PATCH", "DELETE"].includes(method);
  if (isUnsafe) {
    const csrf = getCookie("ledgera_csrf");
    if (csrf) {
      headers["X-CSRF-Token"] = csrf;
    }
  }

  let body = options.body;
  if (body !== undefined && !(body instanceof FormData) && typeof body !== "string") {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(body);
  }

  const response = await fetch(`${BASE}/api/v1${path}`, {
    method,
    headers,
    body,
    credentials: "include",
  });

  if (response.status === 204) {
    return null;
  }

  const contentType = response.headers.get("content-type") || "";
  const isJson = contentType.includes("application/json");
  const data = isJson ? await response.json() : await response.text();

  if (!response.ok) {
    const message =
      (isJson && data?.detail) ||
      (response.status === 401 ? "Please sign in to continue." : "Request failed. Please try again.");
    throw new ApiError(message, response.status, data);
  }

  return data;
}

export const api = {
  // Auth
  register: (payload) => apiRequest("/auth/register", { method: "POST", body: payload }),
  login: (payload) => apiRequest("/auth/login", { method: "POST", body: payload }),
  logout: () => apiRequest("/auth/logout", { method: "POST" }),
  me: () => apiRequest("/auth/me"),
  forgotPassword: (email) =>
    apiRequest("/auth/forgot-password", { method: "POST", body: { email } }),
  resetPassword: (token, new_password) =>
    apiRequest("/auth/reset-password", { method: "POST", body: { token, new_password } }),
  changePassword: (current_password, new_password) =>
    apiRequest("/auth/change-password", {
      method: "POST",
      body: { current_password, new_password },
    }),
  listSessions: () => apiRequest("/auth/sessions"),
  revokeSession: (id) => apiRequest(`/auth/sessions/${id}`, { method: "DELETE" }),

  // Profile
  updateProfile: (payload) => apiRequest("/profile", { method: "PATCH", body: payload }),

  // Categories
  listCategories: (type) => apiRequest(`/categories${type ? `?type=${type}` : ""}`),
  createCategory: (payload) => apiRequest("/categories", { method: "POST", body: payload }),
  updateCategory: (id, payload) =>
    apiRequest(`/categories/${id}`, { method: "PATCH", body: payload }),
  deleteCategory: (id) => apiRequest(`/categories/${id}`, { method: "DELETE" }),

  // Transactions
  listTransactions: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "" && v !== false) {
        qs.set(k, String(v));
      }
    });
    const query = qs.toString();
    return apiRequest(`/transactions${query ? `?${query}` : ""}`);
  },
  createTransaction: (payload) => apiRequest("/transactions", { method: "POST", body: payload }),
  updateTransaction: (id, payload) =>
    apiRequest(`/transactions/${id}`, { method: "PATCH", body: payload }),
  deleteTransaction: (id) => apiRequest(`/transactions/${id}`, { method: "DELETE" }),

  // Budgets
  getBudgets: (year, month) => apiRequest(`/budgets?year=${year}&month=${month}`),
  createBudget: (payload) => apiRequest("/budgets", { method: "POST", body: payload }),
  updateBudget: (id, payload) => apiRequest(`/budgets/${id}`, { method: "PATCH", body: payload }),
  deleteBudget: (id) => apiRequest(`/budgets/${id}`, { method: "DELETE" }),

  // Dashboard
  getDashboard: (year, month) => apiRequest(`/dashboard?year=${year}&month=${month}`),

  // Reports
  getReportSummary: (startDate, endDate) =>
    apiRequest(`/reports/summary?start_date=${startDate}&end_date=${endDate}`),
  getIncomeSummary: (year, month) =>
    apiRequest(`/reports/income-summary?year=${year}&month=${month}`),
  exportCsvUrl: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, String(v));
    });
    const query = qs.toString();
    return `${BASE}/api/v1/reports/export-csv${query ? `?${query}` : ""}`;
  },
};
