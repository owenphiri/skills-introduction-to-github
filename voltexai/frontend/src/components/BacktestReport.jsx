// src/components/BacktestReport.jsx — backtest results: metrics, in-sample vs
// out-of-sample, equity curve and trades on the price chart (Lightweight Charts).
import { useEffect, useRef } from "react";
import { createChart } from "lightweight-charts";

const CHART_OPTS = {
  layout: { background: { color: "transparent" }, textColor: "#9aa4b2" },
  grid: { vertLines: { color: "rgba(148,163,184,0.08)" }, horzLines: { color: "rgba(148,163,184,0.08)" } },
  rightPriceScale: { borderColor: "rgba(148,163,184,0.2)" },
  timeScale: { borderColor: "rgba(148,163,184,0.2)", timeVisible: true },
};

function useChart(height, build, deps) {
  const host = useRef(null);
  useEffect(() => {
    if (!host.current) return undefined;
    const chart = createChart(host.current, { ...CHART_OPTS, height });
    build(chart);
    chart.timeScale().fitContent();
    const ro = new ResizeObserver(([e]) => chart.applyOptions({ width: e.contentRect.width }));
    ro.observe(host.current);
    return () => { ro.disconnect(); chart.remove(); };
  }, deps); // eslint-disable-line react-hooks/exhaustive-deps
  return host;
}

export function EquityChart({ curve = [], height = 220 }) {
  const host = useChart(height, (chart) => {
    const s = chart.addAreaSeries({
      lineColor: "#c2f53d", topColor: "rgba(194,245,61,0.25)", bottomColor: "rgba(194,245,61,0.02)",
      lineWidth: 2,
    });
    s.setData(dedupe(curve.map((p) => ({ time: p.time, value: p.equity }))));
  }, [curve, height]);
  return <div ref={host} />;
}

function dedupe(rows) {
  const out = [];
  for (const r of rows) {
    if (out.length && out[out.length - 1].time >= r.time) continue;
    out.push(r);
  }
  return out;
}

export function TradesChart({ candles = [], trades = [], height = 320 }) {
  const host = useChart(height, (chart) => {
    const s = chart.addCandlestickSeries({
      upColor: "#22c55e", downColor: "#ef4444", borderVisible: false,
      wickUpColor: "#22c55e", wickDownColor: "#ef4444",
    });
    s.setData(dedupe(candles));
    const first = candles.length ? candles[0].time : 0;
    const markers = [];
    for (const t of trades) {
      if (t.entry_time < first) continue;
      const long = t.side === "long";
      markers.push({ time: t.entry_time, position: long ? "belowBar" : "aboveBar",
        color: long ? "#22c55e" : "#ef4444", shape: long ? "arrowUp" : "arrowDown",
        text: long ? "L" : "S" });
      markers.push({ time: t.exit_time, position: long ? "aboveBar" : "belowBar",
        color: t.r > 0 ? "#c2f53d" : "#9aa4b2", shape: "circle",
        text: `${t.r > 0 ? "+" : ""}${t.r.toFixed(1)}R` });
    }
    s.setMarkers(markers.sort((a, b) => a.time - b.time));
  }, [candles, trades, height]);
  return <div ref={host} />;
}

const fmt = (v, suffix = "") => (v === null || v === undefined ? "—" : `${v}${suffix}`);

export function MetricsGrid({ m }) {
  if (!m) return null;
  const items = [
    ["Trades", m.trades], ["Win rate", fmt(m.win_rate, "%")],
    ["Profit factor", fmt(m.profit_factor)], ["Expectancy", fmt(m.expectancy_r, "R")],
    ["Return", fmt(m.total_return_pct, "%")], ["Max drawdown", fmt(m.max_drawdown_pct, "%")],
    ["Avg win", fmt(m.avg_win_r, "R")], ["Avg loss", fmt(m.avg_loss_r, "R")],
    ["Trade Sharpe", fmt(m.sharpe_per_trade)], ["Losing streak", m.longest_losing_streak],
    ["Time in market", fmt(m.exposure_pct, "%")], ["Final equity", `$${m.final_equity?.toLocaleString()}`],
  ];
  return (
    <div className="vx-bt-metrics">
      {items.map(([k, v]) => (
        <div key={k}><span>{k}</span><b>{v}</b></div>
      ))}
    </div>
  );
}

export function SplitTable({ inSample, outSample }) {
  if (!inSample || !outSample) return null;
  const rows = [["Trades", "trades", ""], ["Win rate", "win_rate", "%"],
    ["Expectancy", "expectancy_r", "R"], ["Profit factor", "profit_factor", ""],
    ["Return", "total_return_pct", "%"], ["Max drawdown", "max_drawdown_pct", "%"]];
  return (
    <table className="vx-bt-split">
      <thead><tr><th /><th>In-sample (first 70%)</th><th>Out-of-sample (last 30%)</th></tr></thead>
      <tbody>{rows.map(([label, k, s]) => (
        <tr key={k}><td>{label}</td><td>{fmt(inSample[k], s)}</td><td>{fmt(outSample[k], s)}</td></tr>
      ))}</tbody>
    </table>
  );
}

export function DataBadge({ result }) {
  if (!result) return null;
  const sim = result.simulated_data;
  return (
    <div className={`vx-bt-data ${sim ? "sim" : "live"}`}>
      <span className={`vx-src-badge ${sim ? "sim" : "live"}`}>
        {sim ? "Simulated feed" : `Real data · ${result.data_source}`}
      </span>
      <span>
        {result.symbol} · {result.timeframe} · {result.bars_tested} bars
        {sim && " — the simulated feed has no real trends, so these numbers say nothing about live performance. Add a market-data key to backtest on real history."}
      </span>
    </div>
  );
}

export function BacktestReport({ result, candles }) {
  if (!result) return null;
  return (
    <div className="vx-bt-report">
      <DataBadge result={result} />
      <MetricsGrid m={result.metrics} />
      <h4>Equity curve</h4>
      <EquityChart curve={result.equity_curve} />
      <h4>Robustness: in-sample vs out-of-sample</h4>
      <SplitTable inSample={result.in_sample} outSample={result.out_of_sample} />
      {candles?.length > 0 && (
        <>
          <h4>Trades on the chart</h4>
          <TradesChart candles={candles} trades={result.trades} />
        </>
      )}
      {result.trades?.length > 0 && (
        <details className="vx-bt-trades">
          <summary>Last {Math.min(30, result.trades.length)} trades</summary>
          <table>
            <thead><tr><th>Side</th><th>Entry</th><th>Exit</th><th>Bars</th><th>R</th><th>Exit reason</th></tr></thead>
            <tbody>{result.trades.slice(-30).reverse().map((t, i) => (
              <tr key={i} className={t.r > 0 ? "win" : "loss"}>
                <td>{t.side}{t.entries > 1 ? ` ×${t.entries}` : ""}</td><td>{t.entry}</td><td>{t.exit}</td>
                <td>{t.bars}</td><td>{t.r}</td><td>{t.reason}</td>
              </tr>
            ))}</tbody>
          </table>
        </details>
      )}
      <p className="vx-fineprint">{result.disclaimer}</p>
    </div>
  );
}
