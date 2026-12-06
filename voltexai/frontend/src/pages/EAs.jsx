// src/pages/EAs.jsx — Voltex EA Fleet (trading robots), advanced first
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { strategiesService, fleetService } from "../services/strategies";
import { NavBar } from "../components/NavBar";
import { useI18n } from "../i18n";
import { Footer } from "../components/Footer";
import { easService } from "../services/hub";
import { Reveal } from "../components/Reveal";

function statusClass(s) {
  return s === "Live" ? "live" : s === "Beta" ? "beta" : "soon";
}

function EaBacktest({ ea }) {
  const [r, setR] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  if (!ea.backtestable) return null;
  const load = () => {
    setBusy(true); setErr("");
    strategiesService.presetBacktest(ea.id).then(setR).catch((e) => setErr(e.message)).finally(() => setBusy(false));
  };
  if (!r) {
    return (
      <div className="vx-ea-bt">
        <button className="vx-btn-ghost vx-btn-sm" disabled={busy} onClick={load}>
          {busy ? "Backtesting…" : `▶ Backtest on ${ea.default_symbol} ${ea.default_timeframe}`}
        </button>
        {err && <small className="vx-text-danger">{err}</small>}
      </div>
    );
  }
  const m = r.metrics, oos = r.out_of_sample;
  return (
    <div className="vx-ea-bt">
      <div className="vx-ea-bt-grid">
        <span>Trades<b>{m.trades}</b></span>
        <span>Win rate<b>{m.win_rate}%</b></span>
        <span>Expectancy<b>{m.expectancy_r}R</b></span>
        <span>Max DD<b>{m.max_drawdown_pct}%</b></span>
        <span>Out-of-sample<b>{oos.expectancy_r}R</b></span>
      </div>
      <small className={r.simulated_data ? "vx-cp-warn" : "vx-muted"}>
        {r.simulated_data ? "Simulated feed — not evidence of real performance." : `Real data · ${r.data_source}`}
      </small>
    </div>
  );
}

function DeployButton({ ea, onDeployed }) {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const [risk, setRisk] = useState(1);
  const [msg, setMsg] = useState("");
  if (!ea.backtestable) return null;
  if (!user) return <Link to="/login" className="vx-btn-ghost vx-btn-sm">Log in to deploy</Link>;
  if (!open) return <button className="vx-btn-ghost vx-btn-sm" onClick={() => setOpen(true)}>🚀 Deploy</button>;
  const go = () => fleetService.deploy({ ea_id: ea.id, risk_pct: risk })
    .then((d) => { setMsg(`Deployed #${d.id} on ${d.symbol} ${d.timeframe}.`); setOpen(false); onDeployed(); })
    .catch((e) => setMsg(e.status === 402 ? "Deploying EAs needs the Pro plan." : e.message));
  return (
    <div className="vx-ea-deploy">
      <label>Risk per trade
        <select value={risk} onChange={(e) => setRisk(Number(e.target.value))}>
          {[0.25, 0.5, 1, 1.5, 2].map((v) => <option key={v} value={v}>{v}%</option>)}
        </select>
      </label>
      <button className="vx-btn-primary vx-btn-sm" onClick={go}>Deploy to paper fleet</button>
      {msg && <small>{msg}</small>}
    </div>
  );
}

