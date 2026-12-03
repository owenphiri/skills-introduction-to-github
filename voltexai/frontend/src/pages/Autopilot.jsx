// src/pages/Autopilot.jsx — VoltexAI Autopilot (coming soon): connect an MT5
// account and let the engine trade it. The track record shown here is computed
// live from closed VIP signals; nothing on this page is a projected return.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { NavBar } from "../components/NavBar";
import { Footer } from "../components/Footer";
import { proSignalsService } from "../services/hub";
import { mailingService } from "../services/mailing";
import { useAuth } from "../contexts/AuthContext";

const MIN_SAMPLE = 30;   // below this many closed trades, a win rate says little

const STEPS = [
  ["Connect MT5", "Link your MetaTrader 5 account through a broker-side bridge. Start with a demo account."],
  ["Pick a mandate", "Choose which engine signals and EAs may trade, the markets, and your risk per trade."],
  ["Engine trades", "The same signal engine and EA rules you can chart and backtest today place the orders, each with a stop and target."],
  ["You stay in control", "Daily loss limit, max open trades and a kill switch. Pause or disconnect at any time."],
];

const GUARDS = [
  "Every order carries a stop loss and a take profit, sized from your risk setting.",
  "Daily loss limit and max open positions stop new trades when reached.",
  "Demo first: a live account is only enabled after a demo period you can review.",
  "Every trade is logged and shown in your journal, wins and losses alike.",
  "One-tap kill switch closes Autopilot positions and stops new ones.",
];

export default function Autopilot() {
  const { user } = useAuth();
  const [perf, setPerf] = useState(null);
  const [email, setEmail] = useState(user?.email || "");
  const [state, setState] = useState("idle");    // idle | busy | done | error
  const [msg, setMsg] = useState("");

  useEffect(() => { proSignalsService.performance().then(setPerf).catch(() => {}); }, []);
  useEffect(() => { if (user?.email) setEmail(user.email); }, [user]);

  async function join(e) {
    e.preventDefault();
    setState("busy"); setMsg("");
    try {
      await mailingService.subscribe(email.trim(), user?.full_name || null, "autopilot-waitlist");
      setState("done");
    } catch (err) {
      setState("error");
      setMsg(err.message || "Could not join the waitlist");
    }
  }

  const sample = perf?.graded || 0;

  return (
    <div className="vx-page">
      <NavBar />
      <main className="vx-container">
        <section className="vx-ap-hero">
          <span className="vx-ap-badge">COMING SOON</span>
          <h1>VoltexAI Autopilot</h1>
          <p className="vx-muted">
            Connect your MetaTrader 5 account and let the VoltexAI engine do the hard work: scanning,
            grading, sizing and placing trades with a stop and target on every one.
          </p>
          {state === "done" ? (
            <p className="vx-banner vx-banner--success">You're on the list. We'll email you when Autopilot opens.</p>
          ) : (
            <form className="vx-ap-form" onSubmit={join}>
              <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com" aria-label="Email" />
              <button className="vx-btn-primary" disabled={state === "busy"}>
                {state === "busy" ? "Joining…" : "Join the waitlist"}
              </button>
            </form>
          )}
          {state === "error" && <p className="vx-banner vx-banner--warn">{msg}</p>}
        </section>

        <h2>How it will work</h2>
        <div className="vx-ap-steps">
          {STEPS.map(([title, text], i) => (
            <div key={title} className="vx-ap-step">
              <span className="n">{i + 1}</span>
              <b>{title}</b>
              <span className="vx-muted">{text}</span>
            </div>
          ))}
        </div>

        <h2>The track record, published live</h2>
        <p className="vx-muted">
          Computed from every closed VIP signal, wins and losses, and updated as each one closes.
          Autopilot will trade from the same engine.
        </p>
        {!perf && <p className="vx-muted">Loading results…</p>}
        {perf && (
          <>
            <div className="vx-ap-record">
              <div><b>{sample}</b><span>closed signals</span></div>
              <div><b>{sample ? `${perf.win_rate}%` : "—"}</b><span>win rate</span></div>
              <div><b>{sample ? perf.profit_factor : "—"}</b><span>profit factor</span></div>
              <div>
                <b className={!sample ? "" : perf.total_r >= 0 ? "vx-up" : "vx-down"}>
                  {sample ? `${perf.total_r >= 0 ? "+" : ""}${perf.total_r}R` : "—"}
                </b><span>net result (risk units)</span>
              </div>
              <div><b>{perf.active}</b><span>running now</span></div>
            </div>
            {sample < MIN_SAMPLE && (
              <p className="vx-banner vx-banner--warn">
                {sample === 0 ? "No signals have closed yet." : `Only ${sample} signals have closed so far.`}{" "}
                Fewer than {MIN_SAMPLE} closed trades is too small a sample to judge an edge. The record
                fills in as signals close.
              </p>
            )}
          </>
        )}
        <p className="vx-muted">
          See every signal on <Link to="/pro-signals">Signals Pro</Link>, chart it, and test the EAs yourself
          in the <Link to="/eas">EA Fleet</Link> and <Link to="/strategy-builder">Strategy Builder</Link>.
        </p>

        <h2>Safety rails</h2>
        <ul className="vx-ap-guard">
          {GUARDS.map((g) => <li key={g}>✓ {g}</li>)}
        </ul>

        <p className="vx-fineprint">
          Autopilot is not available yet; features may change before launch. Automated trading does not
          remove risk: losses can exceed expectations, and past signal results do not guarantee future
          results. Trading leveraged products carries a high risk of loss. VoltexAI provides technology
          and education, not personalised investment advice.
        </p>
      </main>
      <Footer />
    </div>
  );
}
