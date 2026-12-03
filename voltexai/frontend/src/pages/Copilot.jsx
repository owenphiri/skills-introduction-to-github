// src/pages/Copilot.jsx — VoltexAI AI Copilot: Claude with live trading tools,
// TradingView charting, and one-click (human-confirmed) trade proposals.
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { NavBar } from "../components/NavBar";
import { TradingViewChart } from "../components/TradingViewChart";
import { LevelsChart } from "../components/LevelsChart";
import { Markdown } from "../components/Markdown";
import { copilotService } from "../services/copilot";
import { STUDY_PRESETS, TIMEFRAMES } from "../lib/tradingview";

const SYMBOLS = ["EURUSD", "GBPUSD", "USDJPY", "XAUUSD", "XAGUSD", "WTIUSD",
  "US30", "NAS100", "SPX500", "GER40", "BTCUSD", "ETHUSD", "USDZAR"];

const QUICK_PROMPTS = [
  "Top-down EURUSD for today — trade or wait?",
  "Scan for A-grade setups on H1",
  "Gold: liquidity map and where price is likely to run",
  "Any high-impact news in the next 48 hours I should avoid?",
  "Size a GBPUSD long risking 1% with a 25-pip stop",
  "What chart patterns line up across timeframes on NAS100?",
];

const TOOL_LABELS = {
  get_market_snapshot: "Live quotes", get_price_history: "Price history",
  technical_signal: "Quant signal", top_down_analysis: "Top-down",
  chart_pattern: "Chart pattern", pattern_confluence: "Pattern confluence",
  liquidity_assessment: "ICT liquidity", scan_setups: "Setup scan",
  market_sentiment: "Sentiment", economic_calendar: "News calendar",
  get_account: "Account", get_open_positions: "Positions",
  calculate_position_size: "Position size", show_on_chart: "Chart",
  propose_trade: "Trade proposal",
};

// ---------- session / killzone clock ----------
const SESSIONS = [
  { name: "Asia", start: 0, end: 8 },
  { name: "London", start: 7, end: 16 },
  { name: "New York", start: 12, end: 21 },
];
const KILLZONES = [
  { name: "London open killzone", start: 7, end: 10 },
  { name: "New York open killzone", start: 12, end: 15 },
];

function useUtcNow() {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => { const t = setInterval(() => setNow(new Date()), 30000); return () => clearInterval(t); }, []);
  return now;
}

function SessionClock() {
  const now = useUtcNow();
  const h = now.getUTCHours() + now.getUTCMinutes() / 60;
  const open = SESSIONS.filter((s) => h >= s.start && h < s.end).map((s) => s.name);
  const kz = KILLZONES.find((k) => h >= k.start && h < k.end);
  const next = KILLZONES.map((k) => ({ ...k, wait: ((k.start - h) + 24) % 24 }))
    .sort((a, b) => a.wait - b.wait)[0];
  const fmt = (x) => `${Math.floor(x)}h ${Math.round((x % 1) * 60)}m`;
  return (
    <div className="vx-cp-clock">
      <span>🕒 {now.toISOString().slice(11, 16)} UTC</span>
      <span>{open.length ? `${open.join(" + ")} open` : "Between sessions"}</span>
      {kz ? <span className="vx-cp-kz on">🔥 {kz.name}</span>
        : <span className="vx-cp-kz">Next: {next.name} in {fmt(next.wait)}</span>}
    </div>
  );
}

// ---------- proposal card ----------
function useCountdown(iso) {
  const [left, setLeft] = useState(0);
  useEffect(() => {
    if (!iso) return undefined;
    const end = new Date(`${iso}Z`.replace("ZZ", "Z")).getTime();
    const tick = () => setLeft(Math.max(0, Math.round((end - Date.now()) / 1000)));
    tick();
    const t = setInterval(tick, 1000);
    return () => clearInterval(t);
  }, [iso]);
  return left;
}