// Daily review: numbers and risk flags from the engine, explained by Claude.
function FleetReview() {
  const [r, setR] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const load = () => {
    setBusy(true); setErr("");
    fleetService.review().then(setR).catch((e) => setErr(e.message)).finally(() => setBusy(false));
  };
  return (
    <div className="vx-fleet-review">
      <div className="vx-fleet-review-head">
        <h3>📋 Daily review</h3>
        <button className="vx-btn-ghost vx-btn-sm" disabled={busy} onClick={load}>
          {busy ? "Writing…" : r ? "Refresh" : "Review the last 24 hours"}
        </button>
      </div>
      {err && <p className="vx-text-danger">{err}</p>}
      {r && (
        <>
          <div className="vx-fleet-review-stats">
            <span><b>{r.facts.totals.trades}</b> trades</span>
            <span><b>{r.facts.totals.wins}</b> wins</span>
            <span className={r.facts.totals.net_r >= 0 ? "vx-text-success" : "vx-text-danger"}>
              <b>{r.facts.totals.net_r > 0 ? "+" : ""}{r.facts.totals.net_r}R</b> net</span>
            <span>{r.facts.prices}</span>
          </div>
          {r.facts.risk_flags.length > 0 && (
            <ul className="vx-fleet-flags">{r.facts.risk_flags.map((f) => <li key={f}>⚠ {f}</li>)}</ul>
          )}
          {r.report.split("\n\n").map((p, i) => <p key={i}>{p}</p>)}
          <small className="vx-muted">
            {r.ai ? "Written by Claude from your fleet records; the numbers above come from the engine."
              : r.note ? `Plain summary: ${r.note}` : "Plain summary (AI writer not configured)."}
          </small>
        </>
      )}
    </div>
  );
}

function MyFleet({ reloadKey }) {
  const { user } = useAuth();
  const [f, setF] = useState(null);
  const [busy, setBusy] = useState("");
  const [note, setNote] = useState("");
  const load = useCallback(() => { fleetService.mine().then(setF).catch(() => {}); }, []);
  useEffect(() => { if (user) load(); }, [user, load, reloadKey]);
  if (!user || !f || (!f.deployments.length && !f.trades.length)) return null;
  const act = (kind, id) => {
    setBusy(`${kind}${id ?? ""}`); setNote("");
    const call = kind === "run" ? fleetService.run() : fleetService[kind](id);
    call.then((r) => {
      if (kind === "run") setNote(`Ran ${r.ran} deployment(s).`);
      load();
    }).catch((e) => setNote(e.message)).finally(() => setBusy(""));
  };
  return (
    <section className="vx-panel vx-fleet">
      <div className="vx-fleet-head">
        <h2>🛰 My fleet</h2>
        <span className={`vx-cp-mode ${f.is_live ? "live" : ""}`}>{f.is_live ? "LIVE BROKER" : f.broker.toUpperCase()}</span>
        {f.is_live && !f.allow_live && <small className="vx-cp-warn">Live broker connected — the fleet will not trade it.</small>}
        <button className="vx-btn-primary vx-btn-sm" disabled={!!busy} onClick={() => act("run")}>
          {busy === "run" ? "Running…" : "Run fleet now"}
        </button>
      </div>
      {note && <p className="vx-muted">{note}</p>}
      <div className="vx-fleet-table">
        <table>
          <thead><tr><th>EA</th><th>Market</th><th>Status</th><th>Position</th><th>Trades</th><th>P&amp;L</th><th>Last run</th><th /></tr></thead>
          <tbody>{f.deployments.map((d) => (
            <tr key={d.id}>
              <td><b>{d.name}</b></td>
              <td>{d.symbol} · {d.timeframe}</td>
              <td className={`st-${d.status}`}>{d.status}</td>
              <td>{d.position ? `${d.position.side} ${d.position.units} @ ${d.position.entry} (SL ${d.position.stop} · TP ${d.position.target})` : "flat"}</td>
              <td>{d.trades}{d.win_rate !== null ? ` · ${d.win_rate}%` : ""}</td>
              <td className={d.realized_pnl >= 0 ? "vx-text-success" : "vx-text-danger"}>{d.realized_pnl.toFixed(2)}</td>
              <td title={d.last_message || ""}>{d.last_run_at ? new Date(`${d.last_run_at}Z`).toLocaleTimeString() : "—"}<small>{d.last_message}</small></td>
              <td className="vx-fleet-actions">
                {d.status === "active"
                  ? <button className="vx-btn-ghost vx-btn-sm" onClick={() => act("pause", d.id)}>Pause</button>
                  : <button className="vx-btn-ghost vx-btn-sm" onClick={() => act("resume", d.id)}>Resume</button>}
                <button className="vx-btn-ghost vx-btn-sm" onClick={() => act("stop", d.id)}>Stop</button>
              </td>
            </tr>
          ))}</tbody>
        </table>
      </div>
      {f.trades.length > 0 && (
        <details><summary>Recent fleet trades ({f.trades.length})</summary>
          <table className="vx-bt-split"><thead><tr><th>Market</th><th>Side</th><th>Entry</th><th>Exit</th><th>R</th><th>P&amp;L</th><th>Exit</th></tr></thead>
            <tbody>{f.trades.map((t) => (
              <tr key={t.id}><td>{t.symbol}</td><td>{t.side}</td><td>{t.entry}</td><td>{t.exit}</td><td>{t.r}</td><td>{t.pnl}</td><td>{t.reason}</td></tr>
            ))}</tbody></table>
        </details>
      )}
      <FleetReview />
      <p className="vx-fineprint">The fleet acts on closed bars. Keep it running with the scheduled job
        (scripts/run_fleet.py) or press “Run fleet now”.</p>
    </section>
  );
}

