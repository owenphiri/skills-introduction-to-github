// src/pages/Signals.jsx — algorithmic signal scanner board
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { NavBar } from "../components/NavBar";
import { Discussion } from "../components/Discussion";
import { useI18n } from "../i18n";
import { signalsService } from "../services/signals";
import { proSignalsService } from "../services/hub";
import { ChartDesk } from "../components/ChartDesk";
import { normalizeSignal, tradeUrl } from "../lib/signals";

const CLASSES = ["all", "forex", "metals", "energy", "indices", "crypto", "stocks"];
const TFS = ["M5", "M15", "M30", "H1", "H4"];

function ConfidenceBar({ value }) {
  return (
    <div className="vx-conf">
      <div className="vx-conf-fill" style={{ width: `${value * 10}%` }} />
      <span>{value}/10</span>
    </div>
  );
}

function gradeClass(g) {
  return g === "A+" ? "aplus" : g === "A" ? "a" : g === "B" ? "b" : "c";
}

function SignalCard({ s, selected, onChart }) {
  const long = s.direction === "LONG";
  const [why, setWhy] = useState(null);   // null | "loading" | {text, ai}
  const [discuss, setDiscuss] = useState(false);
  async function explain() {
    if (why && why !== "err") return;      // already loaded / loading
    setWhy("loading");
    try {
      const r = await signalsService.rationale(s.symbol, s.timeframe);
      setWhy({ text: r.rationale, ai: r.ai });
    } catch (e) {
      setWhy("err");
    }
  }
  return (
    <div className={`vx-signal-card vx-signal-card--${long ? "long" : "short"} ${selected ? "selected" : ""}`}>
      <div className="vx-signal-top">
        <div>
          <b className="vx-signal-symbol">{s.symbol}</b>
          <span className="vx-muted vx-signal-display">{s.display}</span>
        </div>
        <div className="vx-signal-badges">
          {s.grade && <span className={`vx-grade vx-grade--${gradeClass(s.grade)}`}>{s.grade}</span>}
          <span className={`vx-pill vx-pill--${long ? "long" : "short"}`}>{s.direction}</span>
        </div>
      </div>
      <ConfidenceBar value={s.confidence} />
      <div className="vx-signal-levels">
        <div><span>Entry</span><b className="vx-mono">{s.entry}</b></div>
        <div><span>Stop</span><b className="vx-mono vx-down">{s.stop_loss}</b></div>
        <div><span>TP1</span><b className="vx-mono vx-up">{s.tp1}</b></div>
        <div><span>TP2</span><b className="vx-mono vx-up">{s.tp2}</b></div>
        <div><span>TP3</span><b className="vx-mono vx-up">{s.tp3}</b></div>
        <div><span>R:R</span><b className="vx-mono">{s.risk_reward_tp3}</b></div>
      </div>
      <div className="vx-signal-factors">
        {s.confluence_factors?.slice(0, 4).map((f) => (
          <span key={f} className="vx-chip">{f}</span>
        ))}
      </div>
      <div className="vx-signal-foot">
        <span className="vx-muted">{s.session} · {s.timeframe}</span>
        <button className="vx-card-chart-btn" onClick={onChart}>📈 Chart</button>
        <button className="vx-inline-link vx-why-btn" onClick={explain}>
          {why === "loading" ? "Thinking…" : "Why this trade?"}
        </button>
        <button className="vx-inline-link" onClick={() => setDiscuss((v) => !v)}>
          💬 Discuss
        </button>
        <Link className="vx-inline-link" to={tradeUrl(normalizeSignal(s))}>
          Take {s.direction} →
        </Link>
      </div>
      {why && why !== "loading" && (
        <div className="vx-why">
          {why === "err"
            ? <span className="vx-muted">Sign in to see the AI rationale.</span>
            : <>
                <p>{why.text}</p>
                <span className="vx-why-tag">{why.ai ? "✦ AI rationale" : "Desk rationale"}</span>
              </>}
        </div>
      )}
      {discuss && (
        <div className="vx-signal-discuss">
          <Discussion title={`VoltexAI Signal — ${s.symbol}`} topic={`signal:${s.symbol}`} />
        </div>
      )}
    </div>
  );
}

