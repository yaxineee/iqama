// Session state (tokens + current user). Tokens live in localStorage so a reload
// keeps the user signed in; the access token is short-lived (15 min) and the
// refresh token is blacklisted on logout. All rendering uses textContent, which
// is the main protection against token theft through XSS.
const KEY = "iqama.session";

function read() {
  try {
    return JSON.parse(localStorage.getItem(KEY)) || {};
  } catch {
    return {};
  }
}

const state = read();

export const session = {
  get access() { return state.access; },
  get refresh() { return state.refresh; },
  get user() { return state.user; },
  get isAuthenticated() { return Boolean(state.access && state.user); },
  get role() { return state.user?.role; },
  get isAdmin() { return state.user?.role === "ADMIN"; },
  get isStudent() { return state.user?.role === "STUDENT"; },
  get isEmployer() { return state.user?.role === "EMPLOYER"; },
  setTokens(access, refresh) {
    state.access = access;
    state.refresh = refresh;
    save();
  },
  setUser(user) {
    state.user = user;
    save();
  },
  clear() {
    delete state.access;
    delete state.refresh;
    delete state.user;
    save();
  },
};

function save() {
  try {
    localStorage.setItem(KEY, JSON.stringify(state));
  } catch {
    /* private mode: session stays in memory */
  }
}

export const prefs = {
  get(name, fallback) {
    try { return localStorage.getItem(`iqama.${name}`) ?? fallback; } catch { return fallback; }
  },
  set(name, value) {
    try { localStorage.setItem(`iqama.${name}`, value); } catch { /* ignore */ }
  },
};
