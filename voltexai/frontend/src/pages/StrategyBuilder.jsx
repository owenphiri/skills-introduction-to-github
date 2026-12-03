// src/pages/StrategyBuilder.jsx — build, backtest, optimise, save and deploy
// trading strategies with the same engine the EA Fleet runs.
import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { NavBar } from "../components/NavBar";
import { BacktestReport, SplitTable } from "../components/BacktestReport";
import { strategiesService, fleetService } from "../services/strategies";

const SYMBOLS = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "XAUUSD", "XAGUSD", "WTIUSD",
  "US30", "NAS100", "SPX500", "GER40", "BTCUSD", "ETHUSD", "NQ", "ES", "USDZAR"];
const TFS = ["M5", "M15", "M30", "H1", "H4", "D1"];
const OP_LABEL = { ">": "is above", "<": "is below", crosses_above: "crosses above", crosses_below: "crosses below" };

const BLANK = {
  name: "My strategy", direction: "long",
  entry: { long: [[{ left: { ind: "ema", period: 20 }, op: "crosses_above", right: { ind: "ema", period: 50 } }]], short: [] },
  filters: { sessions: [], min_atr_pct: 0 },
  exit: { stop_atr: 1.5, take_profit_r: 2, trail_atr: null, max_bars: null },
  risk: { risk_pct: 1, max_entries: 1, spacing_atr: 1 },
};
const DEFAULT_KNOBS = [
  { path: "exit.stop_atr", values: [1, 1.5, 2] },
  { path: "exit.take_profit_r", values: [1.5, 2, 3] },
];

const clone = (x) => JSON.parse(JSON.stringify(x));
const asSets = (v) => (!v || !v.length ? [] : (Array.isArray(v[0]) ? v : [v]));

function OperandPicker({ value, onChange, indicators }) {
  const isValue = "value" in value;
  const meta = indicators.find((i) => i.ind === value.ind);
  return (
    <span className="vx-sb-operand">
      <select value={isValue ? "__value" : value.ind}
        onChange={(e) => {
          if (e.target.value === "__value") return onChange({ value: 0 });
          const m = indicators.find((i) => i.ind === e.target.value);
          const params = Object.fromEntries(Object.entries(m.params).map(([k, p]) => [k, p.default]));
          return onChange({ ind: m.ind, ...params });
        }}>
        <option value="__value">Number</option>
        {indicators.map((i) => <option key={i.ind} value={i.ind}>{i.label}</option>)}
      </select>
      {isValue && (
        <input type="number" step="any" value={value.value}
          onChange={(e) => onChange({ value: Number(e.target.value) })} />
      )}
      {meta && Object.entries(meta.params).map(([k, p]) => (
        <label key={k} className="vx-sb-param">{k}
          <input type="number" step={k === "mult" ? 0.1 : 1} min={p.min} max={p.max} value={value[k]}
            onChange={(e) => onChange({ ...value, [k]: Number(e.target.value) })} />
        </label>
      ))}
    </span>
  );
}

