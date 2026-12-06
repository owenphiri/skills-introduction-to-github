// src/components/LevelsChart.jsx — VoltexAI levels on the candles the engines
// analysed, drawn with TradingView's open-source Lightweight Charts library.
import { useEffect, useRef, useState } from "react";
import { createChart, CrosshairMode, LineStyle } from "lightweight-charts";
import { copilotService } from "../services/copilot";
import { marketsService } from "../services/markets";

const TF_SECONDS = { M1: 60, M5: 300, M15: 900, M30: 1800, H1: 3600, H4: 14400, D1: 86400 };

const KIND_STYLE = {
  entry: { color: "#60a5fa", width: 2, style: LineStyle.Solid },
  sl: { color: "#ef4444", width: 2, style: LineStyle.Solid },
  tp: { color: "#22c55e", width: 1, style: LineStyle.Solid },
  liquidity: { color: "#f59e0b", width: 1, style: LineStyle.Dashed },
  level: { color: "#a1a1aa", width: 1, style: LineStyle.Dotted },
};

export function LevelsChart({ symbol, timeframe = "H1", levels = [], markers = [], height = 520, live = true }) {
  const host = useRef(null);
  const chart = useRef(null);
  const series = useRef(null);
  const lines = useRef([]);
  const lastBar = useRef(null);
  const [source, setSource] = useState("");
  const [error, setError] = useState("");
  const [tick, setTick] = useState(null);       // last streamed price
  const [reload, setReload] = useState(0);

  // create the chart once
  useEffect(() => {
    const c = createChart(host.current, {
      height,
      layout: { background: { color: "transparent" }, textColor: "#9aa4b2" },
      grid: { vertLines: { color: "rgba(148,163,184,0.08)" },
              horzLines: { color: "rgba(148,163,184,0.08)" } },
      crosshair: { mode: CrosshairMode.Normal },
      rightPriceScale: { borderColor: "rgba(148,163,184,0.2)" },
      timeScale: { borderColor: "rgba(148,163,184,0.2)", timeVisible: true },
    });
    series.current = c.addCandlestickSeries({
      upColor: "#22c55e", downColor: "#ef4444", borderVisible: false,
      wickUpColor: "#22c55e", wickDownColor: "#ef4444",
    });
    chart.current = c;
    const ro = new ResizeObserver(([e]) => c.applyOptions({ width: e.contentRect.width }));
    ro.observe(host.current);
    return () => { ro.disconnect(); c.remove(); chart.current = null; };
  }, [height]);

  // load candles for the symbol/timeframe
  useEffect(() => {
    let alive = true;
    setError("");
    copilotService.candles(symbol, timeframe)
      .then((r) => {
        if (!alive || !series.current) return;
        const dp = Number.isInteger(r.decimals) ? r.decimals : 5;
        series.current.applyOptions({
          priceFormat: { type: "price", precision: dp, minMove: 1 / 10 ** dp },
        });
        const first = !lastBar.current;
        series.current.setData(r.candles);
        lastBar.current = r.candles.length ? { ...r.candles[r.candles.length - 1] } : null;
        setSource(r.data_source);
        if (first) chart.current?.timeScale().fitContent();
      })
      .catch((e) => alive && setError(e.message || "Could not load candles"));
    return () => { alive = false; };
  }, [symbol, timeframe, reload]);

  // reset when the market changes
  useEffect(() => { lastBar.current = null; setTick(null); }, [symbol, timeframe]);

  // live: stream quotes into the forming candle; reload history each new period
  useEffect(() => {
    if (!live) return undefined;
    const step = TF_SECONDS[timeframe] || 3600;
    const ws = marketsService.openStream([symbol], (quotes) => {
      const q = quotes.find((x) => x.symbol === symbol);
      const s = series.current;
      if (!q || !s || !lastBar.current) return;
      const t = Math.floor((q.updated_at || Date.now() / 1000) / step) * step;
      const b = lastBar.current;
      const bar = t > b.time
        ? { time: t, open: b.close, high: Math.max(b.close, q.price), low: Math.min(b.close, q.price), close: q.price }
        : { ...b, high: Math.max(b.high, q.price), low: Math.min(b.low, q.price), close: q.price };
      if (t >= b.time) { s.update(bar); lastBar.current = bar; }
      setTick({ price: q.price, change_pct: q.change_pct });
    });
    const resync = setInterval(() => setReload((n) => n + 1), Math.min(step, 300) * 1000);
    return () => { ws?.close?.(); clearInterval(resync); };
  }, [symbol, timeframe, live]);

  // draw levels and markers
  useEffect(() => {
    const s = series.current;
    if (!s) return;
    lines.current.forEach((l) => s.removePriceLine(l));
    lines.current = levels
      .filter((l) => Number.isFinite(Number(l.price)))
      .map((l) => {
        const st = KIND_STYLE[l.kind] || KIND_STYLE.level;
        return s.createPriceLine({
          price: Number(l.price), color: st.color, lineWidth: st.width,
          lineStyle: st.style, axisLabelVisible: true, title: l.label || l.kind,
        });
      });
    s.setMarkers([...markers].sort((a, b) => a.time - b.time));
  }, [levels, markers]);

  return (
    <div className="vx-levels-chart">
      <div ref={host} />
      <div className="vx-levels-foot">
        {error ? <span className="vx-text-danger">{error}</span> : (
          <span className={`vx-src-badge ${source === "synthetic" ? "sim" : "live"}`}>
            {source === "synthetic" ? "Simulated feed" : source ? `Live data · ${source}` : "Loading…"}
          </span>
        )}
        {tick && (
          <span className="vx-levels-tick">
            <span className="vx-live-dot-sm" aria-hidden="true" /> {tick.price}
            <small className={tick.change_pct >= 0 ? "vx-up" : "vx-down"}>
              {tick.change_pct >= 0 ? " +" : " "}{Number(tick.change_pct).toFixed(2)}%</small>
          </span>
        )}
        <span className="vx-muted">{symbol} · {timeframe}</span>
      </div>
    </div>
  );
}