function ProposalCard({ proposal, onUpdate }) {
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState("");
  const left = useCountdown(proposal.status === "pending" ? proposal.expires_at : null);
  const pending = proposal.status === "pending" && left > 0;
  const buy = proposal.side === "buy";

  async function act(kind) {
    setBusy(kind); setMsg("");
    try {
      const r = kind === "confirm"
        ? await copilotService.confirm(proposal.id)
        : await copilotService.reject(proposal.id);
      onUpdate(r.proposal);
      if (r.protection) setMsg(r.protection);
    } catch (e) {
      setMsg(e.message || "Request failed");
      copilotService.proposals().then((r) => {
        const fresh = r.proposals.find((p) => p.id === proposal.id);
        if (fresh) onUpdate(fresh);
      }).catch(() => {});
    } finally { setBusy(""); }
  }

  return (
    <div className={`vx-cp-proposal ${buy ? "buy" : "sell"} st-${proposal.status}`}>
      <div className="vx-cp-proposal-head">
        <b>{buy ? "▲ BUY" : "▼ SELL"} {proposal.symbol}</b>
        <span className="vx-muted">{proposal.order_type} · {proposal.timeframe}{proposal.grade ? ` · ${proposal.grade}` : ""}</span>
        <span className={`vx-cp-mode ${proposal.is_live ? "live" : ""}`}>
          {proposal.is_live ? "LIVE MONEY" : (proposal.broker || "paper").toUpperCase()}
        </span>
      </div>
      <div className="vx-cp-proposal-grid">
        <div><span>Size</span><b>{proposal.qty.toLocaleString()} units</b></div>
        <div><span>Entry</span><b>{proposal.entry}</b></div>
        <div><span>Stop</span><b className="vx-text-danger">{proposal.stop_loss}</b></div>
        <div><span>Target</span><b className="vx-text-success">{proposal.take_profit}</b></div>
        <div><span>Risk</span><b>${proposal.risk_amount} ({proposal.risk_percent}%)</b></div>
        <div><span>R:R</span><b>{proposal.reward_risk ?? "—"}</b></div>
      </div>
      <ul className="vx-cp-checklist">
        {proposal.checklist.map((c) => (
          <li key={c.check} className={c.ok ? "ok" : "warn"} title={c.detail}>
            {c.ok ? "✓" : "!"} {c.check}<small>{c.detail}</small>
          </li>
        ))}
      </ul>
      <p className="vx-cp-rationale">{proposal.rationale}</p>
      {proposal.data_source === "synthetic" && (
        <p className="vx-cp-warn">Built from the simulated feed — practice only.</p>
      )}
      {pending ? (
        <div className="vx-cp-proposal-actions">
          <button className="vx-btn-primary" disabled={!!busy} onClick={() => act("confirm")}>
            {busy === "confirm" ? "Sending…" : "Confirm & place order"}
          </button>
          <button className="vx-btn-ghost" disabled={!!busy} onClick={() => act("reject")}>Reject</button>
          <span className="vx-muted">expires in {Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}</span>
        </div>
      ) : (
        <div className="vx-cp-proposal-status">
          {proposal.status === "pending" ? "expired" : proposal.status}
          {proposal.order_ref ? ` · order ${proposal.order_ref}` : ""}
          {proposal.error ? ` · ${proposal.error}` : ""}
        </div>
      )}
      {msg && <p className="vx-cp-note">{msg}</p>}
    </div>
  );
}

// ---------- assistant message ----------
function AssistantTurn({ turn, onProposal }) {
  return (
    <div className="vx-cp-msg assistant">
      {turn.thinking && (
        <details className="vx-cp-thinking">
          <summary>Reasoning summary</summary>
          <p>{turn.thinking}</p>
        </details>
      )}
      {turn.tools.length > 0 && (
        <div className="vx-cp-tools">
          {turn.tools.map((t) => (
            <span key={t.id} className={`vx-cp-tool ${t.state}`} title={t.summary || ""}>
              {t.state === "running" ? "⏳" : t.state === "ok" ? "✓" : "⚠"} {TOOL_LABELS[t.name] || t.name}
              {t.summary && <small>{t.summary}</small>}
            </span>
          ))}
        </div>
      )}
      {turn.text ? <Markdown text={turn.text} /> : (!turn.done && <p className="vx-muted">Thinking…</p>)}
      {turn.proposals.map((p) => <ProposalCard key={p.id} proposal={p} onUpdate={onProposal} />)}
      {turn.error && <p className="vx-cp-error">{turn.error}</p>}
      {turn.done && turn.meta && (
        <div className="vx-cp-meta">
          {turn.meta.data_sources?.length > 0 && <span>data: {turn.meta.data_sources.join(", ")}</span>}
          <span>{turn.meta.model}</span>
        </div>
      )}
    </div>
  );
}

const newTurn = () => ({ text: "", thinking: "", tools: [], proposals: [], error: "", done: false, meta: null });

