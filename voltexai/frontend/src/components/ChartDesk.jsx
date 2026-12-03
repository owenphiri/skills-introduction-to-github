// src/components/ChartDesk.jsx — the shared chart panel for every analysis page.
// TradingView for the market itself, the VoltexAI levels chart for the engine's
// exact entry/stop/targets, and a two-timeframe view like Top-Down Analysis.
import { lazy, Suspense, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { TradingViewChart } from "./TradingViewChart";
import { tvSymbol, STUDY_PRESETS } from "../lib/tradingview";
import { normalizeSignal, signalLevels, tradeUrl, copilotUrl, HIGHER_TF } from "../lib/signals";

// the charting library only loads when someone opens the levels view
const LevelsChart = lazy(() => import("./LevelsChart").then((m) => ({ default: m.LevelsChart })));
const NO_LEVELS = [];
const VIEWS = [
  { id: "tv", label: "TradingView" },
  { id: "mtf", label: "Top-down" },
  { id: "levels", label: "Engine levels" },
];

export function ChartDesk({
  symbol, timeframe = "H1", timeframes, onTimeframe, signal, eyebrow, height = 480,
  showActions = true, extraLevels = NO_LEVELS,
}) {
  const sig = useMemo(() => normalizeSignal(signal), [signal]);
  const sym = (sig?.symbol || symbol || "").toUpperCase();
  const tf = (sig?.timeframe || timeframe || "H1").toUpperCase();
  const [tvDown, setTvDown] = useState(false);   // TradingView blocked or offline
  const hasTv = Boolean(tvSymbol(sym)) && !tvDown;
  const [view, setView] = useState(hasTv ? "tv" : "levels");
  const [preset, setPreset] = useState("trend");
  const levels = useMemo(() => [...signalLevels(sig), ...extraLevels], [sig, extraLevels]);
  const current = !hasTv && view !== "levels" ? "levels" : view;
  const htf = HIGHER_TF[tf] || "D1";

  if (!sym) return null;
  return (
    <section className="vx-desk" aria-label={`${sym} chart`}>
      <header className="vx-desk-head">
        <div className="vx-desk-title">
          {eyebrow && <span className="vx-eyebrow">{eyebrow}</span>}
          <h2>
            {sym} <small>{tf}</small>
            {sig?.side && (
              <span className={`vx-pill vx-pill--${sig.side === "buy" ? "long" : "short"}`}>
                {sig.side === "buy" ? "LONG" : "SHORT"}
              </span>
            )}
            {sig?.grade && <span className="vx-chip">Grade {sig.grade}</span>}
          </h2>
        </div>
        <div className="vx-desk-controls">
          <div className="vx-tf-toggle" role="tablist" aria-label="Chart view">
            {VIEWS.map((v) => (
              <button key={v.id} role="tab" aria-selected={current === v.id}
                className={current === v.id ? "active" : ""} disabled={!hasTv && v.id !== "levels"}
                onClick={() => setView(v.id)}>{v.label}</button>
            ))}
          </div>
          {onTimeframe && (
            <div className="vx-tf-toggle" aria-label="Timeframe">
              {(timeframes || ["M5", "M15", "H1", "H4", "D1"]).map((t) => (
                <button key={t} className={t === tf ? "active" : ""} onClick={() => onTimeframe(t)}>{t}</button>
              ))}
            </div>
          )}
          {current === "tv" && (
            <select className="vx-desk-preset" value={preset} onChange={(e) => setPreset(e.target.value)}
              aria-label="Indicator set">
              {Object.entries(STUDY_PRESETS).map(([k, p]) => <option key={k} value={k}>{p.label}</option>)}
            </select>
          )}
        </div>
      </header>

      {current === "tv" && (
        <TradingViewChart symbol={sym} timeframe={tf} preset={preset} height={height}
          onError={() => setTvDown(true)} />
      )}
      {current === "mtf" && (
        <div className="vx-td-tv-grid">
          {[htf, tf].filter((t, i, a) => a.indexOf(t) === i).map((t, i) => (
            <div key={t} className="vx-td-tv-cell">
              <span className="vx-eyebrow">{t} · {i === 0 && t !== tf ? "bias" : "entry"} — TradingView</span>
              <TradingViewChart symbol={sym} timeframe={t} preset={i === 0 ? "trend" : "momentum"}
                height={Math.round(height * 0.8)} compact onError={() => setTvDown(true)} />
            </div>
          ))}
        </div>
      )}
      {tvDown && current === "levels" && (
        <p className="vx-muted vx-desk-note">TradingView couldn't load here, so this is the VoltexAI chart.</p>
      )}
      {current === "levels" && (
        <Suspense fallback={<div className="vx-tv-empty" style={{ height }}>Loading chart…</div>}>
          <LevelsChart symbol={sym} timeframe={tf} levels={levels} height={height} />
        </Suspense>
      )}

      {sig && (sig.entry !== null || sig.stop !== null || sig.tps.length > 0) && (
        <div className="vx-desk-levels">
          {sig.entry !== null && <div><span>Entry</span><b className="vx-mono">{sig.entry}</b></div>}
          {sig.stop !== null && <div><span>Stop</span><b className="vx-mono vx-down">{sig.stop}</b></div>}
          {sig.tps.map((p, i) => <div key={i}><span>TP{i + 1}</span><b className="vx-mono vx-up">{p}</b></div>)}
          {sig.rr && <div><span>R:R</span><b className="vx-mono">1:{sig.rr}</b></div>}
          {current !== "levels" && (
            <button className="vx-card-chart-btn" onClick={() => setView("levels")}>Show levels on chart</button>
          )}
        </div>
      )}

      {showActions && (
        <div className="vx-desk-actions">
          {sig?.side && (
            <Link className={`vx-btn-sm ${sig.side === "buy" ? "vx-btn-buy" : "vx-btn-sell"}`} to={tradeUrl(sig)}>
              Take this signal →
            </Link>
          )}
          <Link className="vx-btn-ghost vx-btn-sm" to={sig ? copilotUrl(sig) : `/copilot?symbol=${sym}&tf=${tf}`}>
            🤖 Check with Copilot
          </Link>
          <Link className="vx-btn-ghost vx-btn-sm" to={`/topdown?symbol=${sym}`}>Top-down</Link>
          <Link className="vx-btn-ghost vx-btn-sm" to={`/patterns?symbol=${sym}&tf=${tf}`}>Patterns</Link>
        </div>
      )}
    </section>
  );
}
