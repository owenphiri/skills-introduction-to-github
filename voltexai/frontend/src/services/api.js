// src/services/api.js
// VoltexAI - HTTP client with automatic JWT injection and 401 -> refresh flow.

// API base resolution:
//  1. VITE_API_URL (set in Vercel/host env) always wins.
//  2. On localhost, default to the local dev backend.
//  3. Otherwise (production) default to the live Render API.
const DEFAULT_PROD_API = "https://voltexai-api.onrender.com";
const _isLocal =
  typeof window !== "undefined" &&
  /^(localhost|127\.0\.0\.1|\[::1\])$/.test(window.location.hostname);
const API_BASE =
  import.meta.env.VITE_API_URL || (_isLocal ? "http://localhost:8000" : DEFAULT_PROD_API);

const TOKEN_KEY = "voltexai_access";
const REFRESH_KEY = "voltexai_refresh";

export const tokenStore = {
  get access() {
    return localStorage.getItem(TOKEN_KEY);
  },
  get refresh() {
    return localStorage.getItem(REFRESH_KEY);
  },
  set(access, refresh) {
    localStorage.setItem(TOKEN_KEY, access);
    if (refresh) localStorage.setItem(REFRESH_KEY, refresh);
  },
  clear() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(REFRESH_KEY);
  },
};

// ---- waking a sleeping API ----
// Free hosting (Render) puts the API to sleep when idle; the first request then
// waits ~30-60s while it boots, and a browser can give up with "Failed to fetch".
// ensureAwake() polls /health until the API answers, announcing progress through
// a "vx:api-waking" window event so forms can say what is happening.
let wakePromise = null;
let awakeUntil = 0;

function announce(waking) {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent("vx:api-waking", { detail: { waking } }));
  }
}

export function ensureAwake({ timeoutMs = 90000 } = {}) {
  if (Date.now() < awakeUntil) return Promise.resolve(true);
  if (wakePromise) return wakePromise;
  const started = Date.now();
  let announced = false;
  wakePromise = (async () => {
    try {
      while (Date.now() - started < timeoutMs) {
        try {
          const r = await fetch(`${API_BASE}/health`, { cache: "no-store" });
          if (r.ok) { awakeUntil = Date.now() + 5 * 60 * 1000; return true; }
        } catch { /* network error while the server boots */ }
        if (!announced) { announced = true; announce(true); }
        await new Promise((res) => setTimeout(res, 3000));
      }
      return false;
    } finally {
      if (announced) announce(false);
      wakePromise = null;
    }
  })();
  return wakePromise;
}

const NETWORK_MESSAGE = "Can't reach the VoltexAI server right now. It may be starting up; "
  + "please try again in a moment.";

let refreshPromise = null;

async function refreshAccessToken() {
  if (refreshPromise) return refreshPromise;          // de-dupe concurrent refreshes
  const refresh = tokenStore.refresh;
  if (!refresh) throw new Error("No refresh token");

  refreshPromise = fetch(`${API_BASE}/api/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refresh }),
  })
    .then(async (r) => {
      if (!r.ok) {
        tokenStore.clear();
        throw new Error("Refresh failed");
      }
      const data = await r.json();
      tokenStore.set(data.access_token, data.refresh_token);
      return data.access_token;
    })
    .finally(() => {
      refreshPromise = null;
    });

  return refreshPromise;
}

async function request(path, { method = "GET", body, headers = {}, retry = true } = {}) {
  // Only send Content-Type with a body: on a GET it forces the browser to make an
  // extra CORS preflight round trip before every request.
  const opts = {
    method,
    headers: { ...(body !== undefined ? { "Content-Type": "application/json" } : {}), ...headers },
  };
  const access = tokenStore.access;
  if (access) opts.headers["Authorization"] = `Bearer ${access}`;
  if (body !== undefined) opts.body = typeof body === "string" ? body : JSON.stringify(body);

  let res;
  try {
    res = await fetch(`${API_BASE}${path}`, opts);
  } catch {
    // the API may be asleep: wake it, then try once more
    if (await ensureAwake()) {
      try { res = await fetch(`${API_BASE}${path}`, opts); } catch { /* fall through */ }
    }
    if (!res) {
      const err = new Error(NETWORK_MESSAGE);
      err.status = 0;
      throw err;
    }
  }

  if (res.status === 401 && retry && tokenStore.refresh) {
    try {
      const newToken = await refreshAccessToken();
      opts.headers["Authorization"] = `Bearer ${newToken}`;
      res = await fetch(`${API_BASE}${path}`, opts);
    } catch {
      // fall through; caller sees 401 and routes to login
    }
  }

  const text = await res.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = null; }   // e.g. a proxy error page
  if (!res.ok && !data && res.status >= 500) {
    const err = new Error(NETWORK_MESSAGE);
    err.status = res.status;
    throw err;
  }

  if (!res.ok) {
    const err = new Error((data && data.detail) || `HTTP ${res.status}`);
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

export const api = {
  get: (p, h) => request(p, { method: "GET", headers: h }),
  post: (p, body, h) => request(p, { method: "POST", body, headers: h }),
  put: (p, body, h) => request(p, { method: "PUT", body, headers: h }),
  del: (p, h) => request(p, { method: "DELETE", headers: h }),

  // SSE streaming for the Terminal page
  async stream(path, body, onDelta, onDone, onError) {
    const access = tokenStore.access;
    const res = await fetch(`${API_BASE}${path}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: access ? `Bearer ${access}` : "",
      },
      body: JSON.stringify(body),
    });
    if (!res.ok || !res.body) {
      onError && onError(new Error(`HTTP ${res.status}`));
      return;
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split("\n\n");
      buffer = events.pop() || "";
      for (const evt of events) {
        if (!evt.startsWith("data: ")) continue;
        try {
          const payload = JSON.parse(evt.slice(6));
          if (payload.type === "delta") onDelta && onDelta(payload.text);
          else if (payload.type === "done") onDone && onDone(payload);
          else if (payload.type === "error") onError && onError(new Error(payload.message));
        } catch {
          /* ignore parse errors */
        }
      }
    }
  },
};

export const API_BASE_URL = API_BASE;
