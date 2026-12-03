// src/components/CommandBar.jsx — Ctrl/⌘+K command bar for the whole platform.
// Instant local parsing for common commands; Claude interprets anything else.
// Actions that change something (deploy, run fleet) need a second Enter.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { api } from "../services/api";
import { fleetService } from "../services/strategies";
import { parseCommand, fromAiAction } from "../lib/commands";

const RECENT_KEY = "vx_cmd_recent";
const EXAMPLES = ["top-down gold intraday", "chart EURUSD 4h", "backtest FX Sniper on GBPUSD",
  "price of BTC", "news this week", "buy EURUSD risk 1%", "run my fleet", "pricing"];

function readRecent() {
  try { return JSON.parse(localStorage.getItem(RECENT_KEY) || "[]").slice(0, 6); } catch { return []; }
}
function pushRecent(text) {
  try {
    const next = [text, ...readRecent().filter((t) => t !== text)].slice(0, 6);
    localStorage.setItem(RECENT_KEY, JSON.stringify(next));
  } catch { /* storage blocked: recents are a convenience only */ }
}

export function openCommandBar(prefill = "") {
  window.dispatchEvent(new CustomEvent("vx:command-open", { detail: { prefill } }));
}

export function CommandBar() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [sel, setSel] = useState(0);
  const [aiAction, setAiAction] = useState(null);
  const [aiBusy, setAiBusy] = useState(false);
  const [panel, setPanel] = useState(null);       // inline result {title, rows|text|error}
  const [armed, setArmed] = useState(null);       // action awaiting a second Enter
  const input = useRef(null);

  const close = useCallback(() => {
    setOpen(false); setText(""); setSel(0); setAiAction(null); setPanel(null); setArmed(null);
  }, []);

  useEffect(() => {
    const onKey = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((o) => !o);
      } else if (e.key === "Escape") {
        close();
      }
    };
    const onOpen = (e) => { setOpen(true); if (e.detail?.prefill) setText(e.detail.prefill); };
    window.addEventListener("keydown", onKey);
    window.addEventListener("vx:command-open", onOpen);
    return () => { window.removeEventListener("keydown", onKey); window.removeEventListener("vx:command-open", onOpen); };
  }, [close]);


  useEffect(() => { setSel(0); setAiAction(null); setArmed(null); setPanel(null); }, [text]);

  const actions = useMemo(() => {
    const local = parseCommand(text);
    if (!text.trim()) return [];
    const ai = aiAction ? [aiAction] : [];
    const interpret = user && !aiAction
      ? [{ kind: "ai", icon: "🧠", label: "Interpret with AI", hint: "Claude maps your words to an action (1 AI call)" }]
      : [];
    return [...ai, ...local, ...interpret];
  }, [text, aiAction, user]);

  async function interpret() {
    setAiBusy(true); setPanel(null);
    try {
      const r = await api.post("/api/command/interpret", { text });
      setAiAction(fromAiAction(r.action, text));
      setSel(0);
    } catch (e) {
      setPanel({ title: "AI interpretation", error: e.status === 401 ? "Log in to use AI commands." : e.message });
    } finally { setAiBusy(false); }
  }

  async function runAction(a) {
    if (!a) return;
    if (a.kind === "ai") return interpret();
    if (a.confirm && armed !== a.label) { setArmed(a.label); return undefined; }
    pushRecent(text.trim());
    try {
      if (a.kind === "route") { navigate(a.url); close(); return undefined; }
      if (a.kind === "quote") {
        const q = await api.get(`/api/markets/quote/${a.symbol}`);
        setPanel({ title: `${q.symbol} · ${q.display}`, rows: [
          ["Price", q.price], ["Bid / Ask", `${q.bid} / ${q.ask}`],
          ["Change", `${q.change > 0 ? "+" : ""}${q.change} (${q.change_pct}%)`],
          ["Day range", `${q.day_low} – ${q.day_high}`],
          ["Source", q.source === "synthetic" ? "simulated feed" : q.source]] });
        return undefined;
      }
      if (a.kind === "news") {
        const n = await api.get("/api/news?horizon_days=7");
        const items = [...(n.live || []), ...(n.upcoming || (n.next ? [n.next] : []))].slice(0, 6);
        setPanel({ title: "High-impact news (7 days)", rows: items.length
          ? items.map((e) => [`${e.currency} · ${e.name}`, e.live ? "LIVE NOW" : e.countdown || e.release_utc])
          : [["Nothing high-impact scheduled", ""]] });
        return undefined;
      }
      if (!user) { setPanel({ title: a.label, error: "Log in first." }); return undefined; }
      if (a.kind === "run_fleet") {
        const r = await fleetService.run();
        const acted = r.results.filter((x) => x.actions?.length);
        setPanel({ title: `Fleet ran ${r.ran} deployment(s)`, rows: acted.length
          ? acted.map((x) => [`#${x.id}`, x.actions.join("; ")])
          : [["No trades this cycle", "Deployments act only on newly closed bars"]] });
      } else if (a.kind === "deploy") {
        const d = await fleetService.deploy({ ea_id: a.ea.id });
        setPanel({ title: `${d.name} deployed`, rows: [["Market", `${d.symbol} · ${d.timeframe}`], ["Status", d.status], ["Manage it", "EA Fleet page"]] });
      }
    } catch (e) {
      setPanel({ title: a.label, error: e.status === 402 ? `${e.message} See Pricing.` : e.message });
    } finally { setArmed(null); }
    return undefined;
  }

  function onKeyDown(e) {
    if (e.key === "ArrowDown") { e.preventDefault(); setSel((s) => Math.min(s + 1, actions.length - 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setSel((s) => Math.max(s - 1, 0)); }
    else if (e.key === "Enter") { e.preventDefault(); runAction(actions[sel]); }
    else if (e.key === "Tab" && user && text.trim() && !aiAction) { e.preventDefault(); interpret(); }
  }

  if (!open) return null;
  const recent = readRecent();

  return (
    <div className="vx-cmd-overlay" onMouseDown={(e) => { if (e.target === e.currentTarget) close(); }}>
      <div className="vx-cmd" role="dialog" aria-label="Command bar">
        <div className="vx-cmd-input">
          <span aria-hidden="true">⌘</span>
          <input ref={input} autoFocus value={text} onChange={(e) => setText(e.target.value)} onKeyDown={onKeyDown}
            placeholder="Type a command or question — e.g. “top-down gold”, “backtest FX Sniper”, “buy EURUSD 1%”"
            aria-label="Command" />
          {aiBusy && <span className="vx-cmd-spin">Interpreting…</span>}
        </div>

        {!text.trim() && (
          <div className="vx-cmd-section">
            {recent.length > 0 && (<>
              <h5>Recent</h5>
              {recent.map((r) => <button key={r} className="vx-cmd-item" onClick={() => setText(r)}><span>↺</span>{r}</button>)}
            </>)}
            <h5>Try</h5>
            <div className="vx-cmd-examples">
              {EXAMPLES.map((x) => <button key={x} onClick={() => setText(x)}>{x}</button>)}
            </div>
          </div>
        )}

        {actions.length > 0 && (
          <ul className="vx-cmd-list" role="listbox">
            {actions.map((a, i) => (
              <li key={`${a.kind}-${a.label}-${i}`} role="option" aria-selected={i === sel}
                className={`vx-cmd-item ${i === sel ? "sel" : ""} ${a.kind === "ai" ? "ai" : ""}`}
                onMouseEnter={() => setSel(i)} onClick={() => runAction(a)}>
                <span className="vx-cmd-icon">{a.icon}</span>
                <span className="vx-cmd-label">{a.label}
                  <small>{armed === a.label ? "Press Enter again to confirm" : a.hint}</small>
                </span>
                {i === sel && <kbd>{armed === a.label ? "Enter ✓" : "Enter"}</kbd>}
              </li>
            ))}
          </ul>
        )}

        {panel && (
          <div className={`vx-cmd-panel ${panel.error ? "err" : ""}`}>
            <b>{panel.title}</b>
            {panel.error && <p>{panel.error}</p>}
            {panel.rows && (
              <table><tbody>{panel.rows.map(([k, v], i) => <tr key={i}><td>{k}</td><td>{v}</td></tr>)}</tbody></table>
            )}
          </div>
        )}

        <div className="vx-cmd-foot">
          <span><kbd>↑</kbd><kbd>↓</kbd> move</span><span><kbd>Enter</kbd> run</span>
          {user && <span><kbd>Tab</kbd> ask AI</span>}<span><kbd>Esc</kbd> close</span>
          <span className="vx-cmd-note">Trades always go through the Copilot for your confirmation.</span>
        </div>
      </div>
    </div>
  );
}
