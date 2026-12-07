// src/components/MarketStage3D.jsx — the landing page's live 3D market stage.
// Feeds lib/marketStage.js with streaming quotes and real XAUUSD candles, cycles
// through market groups, and falls back to a plain live board without WebGL.
import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { marketsService } from "../services/markets";
import { copilotService } from "../services/copilot";

export const GROUPS = [
  { id: "metals", label: "Gold & Metals", symbols: ["XAUUSD", "XAGUSD"] },
  { id: "commodities", label: "Commodities", symbols: ["XAUUSD", "XAGUSD", "WTIUSD", "XBRUSD"] },
  { id: "crypto", label: "Crypto", symbols: ["BTCUSD", "ETHUSD", "SOLUSD", "BNBUSD", "XRPUSD"] },
  { id: "indices", label: "Indices", symbols: ["US30", "NAS100", "SPX500", "GER40", "UK100", "JP225"] },
];
const ALL = [...new Set(GROUPS.flatMap((g) => g.symbols))];
const CYCLE_MS = 7000;

function prefersReducedMotion() {
  try { return window.matchMedia("(prefers-reduced-motion: reduce)").matches; } catch { return false; }
}

export default function MarketStage3D() {
  const host = useRef(null);
  const stage = useRef(null);
  const [quotes, setQuotes] = useState({});
  const [group, setGroup] = useState(0);
  const [manualUntil, setManualUntil] = useState(0);
  const [source, setSource] = useState("");
  const [noWebgl, setNoWebgl] = useState(false);
  const reduced = useMemo(prefersReducedMotion, []);

  // build the 3D stage once
  useEffect(() => {
    let disposed = false;
    import("../lib/marketStage").then(({ createMarketStage, webglAvailable }) => {
      if (disposed || !host.current) return;
      if (!webglAvailable()) { setNoWebgl(true); return; }
      try {
        stage.current = createMarketStage(host.current, { reducedMotion: reduced });
        stage.current.setGroup(GROUPS[0].symbols);
      } catch { setNoWebgl(true); }
    });
    return () => { disposed = true; stage.current?.dispose(); stage.current = null; };
  }, [reduced]);

  // live quotes for every symbol on stage
  useEffect(() => {
    let alive = true;
    const merge = (list) => {
      if (!alive) return;
      const m = Object.fromEntries(list.map((q) => [q.symbol, q]));
      setQuotes((prev) => ({ ...prev, ...m }));
    };
    marketsService.quotes({ symbols: ALL }).then((d) => merge(d.quotes || [])).catch(() => {});
    const ws = marketsService.openStream(ALL, merge);
    return () => { alive = false; ws?.close?.(); };
  }, []);

  // real gold candles for the ribbon (refreshed every 5 minutes)
  useEffect(() => {
    let alive = true;
    const load = () => copilotService.candles("XAUUSD", "H1", 60).then((r) => {
      if (!alive) return;
      setSource(r.data_source || "");
      stage.current?.setCandles(r.candles);
    }).catch(() => {});
    const first = setTimeout(load, 400);          // after the stage has mounted
    const t = setInterval(load, 300000);
    return () => { alive = false; clearTimeout(first); clearInterval(t); };
  }, []);

  useEffect(() => { stage.current?.setQuotes(quotes); }, [quotes]);

  // cycle market groups unless the visitor picked one recently
  useEffect(() => {
    if (reduced) return undefined;
    const t = setInterval(() => {
      if (Date.now() < manualUntil) return;
      setGroup((g) => (g + 1) % GROUPS.length);
    }, CYCLE_MS);
    return () => clearInterval(t);
  }, [manualUntil, reduced]);

  useEffect(() => {
    stage.current?.setGroup(GROUPS[group].symbols);
    stage.current?.setQuotes(quotes);
  }, [group]); // eslint-disable-line react-hooks/exhaustive-deps

  const pick = (i) => { setGroup(i); setManualUntil(Date.now() + 30000); };
  const g = GROUPS[group];
  const gold = quotes.XAUUSD;
  const leader = g.symbols.map((s) => quotes[s]).filter(Boolean)
    .sort((a, b) => Math.abs(b.change_pct) - Math.abs(a.change_pct))[0];
  const live = source && source !== "synthetic";

  return (
    <section className="vx-stage" aria-label="Live market stage">
      <div ref={host} className="vx-stage-canvas" aria-hidden="true" />
      {noWebgl && (
        <div className="vx-stage-fallback">
          {g.symbols.map((s) => {
            const q = quotes[s];
            return (
              <div key={s} className="vx-stage-fb-bar">
                <i style={{ height: `${q ? 12 + Math.min(Math.abs(q.change_pct), 4) * 20 : 12}%` }}
                  className={q && q.change_pct < 0 ? "down" : "up"} />
                <span>{s.replace("USD", "")}</span>
              </div>
            );
          })}
        </div>
      )}

      <div className="vx-stage-hud">
        <div className="vx-stage-top">
          <span className="vx-stage-eyebrow"><span className="vx-live-dot-sm" aria-hidden="true" /> Live market stage</span>
          {gold && (
            <span className="vx-stage-gold">
              XAU/USD <b>{Number(gold.price).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</b>
              <em className={gold.change_pct >= 0 ? "vx-up" : "vx-down"}>
                {gold.change_pct >= 0 ? "▲ +" : "▼ "}{Number(gold.change_pct).toFixed(2)}%</em>
            </span>
          )}
        </div>

        <div className="vx-stage-bottom">
          <div className="vx-stage-tabs" role="tablist" aria-label="Market group">
            {GROUPS.map((x, i) => (
              <button key={x.id} role="tab" aria-selected={i === group}
                className={i === group ? "active" : ""} onClick={() => pick(i)}>{x.label}</button>
            ))}
          </div>
          <p className="vx-stage-caption">
            <b>{g.label}</b>
            {leader && <> · biggest move: {leader.symbol} <span className={leader.change_pct >= 0 ? "vx-up" : "vx-down"}>
              {leader.change_pct >= 0 ? "+" : ""}{Number(leader.change_pct).toFixed(2)}%</span></>}
            {" · "}bar height = today's % move
          </p>
          <div className="vx-stage-cta">
            <Link to="/desk" className="vx-btn-primary vx-btn-sm">Trade it on the Desk</Link>
            <Link to="/topdown?symbol=XAUUSD" className="vx-btn-ghost vx-btn-sm">Gold top-down</Link>
            <span className={`vx-src-badge ${live ? "live" : "sim"}`}>
              {live ? `Candles · ${source}` : source ? "Simulated candles" : "Loading…"}
            </span>
          </div>
        </div>
      </div>
    </section>
  );
}
