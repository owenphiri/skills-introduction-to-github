// src/components/TradingViewChart.jsx — embedded TradingView Advanced Chart
// (real exchange data, TradingView drawing tools and indicators).
import { useEffect, useId, useState } from "react";
import { loadTradingView, tvInterval, tvSymbol, STUDY_PRESETS } from "../lib/tradingview";

export function TradingViewChart({
  symbol, timeframe = "H1", preset = "trend", height = 520, compact = false, onError,
}) {
  const id = `tv_${useId().replace(/[^a-zA-Z0-9]/g, "")}`;
  const [error, setError] = useState("");
  const ticker = tvSymbol(symbol);

  useEffect(() => {
    if (!ticker) return undefined;
    let cancelled = false;
    setError("");
    loadTradingView()
      .then((TV) => {
        if (cancelled || !document.getElementById(id)) return;
        document.getElementById(id).innerHTML = "";
        // eslint-disable-next-line no-new
        new TV.widget({
          container_id: id,
          symbol: ticker,
          interval: tvInterval(timeframe),
          autosize: true,
          timezone: "Etc/UTC",
          theme: "dark",
          style: "1",
          locale: "en",
          toolbar_bg: "#0a0e1a",
          enable_publishing: false,
          allow_symbol_change: !compact,
          hide_side_toolbar: compact,
          hide_top_toolbar: compact,
          withdateranges: !compact,
          details: false,
          save_image: false,
          studies: (STUDY_PRESETS[preset] || STUDY_PRESETS.trend).studies,
        });
      })
      .catch((e) => {
        if (cancelled) return;
        setError(e.message);
        onError?.(e);
      });
    return () => { cancelled = true; };
  }, [id, ticker, timeframe, preset, compact]);

  if (!ticker) {
    return (
      <div className="vx-tv-empty" style={{ height }}>
        TradingView has no feed for {symbol}. Use the VoltexAI levels chart for this market.
      </div>
    );
  }
  return (
    <div className="vx-tv-wrap" style={{ height }}>
      {error ? <div className="vx-tv-empty">{error}</div> : <div id={id} className="vx-tv-host" />}
    </div>
  );
}