function RuleSets({ side, sets, setSets, indicators }) {
  const update = (si, ci, cond) => {
    const next = clone(sets);
    if (cond === null) next[si].splice(ci, 1); else next[si][ci] = cond;
    setSets(next.filter((s) => s.length));
  };
  const addCond = (si) => {
    const next = clone(sets);
    next[si].push({ left: { ind: "rsi", period: 14 }, op: side === "long" ? ">" : "<", right: { value: 50 } });
    setSets(next);
  };
  return (
    <div className="vx-sb-side">
      <h4>{side === "long" ? "▲ Go long when" : "▼ Go short when"}</h4>
      {sets.map((set, si) => (
        <div key={si} className="vx-sb-set">
          {si > 0 && <div className="vx-sb-or">— OR —</div>}
          {set.map((c, ci) => (
            <div key={ci} className="vx-sb-cond">
              {ci > 0 && <span className="vx-sb-and">and</span>}
              <OperandPicker value={c.left} indicators={indicators} onChange={(v) => update(si, ci, { ...c, left: v })} />
              <select value={c.op} onChange={(e) => update(si, ci, { ...c, op: e.target.value })}>
                {Object.entries(OP_LABEL).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
              </select>
              <OperandPicker value={c.right} indicators={indicators} onChange={(v) => update(si, ci, { ...c, right: v })} />
              <button type="button" className="vx-sb-x" onClick={() => update(si, ci, null)} title="Remove">×</button>
            </div>
          ))}
          <button type="button" className="vx-btn-ghost vx-btn-sm" onClick={() => addCond(si)}>+ and condition</button>
        </div>
      ))}
      {sets.length < 4 && (
        <button type="button" className="vx-btn-ghost vx-btn-sm"
          onClick={() => setSets([...clone(sets), [{ left: { ind: "close" }, op: side === "long" ? "crosses_above" : "crosses_below", right: { ind: "ema", period: 50 } }]])}>
          + OR rule set
        </button>
      )}
    </div>
  );
}

function Num({ label, value, onChange, step = 0.1, min, max, optional }) {
  return (
    <label className="vx-sb-num">{label}
      <input type="number" step={step} min={min} max={max} value={value ?? ""}
        placeholder={optional ? "off" : ""}
        onChange={(e) => onChange(e.target.value === "" ? null : Number(e.target.value))} />
    </label>
  );
}

export default function StrategyBuilder() {
  const [params] = useSearchParams();
  const [cat, setCat] = useState(null);
  const [saved, setSaved] = useState([]);
  const [spec, setSpec] = useState(clone(BLANK));
  const [savedId, setSavedId] = useState(null);
  const [basedOn, setBasedOn] = useState(null);
  const [knobs, setKnobs] = useState(DEFAULT_KNOBS);
  const [symbol, setSymbol] = useState("EURUSD");
  const [tf, setTf] = useState("H1");
  const [bars, setBars] = useState(1500);
  const [result, setResult] = useState(null);
  const [opt, setOpt] = useState(null);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState("");
  const [pendingRun, setPendingRun] = useState(false);

  useEffect(() => {
    strategiesService.catalog().then(setCat).catch((e) => setMsg(e.message));
    strategiesService.list().then((r) => setSaved(r.strategies)).catch(() => {});
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  function loadPreset(p) {
    setSpec(clone(p.spec)); setKnobs(p.knobs); setBasedOn(p.ea_id); setSavedId(null);
    setSymbol(p.symbol); setTf(p.timeframe); setResult(null); setOpt(null);
    setMsg(`Loaded ${p.name}: ${p.engine}`);
  }
  function loadSaved(s) {
    setSpec(clone(s.spec)); setSavedId(s.id); setBasedOn(s.based_on); setKnobs(DEFAULT_KNOBS);
    if (s.symbol) setSymbol(s.symbol); if (s.timeframe) setTf(s.timeframe);
    setResult(null); setOpt(null); setMsg(`Loaded “${s.name}”`);
  }

  const set = (path, value) => setSpec((s) => {
    const n = clone(s); const keys = path.split(".");
    let node = n; keys.slice(0, -1).forEach((k) => { node = node[k]; });
    node[keys[keys.length - 1]] = value; return n;
  });

  // links from the command bar or the EA page: ?ea=&symbol=&tf=&run=1
  useEffect(() => {
    if (!cat) return;
    const ea = params.get("ea");
    const p = ea && cat.presets.find((x) => x.ea_id === ea);
    if (p) loadPreset(p);
    if (params.get("symbol")) setSymbol(params.get("symbol").toUpperCase());
    if (TFS.includes((params.get("tf") || "").toUpperCase())) setTf(params.get("tf").toUpperCase());
    if (params.get("run") === "1") setPendingRun(true);
  }, [cat, params]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (pendingRun && cat) { setPendingRun(false); run("backtest"); }
  }, [pendingRun, cat]); // eslint-disable-line react-hooks/exhaustive-deps

  const indicators = cat?.indicators || [];
  const longSets = useMemo(() => asSets(spec.entry.long), [spec]);
  const shortSets = useMemo(() => asSets(spec.entry.short), [spec]);

  async function run(kind) {
    setBusy(kind); setMsg("");
    try {
      if (kind === "backtest") {
        const r = await strategiesService.backtest({ spec, symbol, timeframe: tf, bars, include_candles: true });
        setResult(r); setOpt(null);
      } else if (kind === "optimize") {
        setOpt(await strategiesService.optimize({ spec, symbol, timeframe: tf, bars, knobs }));
      } else if (kind === "save") {
        const body = { name: spec.name, spec, based_on: basedOn, symbol, timeframe: tf,
          last_backtest: result ? { metrics: result.metrics, data_source: result.data_source } : null };
        const s = savedId ? await strategiesService.update(savedId, body) : await strategiesService.save(body);
        setSavedId(s.id);
        strategiesService.list().then((r) => setSaved(r.strategies)).catch(() => {});
        setMsg(`Saved “${s.name}”.`);
      } else if (kind === "deploy") {
        let id = savedId;
        if (!id) {
          const s = await strategiesService.save({ name: spec.name, spec, based_on: basedOn, symbol, timeframe: tf });
          id = s.id; setSavedId(id);
        }
        const d = await fleetService.deploy({ strategy_id: id, symbol, timeframe: tf });
        setMsg(`Deployed to your fleet as #${d.id} on ${d.symbol} ${d.timeframe}. Manage it on the EA Fleet page.`);
      }
    } catch (e) {
      setMsg(e.status === 402 ? `${e.message} — see Pricing to upgrade.` : e.message);
    } finally { setBusy(""); }
  }

  return (
    <div className="vx-page">
      <NavBar />
      <main className="vx-container vx-sb">
        <div className="vx-page-head">
          <span className="vx-eyebrow">Voltex Strategy Lab</span>
          <h1>🧪 Strategy Builder</h1>
          <p className="vx-muted">
            Build rules from indicators, backtest them without lookahead, check them on unseen
            data, tune them with walk-forward optimisation, then deploy them to your EA fleet.
          </p>
        </div>

        <div className="vx-sb-load">
          <select value="" onChange={(e) => { const p = cat.presets.find((x) => x.ea_id === e.target.value); if (p) loadPreset(p); }}>
            <option value="">Start from a fleet EA…</option>
            {cat?.presets.map((p) => <option key={p.ea_id} value={p.ea_id}>{p.name} ({p.symbol} {p.timeframe})</option>)}
          </select>
          {saved.length > 0 && (
            <select value="" onChange={(e) => { const s = saved.find((x) => String(x.id) === e.target.value); if (s) loadSaved(s); }}>
              <option value="">Open a saved strategy…</option>
              {saved.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          )}
          <button className="vx-btn-ghost vx-btn-sm" onClick={() => { setSpec(clone(BLANK)); setSavedId(null); setBasedOn(null); setKnobs(DEFAULT_KNOBS); setResult(null); setOpt(null); }}>New</button>
        </div>

        <div className="vx-sb-grid">
          <section className="vx-panel vx-sb-editor">
            <label className="vx-sb-name">Name
              <input value={spec.name} maxLength={80} onChange={(e) => set("name", e.target.value)} />
            </label>
            <div className="vx-sb-row">
              <label>Market<select value={symbol} onChange={(e) => setSymbol(e.target.value)}>
                {[...new Set([symbol, ...SYMBOLS])].map((s) => <option key={s}>{s}</option>)}</select></label>
              <label>Timeframe<select value={tf} onChange={(e) => setTf(e.target.value)}>
                {TFS.map((t) => <option key={t}>{t}</option>)}</select></label>
              <label>History<select value={bars} onChange={(e) => setBars(Number(e.target.value))}>
                {[600, 1000, 1500, 2000, 3000].map((b) => <option key={b} value={b}>{b} bars</option>)}</select></label>
              <label>Direction<select value={spec.direction} onChange={(e) => set("direction", e.target.value)}>
                <option value="long">Long only</option><option value="short">Short only</option><option value="both">Both</option></select></label>
            </div>

            {spec.direction !== "short" && (
              <RuleSets side="long" sets={longSets} indicators={indicators} setSets={(v) => set("entry.long", v)} />
            )}
            {spec.direction !== "long" && (
              <RuleSets side="short" sets={shortSets} indicators={indicators} setSets={(v) => set("entry.short", v)} />
            )}

            <h4>Filters</h4>
            <div className="vx-sb-sessions">
              {cat && Object.entries(cat.sessions).map(([k, hours]) => (
                <label key={k} title={hours}>
                  <input type="checkbox" checked={spec.filters.sessions.includes(k)}
                    onChange={(e) => set("filters.sessions", e.target.checked
                      ? [...spec.filters.sessions, k] : spec.filters.sessions.filter((x) => x !== k))} />
                  {k.replace("_", " ")}
                </label>
              ))}
              <Num label="Min ATR %" value={spec.filters.min_atr_pct} step={0.01} min={0} onChange={(v) => set("filters.min_atr_pct", v || 0)} />
            </div>

            <h4>Exits &amp; risk</h4>
            <div className="vx-sb-row">
              <Num label="Stop (× ATR)" value={spec.exit.stop_atr} onChange={(v) => set("exit.stop_atr", v)} min={0.2} max={10} />
              <Num label="Target (× risk)" value={spec.exit.take_profit_r} onChange={(v) => set("exit.take_profit_r", v)} min={0.2} max={20} />
              <Num label="Trailing (× ATR)" value={spec.exit.trail_atr} optional onChange={(v) => set("exit.trail_atr", v)} min={0.2} max={10} />
              <Num label="Max bars" value={spec.exit.max_bars} optional step={1} onChange={(v) => set("exit.max_bars", v)} min={1} max={1000} />
              <Num label="Risk % / trade" value={spec.risk.risk_pct} onChange={(v) => set("risk.risk_pct", v)} min={0.1} max={5} />
              <Num label="Max entries" value={spec.risk.max_entries} step={1} onChange={(v) => set("risk.max_entries", v)} min={1} max={5} />
              {spec.risk.max_entries > 1 && (
                <Num label="Add every (× ATR)" value={spec.risk.spacing_atr} onChange={(v) => set("risk.spacing_atr", v)} min={0.2} max={5} />
              )}
            </div>

            <div className="vx-sb-actions">
              <button className="vx-btn-primary" disabled={!!busy} onClick={() => run("backtest")}>{busy === "backtest" ? "Backtesting…" : "▶ Backtest"}</button>
              <button className="vx-btn-ghost" disabled={!!busy} onClick={() => run("optimize")}>{busy === "optimize" ? "Optimising…" : "⚙ Walk-forward optimise"}</button>
              <button className="vx-btn-ghost" disabled={!!busy} onClick={() => run("save")}>💾 Save</button>
              <button className="vx-btn-ghost" disabled={!!busy} onClick={() => run("deploy")}>🚀 Deploy to fleet</button>
            </div>
            {msg && <p className="vx-sb-msg">{msg}</p>}
          </section>

          <section className="vx-panel vx-sb-results">
            {!result && !opt && (
              <div className="vx-sb-empty">
                <p>Run a backtest to see trades, the equity curve, and how the rules held up on
                  the 30% of history they were not tuned on.</p>
                <p className="vx-muted">Signals use closed bars and fill at the next open, with
                  modelled spread and slippage. When one bar touches both stop and target, the
                  stop is assumed first.</p>
              </div>
            )}
            {opt && (
              <div className="vx-sb-opt">
                <h3>Walk-forward optimisation</h3>
                <p className={opt.overfit_warning ? "vx-cp-warn" : "vx-muted"}>{opt.verdict}</p>
                <p className="vx-muted">{opt.combinations_tested} combinations tuned on the first 70% · best:{" "}
                  {Object.entries(opt.best_params).map(([k, v]) => `${k.split(".").pop()} = ${v}`).join(", ")}</p>
                <SplitTable inSample={opt.in_sample} outSample={opt.out_of_sample} />
                <p className="vx-muted">Original settings on the same unseen data: expectancy{" "}
                  {opt.baseline_out_of_sample.expectancy_r}R over {opt.baseline_out_of_sample.trades} trades.</p>
                <button className="vx-btn-primary vx-btn-sm"
                  onClick={() => { setSpec({ ...opt.best_spec, name: spec.name }); setOpt(null); setMsg("Applied the optimised settings — backtest again to review."); }}>
                  Apply best settings
                </button>
                <details><summary>Leaderboard</summary>
                  <table className="vx-bt-split"><thead><tr><th>Settings</th><th>IS trades</th><th>IS expectancy</th></tr></thead>
                    <tbody>{opt.leaderboard.map((r, i) => (
                      <tr key={i}><td>{Object.values(r.params).join(" / ")}</td><td>{r.in_sample_trades}</td><td>{r.in_sample_expectancy_r}R</td></tr>
                    ))}</tbody></table>
                </details>
                <p className="vx-fineprint">{opt.disclaimer}</p>
              </div>
            )}
            {result && <BacktestReport result={result} candles={result.candles} />}
          </section>
        </div>
        <p className="vx-fineprint">
          Educational technology, not investment advice. Deployed strategies trade paper or
          practice accounts unless the operator enables live trading. <Link to="/eas">Back to the EA Fleet →</Link>
        </p>
      </main>
    </div>
  );
}
