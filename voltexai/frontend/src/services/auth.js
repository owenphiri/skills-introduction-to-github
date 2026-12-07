// src/services/auth.js
import { api, tokenStore, ensureAwake } from "./api";

export const authService = {
  // Returns {verification_required: true, email, message} when the email must be
  // confirmed first; otherwise stores the session tokens.
  async register({ email, password, full_name, country, phone, referral_code }) {
    await ensureAwake();
    const data = await api.post("/api/auth/register", {
      email, password, full_name, country, phone, ...(referral_code ? { referral_code } : {}),
    });
    if (data.access_token) tokenStore.set(data.access_token, data.refresh_token);
    return data;
  },

  async login({ email, password }) {
    await ensureAwake();
    const data = await api.post("/api/auth/login", { email, password });
    tokenStore.set(data.access_token, data.refresh_token);
    return data;
  },

  async logout() {
    try { await api.post("/api/auth/logout"); } catch { /* ignore */ }
    tokenStore.clear();
  },

  async me() {
    return api.get("/api/auth/me");
  },

  async forgot(email) {
    await ensureAwake();
    return api.post("/api/auth/forgot", { email });
  },

  async reset(token, new_password) {
    return api.post("/api/auth/reset", { token, new_password });
  },

  // Confirms the email; the API signs the user in (returns tokens).
  async verify(token) {
    await ensureAwake();
    const data = await api.post("/api/auth/verify", { token });
    if (data.access_token) tokenStore.set(data.access_token, data.refresh_token);
    return data;
  },

  async resendVerification(email) {
    await ensureAwake();
    return api.post("/api/auth/resend-verification", { email });
  },

  isAuthenticated() {
    return !!tokenStore.access;
  },
};
