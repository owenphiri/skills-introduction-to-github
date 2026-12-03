// src/services/copilot.js — AI Copilot client (SSE stream + proposals)
import { api, tokenStore, API_BASE_URL } from "./api";

export const copilotService = {
  status: () => api.get("/api/copilot/status"),
  candles: (symbol, timeframe = "H1", count = 150) =>
    api.get(`/api/copilot/candles?symbol=${encodeURIComponent(symbol)}&timeframe=${timeframe}&count=${count}`),
  proposals: (status) =>
    api.get(`/api/copilot/proposals${status ? `?status=${status}` : ""}`),
  confirm: (id) => api.post(`/api/copilot/proposals/${id}/confirm`),
  reject: (id) => api.post(`/api/copilot/proposals/${id}/reject`),

  /**
   * Stream one Copilot turn. `onEvent` receives every server event
   * ({type: delta|thinking|tool_pending|tool_start|tool_result|chart|proposal|error|done}).
   * Resolves with the conversation id.
   */
  async stream({ message, conversationId }, onEvent) {
    const access = tokenStore.access;
    const res = await fetch(`${API_BASE_URL}/api/copilot/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: access ? `Bearer ${access}` : "",
      },
      body: JSON.stringify({ message, conversation_id: conversationId || null }),
    });
    if (!res.ok || !res.body) {
      let detail = `HTTP ${res.status}`;
      try { detail = (await res.json()).detail || detail; } catch { /* not JSON */ }
      if (res.status === 401) detail = "Your session expired — please log in again.";
      onEvent({ type: "error", message: detail });
      return conversationId;
    }
    const convo = Number(res.headers.get("X-Conversation-Id")) || conversationId;
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const chunks = buffer.split("\n\n");
      buffer = chunks.pop() || "";
      for (const chunk of chunks) {
        if (!chunk.startsWith("data: ")) continue;
        try { onEvent(JSON.parse(chunk.slice(6))); } catch { /* partial or bad line */ }
      }
    }
    return convo;
  },
};
