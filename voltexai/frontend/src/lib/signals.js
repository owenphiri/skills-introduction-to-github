// src/lib/signals.js — one shape for every kind of engine signal (scanner,
// VIP Pro Signals, top-down, liquidity) so charts and "take this signal"
// links work the same everywhere.

const num = (v) => {
  const n = Number(v);
  return v === null || v === undefined || v === "" || !Number.isFinite(n) ? null : n;
};

/** Normalise a signal from any engine to {symbol, timeframe, side, entry, stop, tps, ...}. */
export function normalizeSignal(s) {
  if (!s || !s.symbol) return null;
  const dir = String(s.direction || s.side || "").toLowerCase();
  const side = ["long", "buy", "bullish"].includes(dir) ? "buy"
    : ["short", "sell", "bearish"].includes(dir) ? "sell" : null;
  return {
    symbol: String(s.symbol).toUpperCase(),
    timeframe: s.timeframe || null,
    side,
    entry: num(s.entry),
    stop: num(s.stop_loss ?? s.sl),
    tps: [s.tp1, s.tp2, s.tp3, s.tp4].map(num).filter((v) => v !== null),
    grade: s.grade || null,
    rr: s.risk_reward_tp1 ?? s.risk_reward ?? null,
    source: s.source || null,
  };
}

/** Price lines for the VoltexAI levels chart. */
export function signalLevels(sig) {
  if (!sig) return [];
  const out = [];
  if (sig.entry !== null) out.push({ price: sig.entry, kind: "entry", label: "Entry" });
  if (sig.stop !== null) out.push({ price: sig.stop, kind: "sl", label: "SL" });
  sig.tps.forEach((p, i) => out.push({ price: p, kind: "tp", label: `TP${i + 1}` }));
  return out;
}

/** Trade Desk link with the signal's side, stop and first target filled in. */
export function tradeUrl(sig, extra = {}) {
  if (!sig) return "/trade";
  const q = new URLSearchParams();
  q.set("symbol", sig.symbol);
  if (sig.side) q.set("side", sig.side);
  if (sig.stop !== null) q.set("sl", String(sig.stop));
  if (sig.tps[0] !== undefined) q.set("tp", String(sig.tps[0]));
  if (sig.timeframe) q.set("tf", sig.timeframe);
  Object.entries(extra).forEach(([k, v]) => v !== undefined && v !== null && q.set(k, String(v)));
  return `/trade?${q.toString()}`;
}

/** Copilot link that asks Claude to check the signal before trading it. */
export function copilotUrl(sig) {
  if (!sig) return "/copilot";
  const q = new URLSearchParams({ symbol: sig.symbol });
  if (sig.timeframe) q.set("tf", sig.timeframe);
  const lv = [sig.entry !== null && `entry ${sig.entry}`, sig.stop !== null && `stop ${sig.stop}`,
    sig.tps[0] !== undefined && `target ${sig.tps[0]}`].filter(Boolean).join(", ");
  q.set("q", `Check this ${sig.side || ""} signal on ${sig.symbol}${sig.timeframe ? ` ${sig.timeframe}` : ""}`
    + `${lv ? ` (${lv})` : ""} against the live data and tell me if it still holds.`);
  return `/copilot?${q.toString()}`;
}

/** The next higher timeframe, for bias charts. */
export const HIGHER_TF = { M1: "M15", M5: "H1", M15: "H4", M30: "H4", H1: "D1", H4: "D1", D1: "D1" };
