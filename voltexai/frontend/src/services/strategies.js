// src/services/strategies.js — Strategy Builder, backtests and the EA fleet
import { api } from "./api";

export const strategiesService = {
  catalog: () => api.get("/api/strategies/catalog"),
  presetBacktest: (eaId, { symbol, timeframe, bars = 1500 } = {}) => {
    const q = new URLSearchParams({ bars: String(bars) });
    if (symbol) q.set("symbol", symbol);
    if (timeframe) q.set("timeframe", timeframe);
    return api.get(`/api/strategies/presets/${eaId}/backtest?${q}`);
  },
  backtest: (body) => api.post("/api/strategies/backtest", body),
  optimize: (body) => api.post("/api/strategies/optimize", body),
  list: () => api.get("/api/strategies"),
  save: (body) => api.post("/api/strategies", body),
  update: (id, body) => api.put(`/api/strategies/${id}`, body),
  remove: (id) => api.del(`/api/strategies/${id}`),
};

export const fleetService = {
  mine: () => api.get("/api/fleet"),
  deploy: (body) => api.post("/api/fleet/deploy", body),
  pause: (id) => api.post(`/api/fleet/${id}/pause`),
  resume: (id) => api.post(`/api/fleet/${id}/resume`),
  stop: (id) => api.del(`/api/fleet/${id}`),
  run: () => api.post("/api/fleet/run"),
  review: () => api.get("/api/fleet/review"),
};
