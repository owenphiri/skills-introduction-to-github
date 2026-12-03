// src/lib/tradingview.js — map VoltexAI symbols/timeframes to TradingView and
// load TradingView's embed script (s3.tradingview.com/tv.js) exactly once.

// VoltexAI symbol -> TradingView ticker. Index CFDs map to the cash index and
// crypto to the Binance USDT pair, which TradingView's free embed always carries.
const TV_SYMBOLS = {
  EURUSD: "OANDA:EURUSD", GBPUSD: "OANDA:GBPUSD", USDJPY: "OANDA:USDJPY",
  USDCHF: "OANDA:USDCHF", AUDUSD: "OANDA:AUDUSD", USDCAD: "OANDA:USDCAD",
  NZDUSD: "OANDA:NZDUSD", EURGBP: "OANDA:EURGBP", EURJPY: "OANDA:EURJPY",
  GBPJPY: "OANDA:GBPJPY", AUDJPY: "OANDA:AUDJPY", USDZAR: "OANDA:USDZAR",
  USDNGN: "FX_IDC:USDNGN", USDKES: "FX_IDC:USDKES",
  XAUUSD: "OANDA:XAUUSD", XAGUSD: "OANDA:XAGUSD",
  WTIUSD: "TVC:USOIL", XBRUSD: "TVC:UKOIL",
  US30: "TVC:DJI", NAS100: "NASDAQ:NDX", SPX500: "SP:SPX", GER40: "XETR:DAX",
  UK100: "TVC:UKX", JP225: "TVC:NI225",
  BTCUSD: "BINANCE:BTCUSDT", ETHUSD: "BINANCE:ETHUSDT", SOLUSD: "BINANCE:SOLUSDT",
  BNBUSD: "BINANCE:BNBUSDT", XRPUSD: "BINANCE:XRPUSDT",
  AAPL: "NASDAQ:AAPL", MSFT: "NASDAQ:MSFT", NVDA: "NASDAQ:NVDA",
  TSLA: "NASDAQ:TSLA", AMZN: "NASDAQ:AMZN", META: "NASDAQ:META",
  ES: "CME_MINI:ES1!", NQ: "CME_MINI:NQ1!", YM: "CBOT_MINI:YM1!",
  GC: "COMEX:GC1!", SI: "COMEX:SI1!", CL: "NYMEX:CL1!", NG: "NYMEX:NG1!",
  "6E": "CME:6E1!",
};

const TV_INTERVALS = { M1: "1", M5: "5", M15: "15", M30: "30", H1: "60", H4: "240", D1: "D" };

export const TIMEFRAMES = ["M5", "M15", "H1", "H4", "D1"];

// Indicator sets for the TradingView chart, one per way of reading the market.
export const STUDY_PRESETS = {
  trend: { label: "Trend", studies: ["MAExp@tv-basicstudies", "MACD@tv-basicstudies"] },
  momentum: { label: "Momentum", studies: ["RSI@tv-basicstudies", "MACD@tv-basicstudies"] },
  volatility: { label: "Volatility", studies: ["BB@tv-basicstudies", "ATR@tv-basicstudies"] },
  structure: { label: "Structure", studies: ["PivotPointsStandard@tv-basicstudies", "Volume@tv-basicstudies"] },
};

/** TradingView ticker for a VoltexAI symbol, or null (e.g. Deriv synthetics). */
export function tvSymbol(symbol) {
  return TV_SYMBOLS[(symbol || "").toUpperCase()] || null;
}

export function tvInterval(tf) {
  return TV_INTERVALS[(tf || "").toUpperCase()] || "60";
}

let loader = null;

/** Resolve to window.TradingView, injecting tv.js on first use. */
export function loadTradingView() {
  if (typeof window === "undefined") return Promise.reject(new Error("no window"));
  if (window.TradingView) return Promise.resolve(window.TradingView);
  if (!loader) {
    loader = new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = "https://s3.tradingview.com/tv.js";
      s.async = true;
      s.onload = () => (window.TradingView ? resolve(window.TradingView)
        : reject(new Error("TradingView did not initialise")));
      s.onerror = () => { loader = null; reject(new Error("Could not load TradingView")); };
      document.head.appendChild(s);
    });
  }
  return loader;
}
