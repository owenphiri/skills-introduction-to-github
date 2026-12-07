// src/components/MarketStage3D.jsx — the landing page's live 3D market stage.
// Feeds lib/marketStage.js with streaming quotes and real XAUUSD candles, cycles
// through market groups, and falls back to a plain live board without WebGL.
import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { marketsService } from "../services/markets";
import { copilotService } from "../services/copilot";
import { api } from "../services/api";
import { TvMiniQuote } from "./TvMiniQuote";

const VERDICT_STYLE = { LONG: "up", BUY: "up", SHORT: "down", SELL: "down" };
const fmt = (p) => (p === null || p === undefined ? "—"
  : Number(p).toLocaleString(undefined, { maximumFractionDigits: p >= 100 ? 2 : 5 }));

function DeepPanel({ symbol, deep, quote, onFocus, symbols }) {
  const e = deep?.entry || {};
  const liq = deep?.liquidity || {};
  const live = deep && !String(deep.data_source || "").includes("synthetic");
  const tone = VERDICT_STYLE[String(deep?.verdict || "").toUpperCase()] || "flat";
  return (
    <aside className="vx-deep" aria-label="VoltexAI Deep Analysis">
      <div className="vx-deep-head">
        <span className="vx-stage-eyebrow">VoltexAI Deep Analysis</span>
        <select value={symbol} onChange={(ev) => onFocus(ev.target.value)} aria-label="Market">
          {symbols.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
      </div>
      {!deep ? <p className="vx-muted">Analysing {symbol}…</p> : (
        <>
          <div className="vx-deep-verdict">
            <b className={`vx-deep-tag ${tone}`}>{deep.verdict}</b>
            {deep.grade && deep.grade !== "—" && <span className="vx-chip">Grade {deep.grade}</span>}
            <span className="vx-muted">{deep.label}</span>
          </div>
          <p className="vx-deep-headline">{deep.headline}</p>
          <div className="vx-deep-grid">
            <span>{deep.bias?.timeframe} bias</span><b>{deep.bias?.direction?.replace("_", " ")}</b>
            <span>{e.timeframe} entry</span><b>{e.direction?.replace("_", " ")}</b>
            {e.entry && <><span>Entry · Stop</span><b>{fmt(e.entry)} · <i className="vx-down">{fmt(e.stop_loss)}</i></b></>}
            {e.tp1 && <><span>Targets</span><b className="vx-up">{fmt(e.tp1)} · {fmt(e.tp2)}</b></>}
            {liq.range?.zone && <><span>Range zone</span><b>{liq.range.zone} (EQ {fmt(liq.range.equilibrium)})</b></>}
            {liq.likely_draw && <><span>Liquidity draw</span><b>{liq.likely_draw}</b></>}
            {deep.session?.label && <><span>Session</span><b>{deep.session.label}</b></>}
          </div>
          {(liq.sweep || liq.stance) && <p className="vx-deep-note">💧 {liq.sweep || liq.stance}</p>}
          <p className="vx-deep-src">
            <span className={`vx-src-badge ${live ? "live" : "sim"}`}>
              {live ? `Live candles · ${deep.data_source}` : "Simulated candles"}</span>
            {quote && <span className="vx-mono"> VoltexAI feed {fmt(quote.price)}</span>}
          </p>
        </>
      )}
      <div className="vx-deep-tv">
        <small className="vx-muted">TradingView live · compare the price</small>
        <TvMiniQuote symbol={symbol} height={140} />
      </div>
      <Link to={`/topdown?symbol=${symbol}`} className="vx-btn-ghost vx-btn-sm vx-deep-more">Full top-down →</Link>
    </aside>
  );
}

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
  const [focus, setFocus] = useState("XAUUSD");
  const [deep, setDeep] = useState(null);
  const reduced = useMemo(prefersReducedMotion, []);

  // build the 3D stage once
  useEffect(() => {
    let disposed = false;
    import("../lib/marketStage").then(({ createMarketStage, webglAvailable }) => {
      if (disposed || !host.current) return;
      if (!webglAvailable()) { setNoWebgl(true); return; }
      try {
        stage.current = createMarketStage(host.current, { reducedMotion: reduced,
          onPick: (s) => setFocus(s) });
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

  // candles for the focused market's ribbon (refreshed every 5 minutes)
  useEffect(() => {
    let alive = true;
    setDeep(null);
    const load = () => copilotService.candles(focus, "H1", 60).then((r) => {
      if (!alive) return;
      setSource(r.data_source || "");
      stage.current?.setCandles(r.candles, focus);
    }).catch(() => {});
    const first = setTimeout(load, 400);          // after the stage has mounted
    const t = setInterval(load, 300000);
    return () => { alive = false; clearTimeout(first); clearInterval(t); };
  }, [focus]);

  // VoltexAI Deep Analysis for the focused market, drawn into the 3D ribbon
  useEffect(() => {
    let alive = true;
    const load = () => api.get(`/api/signals/deep/${focus}?mode=day`).then((d) => {
      if (!alive) return;
      setDeep(d);
      stage.current?.setLevels(d.levels);
    }).catch(() => {});
    load();
    const t = setInterval(load, 60000);
    return () => { alive = false; clearInterval(t); stage.current?.setLevels([]); };
  }, [focus]);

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
    <div className="vx-stage-wrap">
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
            {" · "}bar height = today's % move · click a bar to analyse it
          </p>
          <div className="vx-stage-cta">
            <Link to="/desk" className="vx-btn-primary vx-btn-sm">Trade it on the Desk</Link>
            <Link to="/topdown?symbol=XAUUSD" className="vx-btn-ghost vx-btn-sm">Gold top-down</Link>
            <span className={`vx-src-badge ${live ? "live" : "sim"}`}>
              {live ? `${focus} candles · ${source}` : source ? "Simulated candles" : "Loading…"}
            </span>
          </div>
        </div>
      </div>
    </section>
    <DeepPanel symbol={focus} deep={deep} quote={quotes[focus]} onFocus={setFocus} symbols={ALL} />
    </div>
  );
}
