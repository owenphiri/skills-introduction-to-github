// src/pages/Dashboard.jsx — Voltex Command Center (advanced KPI + analytics dashboard)
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { NavBar } from "../components/NavBar";
import { Footer } from "../components/Footer";
import { arbitrageService } from "../services/arbitrage";
import { BarSeries, Sparkline } from "../components/Analytics";
import { VMarquee } from "../components/VMarquee";
import { SocialBar } from "../components/Social";
import { Discussion } from "../components/Discussion";
import { ResultsWall } from "../components/ResultsWall";
import { ResultsMarquee } from "../components/ResultsMarquee";
import { SubscriberTracker } from "../components/SubscriberTracker";
import { GlobeMap } from "../components/GlobeMap";
import { dashboardService, sessionsService } from "../services/hub";
import { signalsService } from "../services/signals";
import { ChartDesk } from "../components/ChartDesk";

export default function Dashboard() {
  const [d, setD] = useState(null);
  const [globe, setGlobe] = useState(null);
  const [top, setTop] = useState(null);      // strongest execution-ready setup

  useEffect(() => {
    const load = () => signalsService.quality({ timeframe: "H1", htf: "H4", minGrade: "A", minRr: 1.5, limit: 1 })
      .then((r) => setTop((prev) => {
        const s = r.signals?.[0];
        // keep the chart steady unless the top setup actually changed
        return s && prev && prev.symbol === s.symbol && prev.direction === s.direction ? prev : s || null;
      }))
      .catch(() => {});
    load();
    const t = setInterval(load, 60000);
    return () => clearInterval(t);
  }, []);

  useEffect(() => {
    const load = () => dashboardService.snapshot().then(setD).catch(() => {});
    load();
    const t = setInterval(load, 20000);
    const loadGlobe = () => sessionsService.status().then((s) => setGlobe(s.globe)).catch(() => {});
    loadGlobe();
    const gt = setInterval(loadGlobe, 30000);
    return () => { clearInterval(t); clearInterval(gt); };
  }, []);

  return (
    <div className="vx-page">
      <NavBar />
      <main className="vx-container">
        <div className="vx-dash-head">
          <div>
            <h1>📊 Voltex Command Center</h1>
            <p className="vx-muted">
              One live pulse of the whole platform — KPIs, market analytics and
              the community, updating in real time.
            </p>
          </div>
          <div className="vx-dash-clock">
            <span className="vx-live-badge">● LIVE</span>
            <span className="vx-clock">{d?.utc_time || "—"}</span>
          </div>
        </div>

        {!d && <p className="vx-muted">Booting the command center…</p>}
        {d && (
          <>
            <SubscriberTracker />

            {globe && <GlobeMap data={globe} />}

            {/* KPI grid */}
            <div className="vx-kpi-grid">
              {d.kpis.map((k) => (
                <div key={k.id} className="vx-kpi-card"
                     style={{ "--kpi-accent": k.accent || "var(--vx-primary)" }}>
                  <div className="vx-kpi-top">
                    <span className="vx-kpi-label">{k.label}</span>
                    {k.badge && <span className="vx-kpi-badge">{k.badge}</span>}
                  </div>
                  <div className="vx-kpi-value">{k.value}<small>{k.suffix}</small></div>
                  <div className="vx-kpi-foot">
                    {typeof k.delta === "number" && (
                      <span className={k.delta >= 0 ? "vx-up" : "vx-down"}>
                        {k.delta >= 0 ? "▲" : "▼"} {Math.abs(k.delta)}
                      </span>
                    )}
                    <span className="vx-kpi-sub">{k.sub}</span>
                    {k.spark && <Sparkline data={k.spark} color={k.accent} />}
                  </div>
                </div>
              ))}
            </div>

            {top ? (
              <ChartDesk signal={top} height={440}
                eyebrow="Top setup right now · engine-graded · TradingView chart" />
            ) : (
              <p className="vx-muted">No A-grade setup clears the filter right now. <Link to="/scanner">Open the scanner →</Link></p>
            )}

            {/* Analytics + dual vertical marquee */}
            <div className="vx-dash-body">
              <div className="vx-analytics-col">
                <div className="vx-panel">
                  <h3>Bullish bias by asset class</h3>
                  <BarSeries series={d.analytics.by_class} color="var(--vx-success)" />
                </div>
                <div className="vx-panel">
                  <h3>Session progress</h3>
                  <BarSeries series={d.analytics.sessions} color="var(--vx-primary)" />
                </div>
                <div className="vx-highlight-row">
                  {d.highlights.map((h) => (
                    <div key={h.label} className="vx-highlight">
                      <b>{h.value}</b><span>{h.label}</span>
                    </div>
                  ))}
                </div>
                <ArbPulse />
              </div>

              <div className="vx-marquee-col">
                <VMarquee title="⚡ Live movers" dir="down" items={d.marquee.movers}
                  render={(m) => (
                    <span className={m.kind === "up" ? "vx-up" : "vx-down"}>{m.text}</span>
                  )} />
                <VMarquee title="🏆 Community wins" dir="up" items={d.marquee.wins}
                  render={(w) => (
                    <div className="vx-win-item">
                      <b>{w.who}</b><span>{w.text}</span>
                    </div>
                  )} />
              </div>
            </div>

            <div className="vx-dash-social">
              <span className="vx-muted">Join the movement — trade with the team:</span>
              <SocialBar />
            </div>

            <ResultsMarquee />

            <ResultsWall />

            <section className="vx-panel vx-dash-discuss">
              <span className="vx-eyebrow">Share &amp; discuss</span>
              <Discussion title="VoltexAI — Africa's AI trading terminal" />
            </section>
          </>
        )}
      </main>
      <Footer />
    </div>
  );
}

// Live arbitrage pulse — cross-venue net-edge count + top spreads (honest: usually
// nothing clears retail fees). Links through to the full scanner.
function ArbPulse() {
  const [sc, setSc] = useState(null);

  useEffect(() => {
    const load = () => arbitrageService.scan({ minNetBps: 0 }).then(setSc).catch(() => {});
    load();
    const t = setInterval(load, 20000);
    return () => clearInterval(t);
  }, []);

  const opps = sc?.opportunities || [];
  const top = opps.slice(0, 4);
  const actionable = sc?.actionable_count ?? 0;

  return (
    <div className="vx-panel vx-arb-pulse">
      <div className="vx-arb-pulse-head">
        <h3>🔀 Arbitrage radar</h3>
        <span className={`vx-arb-pulse-count ${actionable ? "hot" : ""}`}>
          {actionable} net-positive
        </span>
      </div>
      {sc ? (
        <>
          <div className="vx-arb-pulse-rows">
            {top.map((o) => (
              <div key={o.symbol} className="vx-arb-pulse-row">
                <b>{o.symbol}</b>
                <span className="vx-muted">{o.buy_venue}→{o.sell_venue}</span>
                <span className={`vx-mono ${o.net_bps >= 0 ? "vx-up" : "vx-down"}`}>
                  {o.net_bps >= 0 ? "+" : ""}{o.net_bps} bps net
                </span>
              </div>
            ))}
          </div>
          <p className="vx-arb-pulse-note">
            {actionable
              ? "A net edge is showing — rare and small. Verify before acting."
              : "No net edge right now — fees & slippage swallow the spread. That's normal."}
          </p>
        </>
      ) : (
        <p className="vx-muted">Scanning venues…</p>
      )}
      <Link to="/scanner?mode=arb" className="vx-btn-secondary vx-btn-sm">Open arbitrage scanner →</Link>
    </div>
  );
}
