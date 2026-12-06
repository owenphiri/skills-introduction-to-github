// src/pages/Desk.jsx — the Trading Desk: watchlist, live chart, the engine's
// signal, a risk-sized order ticket, open positions and the news clock on one
// screen, so a trader can go from idea to managed trade without leaving it.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { NavBar } from "../components/NavBar";
import { ChartDesk } from "../components/ChartDesk";
import { useAuth } from "../contexts/AuthContext";
import { marketsService } from "../services/markets";
import { signalsService } from "../services/signals";
import { tradeService } from "../services/trade";
import { newsService } from "../services/hub";
import { copilotUrl, normalizeSignal } from "../lib/signals";

const WATCH_KEY = "vx_desk_watch";
const DEFAULT_WATCH = ["XAUUSD", "EURUSD", "GBPUSD", "USDJPY", "BTCUSD", "ETHUSD", "NAS100", "US30"];
const TFS = ["M5", "M15", "H1", "H4", "D1"];

function readWatch() {
  try {
    const w = JSON.parse(localStorage.getItem(WATCH_KEY) || "null");
    return Array.isArray(w) && w.length ? w.slice(0, 20) : DEFAULT_WATCH;
  } catch { return DEFAULT_WATCH; }
}
function saveWatch(w) {
  try { localStorage.setItem(WATCH_KEY, JSON.stringify(w)); } catch { /* convenience only */ }
}

const fmt = (n, dp = 2) => (n === null || n === undefined || Number.isNaN(Number(n)) ? "—"
  : Number(n).toLocaleString(undefined, { maximumFractionDigits: dp }));

// ---------------------------------------------------------------- watchlist
function Watchlist({ symbols, quotes, selected, onSelect, onAdd, onRemove }) {
  const [add, setAdd] = useState("");
  return (
    <aside className="vx-dk-watch" aria-label="Watchlist">
      <div className="vx-dk-title">Watchlist <span className="vx-live-dot-sm" aria-hidden="true" /></div>
      <ul>
        {symbols.map((s) => {
          const q = quotes[s];
          return (
            <li key={s} className={s === selected ? "sel" : ""}>
              <button className="vx-dk-wrow" onClick={() => onSelect(s)}>
                <b>{s}</b>
                <span className="vx-mono">{q ? fmt(q.price, 5) : "…"}</span>
                <small className={q && q.change_pct >= 0 ? "vx-up" : "vx-down"}>
                  {q ? `${q.change_pct >= 0 ? "+" : ""}${Number(q.change_pct).toFixed(2)}%` : ""}
                </small>
                {q && <i className={`vx-dk-src ${q.source === "synthetic" ? "sim" : "live"}`}
                  title={q.source === "synthetic" ? "Simulated price" : `Live · ${q.source}`} />}
              </button>
              <button className="vx-dk-x" aria-label={`Remove ${s}`} onClick={() => onRemove(s)}>×</button>
            </li>
          );
        })}
      </ul>
      <form onSubmit={(e) => { e.preventDefault(); if (add.trim()) { onAdd(add.trim().toUpperCase()); setAdd(""); } }}>
        <input value={add} onChange={(e) => setAdd(e.target.value)} placeholder="Add symbol" aria-label="Add symbol" />
      </form>
    </aside>
  );
}

// ---------------------------------------------------------------- signal card
function SignalBox({ sig, loading, onLoad }) {
  if (loading && !sig) return <div className="vx-dk-sig vx-muted">Reading the market…</div>;
  if (!sig) return null;
  const n = normalizeSignal(sig);
  const trade = n?.side && sig.entry;
  return (
    <div className="vx-dk-sig">
      <div className="vx-dk-title">Engine signal · {sig.timeframe}</div>
      {trade ? (
        <>
          <div className="vx-dk-sig-head">
            <span className={`vx-pill vx-pill--${n.side === "buy" ? "long" : "short"}`}>{n.side === "buy" ? "LONG" : "SHORT"}</span>
            {sig.grade && <span className="vx-chip">Grade {sig.grade}</span>}
            {sig.confidence !== undefined && <span className="vx-muted">{sig.confidence}/10</span>}
          </div>
          <div className="vx-dk-levels">
            <span>Entry <b>{sig.entry}</b></span>
            <span>Stop <b className="vx-down">{sig.stop_loss}</b></span>
            <span>TP1 <b className="vx-up">{sig.tp1}</b></span>
            <span>TP2 <b className="vx-up">{sig.tp2}</b></span>
          </div>
          <button className="vx-btn-primary vx-btn-sm" onClick={() => onLoad(n)}>Load into ticket ↓</button>
        </>
      ) : (
        <p className="vx-muted">No setup on this timeframe right now. The engine waits for confluence.</p>
      )}
      <small className={`vx-src-badge ${String(sig.data_source).includes("synthetic") ? "sim" : "live"}`}>
        {String(sig.data_source).includes("synthetic") ? "Simulated feed" : `Live data · ${sig.data_source}`}
      </small>
    </div>
  );
}