export default function Copilot() {
  const [params, setParams] = useSearchParams();
  const [status, setStatus] = useState(null);
  const [symbol, setSymbol] = useState((params.get("symbol") || "EURUSD").toUpperCase());
  const [timeframe, setTimeframe] = useState(
    TIMEFRAMES.includes((params.get("tf") || "").toUpperCase()) ? params.get("tf").toUpperCase() : "H1");
  const autoSent = useRef(null);
  const [view, setView] = useState("tradingview");
  const [preset, setPreset] = useState("trend");
  const [levels, setLevels] = useState([]);
  const [turns, setTurns] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [conversationId, setConversationId] = useState(null);
  const [openProposals, setOpenProposals] = useState([]);
  const bottom = useRef(null);

  useEffect(() => {
    copilotService.status().then(setStatus).catch(() => {});
    copilotService.proposals("pending").then((r) => setOpenProposals(r.proposals)).catch(() => {});
  }, []);
  useEffect(() => { bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [turns]);

  // links from the command bar: ?symbol=&tf= point the chart, ?q= is asked once
  useEffect(() => {
    const sym = params.get("symbol");
    const tf = (params.get("tf") || "").toUpperCase();
    if (sym) setSymbol(sym.toUpperCase());
    if (TIMEFRAMES.includes(tf)) setTimeframe(tf);
    const q = params.get("q");
    if (!q) { autoSent.current = null; return; }
    if (autoSent.current === q) return;
    autoSent.current = q;
    setParams((p) => { p.delete("q"); return p; }, { replace: true });
    send(q);
  }, [params]); // eslint-disable-line react-hooks/exhaustive-deps

  const updateLast = (fn) => setTurns((ts) => {
    const copy = [...ts];
    const last = { ...copy[copy.length - 1] };
    copy[copy.length - 1] = fn(last) || last;
    return copy;
  });

  const updateProposal = (p) => {
    setTurns((ts) => ts.map((t) => (t.role === "assistant"
      ? { ...t, proposals: t.proposals.map((x) => (x.id === p.id ? p : x)) } : t)));
    setOpenProposals((ps) => ps.map((x) => (x.id === p.id ? p : x)).filter((x) => x.status === "pending"));
    copilotService.status().then(setStatus).catch(() => {});
  };

  function onEvent(ev) {
    switch (ev.type) {
      case "delta":
        updateLast((t) => { t.text += ev.text; });
        break;
      case "thinking":
        updateLast((t) => { t.thinking += ev.text; });
        break;
      case "tool_start":
        updateLast((t) => { t.tools = [...t.tools, { id: ev.id, name: ev.name, state: "running" }]; });
        break;
      case "tool_result":
        updateLast((t) => {
          t.tools = t.tools.map((x) => (x.id === ev.id
            ? { ...x, state: ev.ok ? "ok" : "err", summary: ev.summary } : x));
        });
        break;
      case "chart":
        setSymbol(ev.symbol);
        if (TIMEFRAMES.includes(ev.timeframe)) setTimeframe(ev.timeframe);
        setLevels(ev.levels || []);
        if ((ev.levels || []).length) setView("split");
        break;
      case "proposal":
        updateLast((t) => { t.proposals = [...t.proposals, ev.proposal]; });
        setLevels([
          { price: ev.proposal.entry, label: "Entry", kind: "entry" },
          { price: ev.proposal.stop_loss, label: "Stop", kind: "sl" },
          { price: ev.proposal.take_profit, label: "Target", kind: "tp" },
        ]);
        setSymbol(ev.proposal.symbol);
        break;
      case "error":
        updateLast((t) => { t.error = ev.message; });
        break;
      case "done":
        updateLast((t) => { t.done = true; t.meta = ev; });
        break;
      default:
    }
  }

  async function send(text) {
    const message = (text ?? input).trim();
    if (!message || busy) return;
    setInput("");
    setBusy(true);
    setTurns((ts) => [...ts, { role: "user", text: message }, { role: "assistant", ...newTurn() }]);
    try {
      const id = await copilotService.stream({ message, conversationId }, onEvent);
      if (id) setConversationId(id);
    } catch (e) {
      updateLast((t) => { t.error = e.message || "Connection lost"; });
    } finally {
      updateLast((t) => { t.done = true; });
      setBusy(false);
      copilotService.status().then(setStatus).catch(() => {});
    }
  }

  const modeClass = status?.account_mode === "live" ? "live" : status?.account_mode === "practice" ? "practice" : "paper";
  const markers = useMemo(() => [], []);

  return (
    <div className="vx-page">
      <NavBar />
      <main className="vx-copilot">
        <header className="vx-cp-head">
          <div>
            <span className="vx-eyebrow">Claude-powered</span>
            <h1>⚡ VoltexAI Copilot</h1>
            <p className="vx-muted">
              Asks the VoltexAI engines, reads the chart with you, and prepares trades you
              confirm. It never places an order on its own.
            </p>
          </div>
          {status && (
            <div className="vx-cp-badges">
              <span className={`vx-cp-mode ${modeClass}`}>{status.account_mode.toUpperCase()} · {status.broker}</span>
              <span className={`vx-src-badge ${status.live_market_data ? "live" : "sim"}`}>
                {status.live_market_data ? "Live market data" : "Simulated market data"}
              </span>
              <span className="vx-cp-badge">{status.model} · {status.effort}</span>
              {status.quota && <span className="vx-cp-badge">{status.quota.remaining}/{status.quota.limit} AI calls left</span>}
            </div>
          )}
        </header>

        {status && !status.ai_configured && (
          <div className="vx-banner vx-banner--warn">
            The Copilot needs an Anthropic API key on the server (ANTHROPIC_API_KEY). Charts
            below still work.
          </div>
        )}

        <div className="vx-cp-grid">
          <section className="vx-cp-chart vx-panel">
            <div className="vx-cp-toolbar">
              <select value={symbol} onChange={(e) => { setSymbol(e.target.value); setLevels([]); }}>
                {[...new Set([symbol, ...SYMBOLS])].map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
              <div className="vx-cp-seg">
                {TIMEFRAMES.map((tf) => (
                  <button key={tf} className={tf === timeframe ? "active" : ""} onClick={() => setTimeframe(tf)}>{tf}</button>
                ))}
              </div>
              <div className="vx-cp-seg">
                {[["tradingview", "TradingView"], ["levels", "VoltexAI levels"], ["split", "Split"]].map(([v, l]) => (
                  <button key={v} className={v === view ? "active" : ""} onClick={() => setView(v)}>{l}</button>
                ))}
              </div>
            </div>
            {view !== "levels" && (
              <div className="vx-cp-seg vx-cp-presets">
                {Object.entries(STUDY_PRESETS).map(([k, p]) => (
                  <button key={k} className={k === preset ? "active" : ""} onClick={() => setPreset(k)}>{p.label}</button>
                ))}
              </div>
            )}
            {view !== "levels" && (
              <TradingViewChart symbol={symbol} timeframe={timeframe} preset={preset}
                height={view === "split" ? 340 : 560} />
            )}
            {view !== "tradingview" && (
              <LevelsChart symbol={symbol} timeframe={timeframe} levels={levels}
                markers={markers} height={view === "split" ? 300 : 560} />
            )}
            {levels.length > 0 && (
              <div className="vx-cp-levels">
                {levels.map((l, i) => (
                  <span key={i} className={`k-${l.kind}`}>{l.label}: <b>{l.price}</b></span>
                ))}
                <button className="vx-btn-ghost vx-btn-sm" onClick={() => setLevels([])}>Clear</button>
              </div>
            )}
            <SessionClock />
          </section>

          <section className="vx-cp-chat vx-panel">
            {openProposals.length > 0 && turns.length === 0 && (
              <div className="vx-cp-open">
                <h3>Waiting for your decision</h3>
                {openProposals.map((p) => <ProposalCard key={p.id} proposal={p} onUpdate={updateProposal} />)}
              </div>
            )}
            <div className="vx-cp-thread">
              {turns.length === 0 && (
                <div className="vx-cp-empty">
                  <p>Ask about any market. The Copilot runs the analysis tools, draws the
                    levels on your chart and, if you want, prepares a sized trade for you to confirm.</p>
                  <div className="vx-cp-quick">
                    {QUICK_PROMPTS.map((q) => <button key={q} onClick={() => send(q)}>{q}</button>)}
                  </div>
                </div>
              )}
              {turns.map((t, i) => (t.role === "user"
                ? <div key={i} className="vx-cp-msg user">{t.text}</div>
                : <AssistantTurn key={i} turn={t} onProposal={updateProposal} />))}
              <div ref={bottom} />
            </div>
            <form className="vx-cp-input" onSubmit={(e) => { e.preventDefault(); send(); }}>
              <textarea rows={2} value={input} disabled={busy}
                placeholder={`e.g. "Top-down ${symbol} — should I buy?"`}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }} />
              <button className="vx-btn-primary" disabled={busy || !input.trim()}>{busy ? "…" : "Ask"}</button>
            </form>
            <p className="vx-cp-disclaimer">
              Technology and education, not investment advice. Trading leveraged products can
              lose money quickly. Every order needs your confirmation. <Link to="/risk-disclosure">Risk disclosure</Link>
            </p>
          </section>
        </div>
      </main>
    </div>
  );
}