export default function EAs() {
  const { t } = useI18n();
  const [d, setD] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);
  useEffect(() => { easService.fleet().then(setD).catch(() => {}); }, []);

  return (
    <div className="vx-page">
      <NavBar />
      <main className="vx-container">
        <div className="vx-page-head">
          <span className="vx-eyebrow">Voltex EA Fleet · Trading Robots</span>
          <h1>🤖 The EA Fleet</h1>
          <p className="vx-muted">{t("pg.eas.sub")}</p>
        </div>

        <div className="vx-ea-lab">
          <span>🧪 Every EA here is a real, testable strategy. Backtest it, tune it, or build your own.</span>
          <Link to="/strategy-builder" className="vx-btn-primary vx-btn-sm">Open the Strategy Builder</Link>
        </div>

        <MyFleet reloadKey={reloadKey} />

        {d && (
          <div className="vx-slogan-band">
            <div className="vx-slogan-track">
              {[...d.slogans, ...d.slogans].map((s, i) => (
                <span key={i} className="vx-slogan">{s}<em>⚡</em></span>
              ))}
            </div>
          </div>
        )}

        {d && (
          <>
            <div className="vx-ea-grid">
              {d.eas.map((ea, i) => (
                <Reveal key={ea.id} delay={i * 50}>
                  <div className="vx-ea-card vx-hover-lift" style={{ "--ea-accent": ea.accent }}>
                    <div className="vx-ea-top">
                      <span className="vx-ea-tier">{ea.tier}</span>
                      <span className={`vx-ea-status ${statusClass(ea.status)}`}>{ea.status}</span>
                    </div>
                    <h3>{ea.name}{ea.self_optimizing && <span className="vx-ea-rl" title="Re-tuned by walk-forward optimisation">🧠 Self-tuning</span>}</h3>
                    <p className="vx-ea-tagline">{ea.tagline}</p>
                    <p className="vx-muted">{ea.desc}</p>
                    <div className="vx-ea-meta">
                      <span>📈 {ea.markets.join(" · ")}</span>
                      <span>⏱ {ea.timeframe}</span>
                    </div>
                    <div className="vx-ea-highlights">
                      {ea.highlights.map((h) => <span key={h} className="vx-chip">{h}</span>)}
                    </div>
                    {ea.engine && <p className="vx-ea-engine"><b>How it trades:</b> {ea.engine}</p>}
                    <EaBacktest ea={ea} />
                    <div className="vx-ea-actions">
                      <Link to={`/strategy-builder?ea=${ea.id}`} className="vx-btn-primary vx-btn-sm">Backtest &amp; customise</Link>
                      <DeployButton ea={ea} onDeployed={() => setReloadKey((k) => k + 1)} />
                    </div>
                  </div>
                </Reveal>
              ))}
            </div>

            <h2 className="vx-section-title">🧩 Advanced indicators inside every EA</h2>
            <div className="vx-ind-grid">
              {d.indicators.map((ind) => (
                <div key={ind} className="vx-ind-chip">✓ {ind}</div>
              ))}
            </div>
          </>
        )}
        <p className="vx-fineprint">
          Automated trading carries a high risk of loss. Backtests are hypothetical, computed
          with hindsight, and not a guarantee of future results. Deployed EAs trade paper or
          practice accounts unless the operator enables live trading. Educational technology, not advice.
        </p>
      </main>
      <Footer />
    </div>
  );
}