// ---------------------------------------------------------------- order ticket
function Ticket({ symbol, quote, account, preset, isFree, onPlaced }) {
  const [side, setSide] = useState("buy");
  const [risk, setRisk] = useState(1);
  const [sl, setSl] = useState("");
  const [tp, setTp] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);

  useEffect(() => { setSl(""); setTp(""); setMsg(null); }, [symbol]);
  useEffect(() => {
    if (!preset) return;
    setSide(preset.side || "buy");
    setSl(preset.stop ?? "");
    setTp(preset.tps?.[0] ?? "");
  }, [preset]);

  const price = quote ? (side === "buy" ? quote.ask : quote.bid) : null;
  const sizing = useMemo(() => {
    const stop = Number(sl);
    const equity = Number(account?.equity || 0);
    if (!price || !stop || !equity) return null;
    const dist = Math.abs(price - stop);
    if (!dist) return null;
    const riskAmt = equity * (Number(risk) / 100);
    let qty = riskAmt / dist;
    let capped = false;
    const room = Number(account?.buying_power ?? account?.cash ?? 0);
    if (!account?.is_live && room > 0 && qty * price > room * 0.98) { qty = (room * 0.98) / price; capped = true; }
    qty = qty >= 10 ? Math.floor(qty) : Math.floor(qty * 1000) / 1000;
    const rr = Number(tp) ? Math.abs(Number(tp) - price) / dist : null;
    return { qty, riskAmt: qty * dist, capped, rr, wrongSide: side === "buy" ? stop >= price : stop <= price };
  }, [price, sl, tp, risk, account, side]);

  async function place() {
    if (!sizing || sizing.wrongSide || sizing.qty <= 0) return;
    setBusy(true); setMsg(null);
    try {
      const o = await tradeService.placeOrder({
        symbol, side, qty: sizing.qty, type: "market",
        stop_loss: Number(sl), ...(Number(tp) ? { take_profit: Number(tp) } : {}),
      });
      setMsg({ ok: true, text: `${side.toUpperCase()} ${sizing.qty} ${symbol} filled @ ${o.filled_price ? fmt(o.filled_price, 5) : "pending"}` });
      onPlaced();
    } catch (e) {
      setMsg({ ok: false, text: e.message || "Order failed" });
    } finally { setBusy(false); }
  }

  return (
    <section className="vx-dk-ticket" aria-label="Order ticket">
      <div className="vx-dk-title">Order ticket · {symbol}</div>
      <div className="vx-side-toggle">
        <button type="button" className={side === "buy" ? "buy active" : "buy"} onClick={() => setSide("buy")}>
          Buy {quote ? fmt(quote.ask, 5) : ""}</button>
        <button type="button" className={side === "sell" ? "sell active" : "sell"} onClick={() => setSide("sell")}>
          Sell {quote ? fmt(quote.bid, 5) : ""}</button>
      </div>
      <label className="vx-field">Risk per trade: <b>{risk}%</b>
        <input type="range" min="0.25" max="3" step="0.25" value={risk} onChange={(e) => setRisk(e.target.value)} />
      </label>
      <div className="vx-ticket-bracket">
        <label className="vx-field">Stop loss <input type="number" step="any" value={sl} onChange={(e) => setSl(e.target.value)} /></label>
        <label className="vx-field">Take profit <input type="number" step="any" value={tp} onChange={(e) => setTp(e.target.value)} /></label>
      </div>
      {sizing ? (
        <div className="vx-dk-size">
          <span>Size <b>{fmt(sizing.qty, 3)}</b></span>
          <span>At risk <b>${fmt(sizing.riskAmt)}</b></span>
          {sizing.rr !== null && <span>R:R <b>1:{sizing.rr.toFixed(2)}</b></span>}
          {sizing.capped && <small className="vx-muted">Capped to buying power.</small>}
          {sizing.wrongSide && <small className="vx-text-danger">Stop must be {side === "buy" ? "below" : "above"} the price.</small>}
        </div>
      ) : <p className="vx-muted vx-dk-hint">Set a stop loss and the desk sizes the trade from your risk.</p>}
      {isFree ? (
        <Link to="/pricing?reason=upgrade" className="vx-btn-primary vx-btn-block">Upgrade to trade</Link>
      ) : (
        <button className={`vx-btn-block ${side === "buy" ? "vx-btn-buy" : "vx-btn-sell"}`}
          disabled={busy || !sizing || sizing.wrongSide || sizing.qty <= 0} onClick={place}>
          {busy ? "Placing…" : `${side === "buy" ? "Buy" : "Sell"} ${symbol}`}
        </button>
      )}
      {msg && <p className={`vx-banner ${msg.ok ? "vx-banner--success" : "vx-banner--warn"}`}>{msg.text}</p>}
      <small className="vx-muted">Every desk order carries its stop{account?.is_live ? "" : " and runs on paper"}.</small>
    </section>
  );
}

