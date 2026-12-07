// src/components/TvMiniQuote.jsx — TradingView's own mini price widget for one
// market, so visitors can compare VoltexAI's analysis with TradingView's feed.
import { useEffect, useRef } from "react";
import { tvSymbol } from "../lib/tradingview";

export function TvMiniQuote({ symbol, height = 150 }) {
  const host = useRef(null);
  const tv = tvSymbol(symbol);

  useEffect(() => {
    const el = host.current;
    if (!el || !tv) return undefined;
    el.innerHTML = '<div class="tradingview-widget-container__widget"></div>';
    const s = document.createElement("script");
    s.src = "https://s3.tradingview.com/external-embedding/embed-widget-mini-symbol-overview.js";
    s.async = true;
    s.innerHTML = JSON.stringify({
      symbol: tv, width: "100%", height, locale: "en", dateRange: "1D",
      colorTheme: "dark", isTransparent: true, autosize: false, largeChartUrl: "",
    });
    el.appendChild(s);
    return () => { el.innerHTML = ""; };
  }, [tv, height]);

  if (!tv) return null;
  return <div ref={host} className="tradingview-widget-container vx-tv-mini" style={{ height }} />;
}