export default function Signals() {
  const { t } = useI18n();
  const [assetClass, setAssetClass] = useState("all");
  const [timeframe, setTimeframe] = useState("M15");
  const [minConfidence, setMinConfidence] = useState(4);
  const [signals, setSignals] = useState([]);
  const [loading, setLoading] = useState(true);
  const [perf, setPerf] = useState(null);
  const [picked, setPicked] = useState(null);    // "SYMBOL-TF" of the charted signal

  useEffect(() => {
    proSignalsService.performance().then(setPerf).catch(() => {});
  }, []);

  useEffect(() => {
    let alive = true;
    const load = () => {
      setLoading(true);
      signalsService.scan({ assetClass, timeframe, minConfidence })
        .then((d) => {
          if (!alive) return;
          setSignals(d.signals);
          setLoading(false);
          // keep the chart on one signal across refreshes instead of jumping to the new #1
          const top = d.signals[0];
          if (top) setPicked((p) => p || `${top.symbol}-${top.timeframe}`);
        })
        .catch(() => alive && setLoading(false));
    };
    load();
    const t = setInterval(load, 8000);
    return () => { alive = false; clearInterval(t); };
  }, [assetClass, timeframe, minConfidence]);

  // chart the picked signal while it is still on the board, else the strongest one
  const active = signals.find((s) => `${s.symbol}-${s.timeframe}` === picked) || signals[0] || null;

  return (
    <div className="vx-page">
      <NavBar />
      <main className="vx-container">
        <div className="vx-page-head">
          <h1>Signal Scanner <span className="vx-live-dot">LIVE</span></h1>
          <p className="vx-muted">{t("pg.signals.sub")}</p>
        </div>

        {perf && perf.graded > 0 && (
          <div className="vx-perf-strip" title="Verified from closed VIP signals">
            <div className="vx-perf-stat"><b>{perf.win_rate}%</b><span>win rate</span></div>
            <div className="vx-perf-stat"><b>{perf.graded}</b><span>closed signals</span></div>
            {perf.profit_factor != null && (
              <div className="vx-perf-stat"><b>{perf.profit_factor}</b><span>profit factor</span></div>
            )}
            {perf.avg_win_r != null && (
              <div className="vx-perf-stat"><b>+{perf.avg_win_r}R</b><span>avg win</span></div>
            )}
            <span className="vx-perf-note">Verified · real closed trades, not a marketing claim</span>
          </div>
        )}

        <div className="vx-filters">
          <div className="vx-class-tabs">
            {CLASSES.map((c) => (
              <button key={c} className={c === assetClass ? "active" : ""}
                onClick={() => setAssetClass(c)}>{c}</button>
            ))}
          </div>
          <div className="vx-filters-right">
            <div className="vx-tf-toggle">
              {TFS.map((tf) => (
                <button key={tf} className={tf === timeframe ? "active" : ""}
                  onClick={() => setTimeframe(tf)}>{tf}</button>
              ))}
            </div>
            <label className="vx-conf-filter">
              Min conf {minConfidence}
              <input type="range" min="3" max="9" value={minConfidence}
                onChange={(e) => setMinConfidence(Number(e.target.value))} />
            </label>
          </div>
        </div>

        {loading && signals.length === 0 && <p className="vx-muted">Scanning markets…</p>}
        {!loading && signals.length === 0 && (
          <div className="vx-empty-state">
            No high-confluence setups right now at this filter. Markets are choppy — lower the
            confidence threshold or check back next session.
          </div>
        )}
        {active && (
          <ChartDesk signal={active} eyebrow="Engine signal · TradingView chart" height={460} />
        )}

        <div className="vx-signal-grid">
          {signals.map((s) => {
            const k = `${s.symbol}-${s.timeframe}`;
            return (
              <SignalCard key={k} s={s} selected={active === s}
                onChart={() => { setPicked(k); window.scrollTo({ top: 0, behavior: "smooth" }); }} />
            );
          })}
        </div>

        <p className="vx-fineprint">
          Signals are automated educational analysis, not financial advice or guaranteed
          outcomes. Always apply your own risk management.
        </p>
      </main>
    </div>
  );
}