// ---------------------------------------------------------------- positions
function Positions({ positions, account, onClose }) {
  return (
    <section className="vx-dk-pos" aria-label="Open positions">
      <div className="vx-dk-title">
        Positions
        {account && <span className="vx-muted"> · Equity ${fmt(account.equity)} ·{" "}
          <span className={account.unrealized_pnl >= 0 ? "vx-up" : "vx-down"}>
            {account.unrealized_pnl >= 0 ? "+" : "-"}${fmt(Math.abs(account.unrealized_pnl))} open</span></span>}
      </div>
      {positions.length === 0 ? <p className="vx-muted">No open positions.</p> : (
        <div className="vx-table-wrap">
          <table className="vx-table">
            <thead><tr><th>Symbol</th><th>Side</th><th className="vx-r">Qty</th><th className="vx-r">Avg</th>
              <th className="vx-r">Last</th><th className="vx-r">SL / TP</th><th className="vx-r">P&amp;L</th><th /></tr></thead>
            <tbody>{positions.map((p) => (
              <tr key={p.symbol}>
                <td><b>{p.symbol}</b></td><td>{p.side}</td>
                <td className="vx-r vx-mono">{p.qty}</td><td className="vx-r vx-mono">{p.avg_price}</td>
                <td className="vx-r vx-mono">{p.current_price}</td>
                <td className="vx-r vx-mono vx-muted">{p.stop_loss ?? "—"} / {p.take_profit ?? "—"}</td>
                <td className={`vx-r vx-mono ${p.unrealized_pnl >= 0 ? "vx-up" : "vx-down"}`}>
                  {p.unrealized_pnl >= 0 ? "+" : ""}{fmt(p.unrealized_pnl)}</td>
                <td><button className="vx-btn-mini" onClick={() => onClose(p)}>Close</button></td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function NewsClock() {
  const [n, setN] = useState(null);
  useEffect(() => {
    const load = () => newsService.status(3).then(setN).catch(() => {});
    load();
    const t = setInterval(load, 60000);
    return () => clearInterval(t);
  }, []);
  const items = [...(n?.live || []), ...(n?.upcoming || (n?.next ? [n.next] : []))].slice(0, 4);
  return (
    <section className="vx-dk-news" aria-label="High-impact news">
      <div className="vx-dk-title">High-impact news</div>
      {items.length === 0 ? <p className="vx-muted">Nothing high-impact in the next 3 days.</p> : (
        <ul>{items.map((e, i) => (
          <li key={i}><b>{e.currency}</b> {e.name}<small className={e.live ? "vx-down" : "vx-muted"}>
            {e.live ? " LIVE NOW" : ` ${e.countdown || e.release_utc || ""}`}</small></li>
        ))}</ul>
      )}
    </section>
  );
}

// ---------------------------------------------------------------- page
export default function Desk() {
  const { user } = useAuth();
  const [watch, setWatch] = useState(readWatch);
  const [selected, setSelected] = useState(() => readWatch()[0]);
  const [tf, setTf] = useState("H1");
  const [quotes, setQuotes] = useState({});
  const [sig, setSig] = useState(null);
  const [sigLoading, setSigLoading] = useState(false);
  const [preset, setPreset] = useState(null);
  const [account, setAccount] = useState(null);
  const [positions, setPositions] = useState([]);
  const ticketRef = useRef(null);

  // live quotes for the watchlist
  useEffect(() => {
    let alive = true;
    marketsService.quotes({ symbols: watch }).then((d) => {
      if (alive) setQuotes(Object.fromEntries((d.quotes || []).map((q) => [q.symbol, q])));
    }).catch(() => {});
    const ws = marketsService.openStream(watch, (qs) => {
      if (alive) setQuotes((prev) => ({ ...prev, ...Object.fromEntries(qs.map((q) => [q.symbol, q])) }));
    });
    return () => { alive = false; ws?.close?.(); };
  }, [watch]);

  // engine signal for the selected market (real candles where a feed exists)
  useEffect(() => {
    let alive = true;
    setSigLoading(true); setSig(null);
    signalsService.one(selected, tf).then((s) => alive && setSig(s)).catch(() => {})
      .finally(() => alive && setSigLoading(false));
    return () => { alive = false; };
  }, [selected, tf]);

  const refresh = useCallback(() => {
    if (!user) return;
    tradeService.account().then(setAccount).catch(() => {});
    tradeService.positions().then((d) => setPositions(d.positions || [])).catch(() => {});
  }, [user]);
  useEffect(() => {
    refresh();
    const t = setInterval(refresh, 5000);
    return () => clearInterval(t);
  }, [refresh]);

  const updateWatch = (w) => { setWatch(w); saveWatch(w); };
  const loadSignal = (n) => {
    setPreset({ ...n, at: Date.now() });
    ticketRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  };
  async function closePos(p) {
    try {
      await tradeService.placeOrder({ symbol: p.symbol, side: p.qty > 0 ? "sell" : "buy",
        qty: Math.abs(p.qty), type: "market" });
      refresh();
    } catch { /* surfaced by the positions refresh */ }
  }

  const chartSignal = sig && normalizeSignal(sig)?.side ? sig : { symbol: selected, timeframe: tf };
  const isFree = (user?.plan || "free") === "free";

  return (
    <div className="vx-page">
      <NavBar />
      <main className="vx-dk">
        <div className="vx-dk-head">
          <h1>Trading Desk</h1>
          <span className="vx-muted">Watch, analyse and trade on one screen.</span>
          <Link className="vx-btn-ghost vx-btn-sm" to={sig ? copilotUrl(normalizeSignal(sig) || { symbol: selected, tps: [] }) : "/copilot"}>
            🤖 Ask the Copilot</Link>
        </div>

        <div className="vx-dk-grid">
          <Watchlist symbols={watch} quotes={quotes} selected={selected} onSelect={setSelected}
            onAdd={(s) => { if (!watch.includes(s)) updateWatch([...watch, s].slice(0, 20)); setSelected(s); }}
            onRemove={(s) => { const w = watch.filter((x) => x !== s); updateWatch(w.length ? w : DEFAULT_WATCH); }} />

          <div className="vx-dk-center">
            <ChartDesk key={selected} signal={chartSignal} symbol={selected} timeframe={tf} timeframes={TFS}
              onTimeframe={setTf} height={440} showActions={false}
              eyebrow={quotes[selected]?.source === "synthetic" ? "TradingView live chart · engine on simulated feed"
                : "TradingView live chart"} />
            <SignalBox sig={sig} loading={sigLoading} onLoad={loadSignal} />
          </div>

          <div ref={ticketRef} className="vx-dk-right">
            {user ? (
              <Ticket symbol={selected} quote={quotes[selected]} account={account} preset={preset}
                isFree={isFree} onPlaced={refresh} />
            ) : (
              <section className="vx-dk-ticket">
                <div className="vx-dk-title">Order ticket</div>
                <p className="vx-muted">Log in to trade from the desk. New accounts start on paper.</p>
                <Link className="vx-btn-primary vx-btn-block" to="/login" state={{ from: { pathname: "/desk" } }}>Log in</Link>
              </section>
            )}
            <NewsClock />
          </div>
        </div>

        {user && <Positions positions={positions} account={account} onClose={closePos} />}

        <p className="vx-fineprint">
          Signals and sizing are tools, not advice or a promise of profit. Trading leveraged products
          can lose more than you deposit. Charts are TradingView's live feed; engine prices are live where
          a data source is connected and marked “simulated” otherwise.
        </p>
      </main>
    </div>
  );
}
