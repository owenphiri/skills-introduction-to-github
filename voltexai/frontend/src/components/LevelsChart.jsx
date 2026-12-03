// src/components/LevelsChart.jsx — VoltexAI levels on the candles the engines
// analysed, drawn with TradingView's open-source Lightweight Charts library.
import { useEffect, useRef, useState } from "react";
import { createChart, CrosshairMode, LineStyle } from "lightweight-charts";
import { copilotService } from "../services/copilot";

const KIND_STYLE = {
  entry: { color: "#60a5fa", width: 2, style: LineStyle.Solid },
  sl: { color: "#ef4444", width: 2, style: LineStyle.Solid },
  tp: { color: "#22c55e", width: 1, style: LineStyle.Solid },
  liquidity: { color: "#f59e0b", width: 1, style: LineStyle.Dashed },
  level: { color: "#a1a1aa", width: 1, style: LineStyle.Dotted },
};

export function LevelsChart({ symbol, timeframe = "H1", levels = [], markers = [], height = 520 }) {
  const host = useRef(null);
  const chart = useRef(null);
  const series = useRef(null);
  const lines = useRef([]);
  const [source, setSource] = useState("");
  const [error, setError] = useState("");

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
        series.current.setData(r.candles);
        setSource(r.data_source);
        chart.current?.timeScale().fitContent();
      })
      .catch((e) => alive && setError(e.message || "Could not load candles"));
    return () => { alive = false; };
  }, [symbol, timeframe]);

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
        <span className="vx-muted">{symbol} · {timeframe}</span>
      </div>
    </div>
  );
}
