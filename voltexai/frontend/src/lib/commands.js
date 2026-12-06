// src/lib/commands.js — the command bar's instant (no-AI) understanding of
// what the trader typed: markets, timeframes, EAs, intents and every page.

export const SYMBOLS = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "USDCAD", "NZDUSD",
  "EURGBP", "EURJPY", "GBPJPY", "AUDJPY", "USDZAR", "USDNGN", "USDKES", "XAUUSD", "XAGUSD",
  "WTIUSD", "XBRUSD", "US30", "NAS100", "SPX500", "GER40", "UK100", "JP225", "BTCUSD",
  "ETHUSD", "SOLUSD", "BNBUSD", "XRPUSD", "AAPL", "MSFT", "NVDA", "TSLA", "AMZN", "META",
  "ES", "NQ", "YM", "GC", "SI", "CL", "NG"];

const ALIASES = {
  GOLD: "XAUUSD", XAU: "XAUUSD", SILVER: "XAGUSD", XAG: "XAGUSD", BTC: "BTCUSD",
  BITCOIN: "BTCUSD", ETH: "ETHUSD", ETHEREUM: "ETHUSD", SOL: "SOLUSD", SOLANA: "SOLUSD",
  XRP: "XRPUSD", OIL: "WTIUSD", WTI: "WTIUSD", USOIL: "WTIUSD", CRUDE: "WTIUSD",
  BRENT: "XBRUSD", DOW: "US30", DJI: "US30", NASDAQ: "NAS100", NAS: "NAS100", NDX: "NAS100",
  US100: "NAS100", SPX: "SPX500", SP500: "SPX500", US500: "SPX500", DAX: "GER40",
  DE40: "GER40", FTSE: "UK100", NIKKEI: "JP225", RAND: "USDZAR", NAIRA: "USDNGN",
  CABLE: "GBPUSD", FIBER: "EURUSD", EURO: "EURUSD", POUND: "GBPUSD", YEN: "USDJPY",
  APPLE: "AAPL", MICROSOFT: "MSFT", NVIDIA: "NVDA", TESLA: "TSLA", AMAZON: "AMZN",
};

// words that look like tickers but are not markets in a sentence
const NOT_SYMBOLS = new Set(["ES", "SI", "CL", "NG", "GC", "YM"]);

export const EAS = [
  { id: "rl-alpha", name: "RL Alpha", words: ["rl alpha", "alpha", "confluence core"] },
  { id: "gold-hydra", name: "Gold Hydra", words: ["gold hydra", "hydra"] },
  { id: "index-reaper", name: "Index Reaper", words: ["index reaper", "reaper"] },
  { id: "fx-sniper", name: "FX Sniper", words: ["fx sniper", "sniper"] },
  { id: "session-surge", name: "Session Surge", words: ["session surge", "surge"] },
  { id: "grid-guardian", name: "Grid Guardian", words: ["grid guardian", "grid"] },
  { id: "crypto-nomad", name: "Crypto Nomad", words: ["crypto nomad", "nomad"] },
  { id: "futures-phantom", name: "Futures Phantom", words: ["futures phantom", "phantom"] },
];

export const PAGES = [
  ["/dashboard", "Command Center", "dashboard home overview kpi"],
  ["/copilot", "AI Copilot", "ai claude assistant chat analyse ask"],
  ["/markets", "Markets", "prices quotes watchlist live board"],
  ["/signals", "Signals", "signals setups trade ideas"],
  ["/pro-signals", "Signals Pro", "vip telegram pro signals mt5"],
  ["/scanner", "Scanner", "scanner scan screener"],
  ["/scanner?mode=arb", "Arbitrage", "arbitrage arb spread venues"],
  ["/patterns", "Chart Patterns", "patterns head shoulders triangle flag double top"],
  ["/topdown", "Top-Down Analysis", "top down htf bias multi timeframe"],
  ["/sentiment", "Sentiment", "sentiment fear greed mood"],
  ["/trade", "Trade Desk", "trade desk order buy sell positions"],
  ["/journal", "Trade Journal", "journal diary log trades history"],
  ["/reconciliation", "Reconciliation", "reconciliation statement exposure"],
  ["/eas", "EA Fleet", "ea fleet robots expert advisor bots automate"],
  ["/strategy-builder", "Strategy Builder", "strategy builder backtest optimise optimize rules"],
  ["/desk", "Trading Desk", "desk trading terminal workspace watchlist ticket trade screen home"],
  ["/autopilot", "Autopilot (coming soon)", "autopilot auto pilot mt5 connect account automated copy managed waitlist"],
  ["/terminal", "AI Terminal", "terminal ai chat"],
  ["/vision", "Chart Vision", "vision screenshot image chart upload"],
  ["/calculators", "Calculators", "calculator lot size pip risk margin"],
  ["/academy", "Academy", "academy learn course lessons education"],
  ["/live", "Live Sessions", "live session stream webinar"],
  ["/community", "Community", "community forum chat traders"],
  ["/competition", "Competition", "competition contest leaderboard"],
  ["/prop-firms", "Prop Firms", "prop firm funded challenge ftmo"],
  ["/brokers", "Brokers", "brokers broker weltrade oanda"],
  ["/aum", "Managed Funds", "aum fund managed account invest"],
  ["/store", "Store", "store shop buy course ea"],
  ["/coin", "Voltex Coin", "coin wallet vxc cashback rewards"],
  ["/pricing", "Pricing & Plans", "pricing plans upgrade subscription billing cost"],
  ["/account", "My Account", "account profile settings subscription billing"],
  ["/kyc", "Identity Verification", "kyc verify identity documents"],
  ["/referrals", "Referrals", "referral invite friends affiliate"],
  ["/resources", "Resources & Calendar", "resources calendar economic news events"],
  ["/products", "Ecosystem", "ecosystem products apps"],
  ["/real-estate", "Real Estate", "real estate property"],
  ["/support", "Support", "support help contact"],
  ["/faq", "FAQ", "faq questions help"],
  ["/risk-disclosure", "Risk Disclosure", "risk disclosure disclaimer"],
  ["/about", "About VoltexAI", "about company team"],
  ["/blog", "Blog", "blog articles"],
  ["/sitemap", "Sitemap", "sitemap all pages"],
].map(([route, label, keywords]) => ({ route, label, keywords }));

const TF_PATTERNS = [
  [/\b(m1|1m|1 ?min(ute)?)\b/, "M1"], [/\b(m5|5m|5 ?min)\b/, "M5"],
  [/\b(m15|15m|15 ?min)\b/, "M15"], [/\b(m30|30m|30 ?min)\b/, "M30"],
  [/\b(h1|1h|1 ?hour|hourly)\b/, "H1"], [/\b(h4|4h|4 ?hour)\b/, "H4"],
  [/\b(d1|1d|daily|day chart)\b/, "D1"],
];

export function findTimeframe(text) {
  const t = text.toLowerCase();
  for (const [re, tf] of TF_PATTERNS) if (re.test(t)) return tf;
  return null;
}

export function findSymbol(text) {
  const compact = text.toUpperCase().replace(/[/\-_]/g, "");
  const words = compact.split(/[^A-Z0-9]+/).filter(Boolean);
  for (const w of words) if (ALIASES[w]) return ALIASES[w];
  for (const w of words) if (SYMBOLS.includes(w) && !NOT_SYMBOLS.has(w)) return w;
  // "eur usd", "gbp jpy"
  for (let i = 0; i < words.length - 1; i += 1) {
    const pair = words[i] + words[i + 1];
    if (SYMBOLS.includes(pair)) return pair;
  }
  return null;
}

export function findEA(text) {
  const t = text.toLowerCase();
  for (const ea of EAS) if (ea.words.some((w) => t.includes(w))) return ea;
  return null;
}

export function findRisk(text) {
  const m = text.match(/(\d+(?:\.\d+)?)\s*%/);
  const v = m ? Number(m[1]) : null;
  return v && v >= 0.1 && v <= 5 ? v : null;
}

const has = (t, re) => re.test(t);

const STOPWORDS = new Set(["my", "me", "the", "a", "an", "of", "on", "for", "to", "in", "is",
  "what", "whats", "show", "open", "go", "please", "now", "and", "with", "at", "this", "run",
  "can", "you", "how", "do", "i", "it", "get", "see", "want"]);

/** Rank page matches for free text. */
export function searchPages(text, limit = 5) {
  const words = text.toLowerCase().split(/\s+/).filter((w) => w.length > 1 && !STOPWORDS.has(w));
  if (!words.length) return [];
  return PAGES.map((p) => {
    const hay = `${p.label} ${p.keywords}`.toLowerCase();
    let score = 0;
    for (const w of words) {
      if (p.label.toLowerCase().startsWith(w)) score += 3;
      else if (hay.includes(w)) score += 2;
    }
    return { ...p, score };
  }).filter((p) => p.score > 0).sort((a, b) => b.score - a.score).slice(0, limit);
}

/**
 * Instant intent parsing. Returns actions, best first. Each action:
 * {kind, label, hint, icon, ...params}. Kinds: route, quote, news, run_fleet,
 * deploy, copilot.
 */
export function parseCommand(raw) {
  const text = raw.trim();
  const t = text.toLowerCase();
  if (!text) return [];
  const ea = findEA(text);
  // don't read "gold" in "Gold Hydra" as the gold market
  const symbol = findSymbol(ea ? ea.words.reduce((s, w) => s.replace(new RegExp(w, "ig"), " "), text) : text);
  const tf = findTimeframe(text);
  const risk = findRisk(text);
  const out = [];
  const q = (params) => new URLSearchParams(Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== null && v !== undefined && v !== ""))).toString();

  const side = has(t, /\b(buy|long|go long)\b/) ? "buy" : has(t, /\b(sell|short|go short)\b/) ? "sell" : null;
  if (side && symbol) {
    const prompt = `Prepare a ${side} trade on ${symbol}${tf ? ` (${tf})` : ""}${risk ? ` risking ${risk}%` : ""}. ` +
      "Check the top-down and liquidity first, then propose it with a stop and target if the evidence supports it.";
    out.push({ kind: "route", icon: side === "buy" ? "▲" : "▼",
      label: `${side === "buy" ? "Buy" : "Sell"} ${symbol}${risk ? ` · ${risk}% risk` : ""}`,
      hint: "Copilot checks it and prepares a proposal you confirm",
      url: `/copilot?${q({ q: prompt, symbol, tf })}` });
  }
  if (has(t, /\b(backtest|back test|test|simulate)\b/)) {
    out.push({ kind: "route", icon: "🧪",
      label: `Backtest ${ea ? ea.name : "a strategy"}${symbol ? ` on ${symbol}` : ""}${tf ? ` ${tf}` : ""}`,
      hint: "Strategy Builder", url: `/strategy-builder?${q({ ea: ea?.id, symbol, tf, run: ea ? 1 : null })}` });
  }
  if (ea && has(t, /\b(deploy|activate|start|turn on|launch)\b/)) {
    out.push({ kind: "deploy", icon: "🚀", ea, label: `Deploy ${ea.name} to my fleet`,
      hint: "Paper/practice account · press Enter twice to confirm", confirm: true });
  }
  if (has(t, /\b(run|execute|cycle)\b.*\b(fleet|eas?|robots?|bots?)\b/)) {
    out.push({ kind: "run_fleet", icon: "🛰", label: "Run my EA fleet now",
      hint: "Acts on closed bars · press Enter twice to confirm", confirm: true });
  }
  if (symbol && has(t, /(top.?down|\bbias\b|\bhtf\b|multi.?timeframe)/)) {
    const mode = has(t, /intra|\bh4\b|4h|15m|m15|scalp/) ? "intraday" : "day";
    out.push({ kind: "route", icon: "🧭", label: `Top-down ${symbol} (${mode === "day" ? "D1 → H1" : "H4 → M15"})`,
      hint: "Top-Down Analysis", url: `/topdown?${q({ symbol, mode })}` });
  }
  if (has(t, /pattern/)) {
    out.push({ kind: "route", icon: "📐", label: `Chart patterns${symbol ? ` · ${symbol}` : ""}${tf ? ` ${tf}` : ""}`,
      hint: "Chart Patterns", url: `/patterns?${q({ symbol, tf })}` });
  }
  if (symbol && has(t, /(price|quote|how much|trading at|where is|rate)/)) {
    out.push({ kind: "quote", icon: "💲", symbol, label: `Live price of ${symbol}`, hint: "Shows here" });
  }
  if (has(t, /\b(news|calendar|nfp|cpi|fomc|events?|economic)\b/)) {
    out.push({ kind: "news", icon: "📰", label: "Upcoming high-impact news", hint: "Shows here" });
  }
  if (symbol && (has(t, /\b(chart|show|open|view|plot|tradingview)\b/) || tf)) {
    out.push({ kind: "route", icon: "📈", label: `Chart ${symbol}${tf ? ` ${tf}` : ""}`,
      hint: "TradingView + VoltexAI levels", url: `/copilot?${q({ symbol, tf })}` });
  }
  if (has(t, /\b(scan|screen|best setups?|opportunit)/)) {
    out.push({ kind: "route", icon: "⚡", label: `Scan for the best setups${tf ? ` on ${tf}` : ""}`,
      hint: "Copilot runs the setup scan",
      url: `/copilot?${q({ q: `Scan for A-grade setups${tf ? ` on ${tf}` : " on H1"} and explain the best one.` })}` });
  }
  if (symbol && !out.some((a) => a.kind === "quote")) {
    if (!out.length) {
      out.push({ kind: "route", icon: "📈", label: `Chart ${symbol}`, hint: "TradingView + VoltexAI levels",
        url: `/copilot?${q({ symbol, tf })}` });
      out.push({ kind: "route", icon: "🧭", label: `Top-down ${symbol}`, hint: "Top-Down Analysis",
        url: `/topdown?${q({ symbol })}` });
    }
    out.push({ kind: "quote", icon: "💲", symbol, label: `Live price of ${symbol}`, hint: "Shows here" });
  }
  for (const p of searchPages(text, out.length ? 3 : 5)) {
    out.push({ kind: "route", icon: "↗", label: p.label, hint: p.route, url: p.route });
  }
  out.push({ kind: "route", icon: "✨", label: `Ask the Copilot: “${text.slice(0, 70)}”`,
    hint: "Claude answers with live tools", url: `/copilot?${q({ q: text, symbol, tf })}` });
  return out;
}

/** Turn a server-side (Claude) action into a runnable command-bar action. */
export function fromAiAction(a, text) {
  const q = (params) => new URLSearchParams(Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== null && v !== undefined && v !== ""))).toString();
  const ea = EAS.find((e) => e.id === a.ea_id);
  const base = { icon: "✨", hint: a.explanation || "Interpreted by Claude" };
  switch (a.intent) {
    case "navigate": return { ...base, kind: "route", label: `Open ${PAGES.find((p) => p.route === a.route)?.label || a.route}`, url: a.route };
    case "chart": return { ...base, kind: "route", label: `Chart ${a.symbol}${a.timeframe ? ` ${a.timeframe}` : ""}`, url: `/copilot?${q({ symbol: a.symbol, tf: a.timeframe })}` };
    case "topdown": return { ...base, kind: "route", label: `Top-down ${a.symbol}`, url: `/topdown?${q({ symbol: a.symbol, mode: a.mode })}` };
    case "patterns": return { ...base, kind: "route", label: `Chart patterns · ${a.symbol}`, url: `/patterns?${q({ symbol: a.symbol, tf: a.timeframe })}` };
    case "backtest": return { ...base, kind: "route", label: `Backtest ${ea?.name || "strategy"}`, url: `/strategy-builder?${q({ ea: a.ea_id, symbol: a.symbol, tf: a.timeframe, run: 1 })}` };
    case "deploy": return { ...base, kind: "deploy", ea, label: `Deploy ${ea?.name} to my fleet`, confirm: true };
    case "trade": return { ...base, kind: "route", label: `${a.side === "sell" ? "Sell" : "Buy"} ${a.symbol}`,
      url: `/copilot?${q({ q: `Prepare a ${a.side || "trade"} on ${a.symbol}${a.risk_percent ? ` risking ${a.risk_percent}%` : ""}. Check the evidence first, then propose it with a stop and target if it holds up.`, symbol: a.symbol })}` };
    case "quote": return { ...base, kind: "quote", symbol: a.symbol, label: `Live price of ${a.symbol}` };
    case "news": return { ...base, kind: "news", label: "Upcoming high-impact news" };
    case "run_fleet": return { ...base, kind: "run_fleet", label: "Run my EA fleet now", confirm: true };
    case "ask_copilot": return { ...base, kind: "route", label: `Ask the Copilot: “${(a.question || text).slice(0, 70)}”`, url: `/copilot?${q({ q: a.question || text })}` };
    default: return { ...base, kind: "route", label: `Ask the Copilot: “${text.slice(0, 70)}”`, url: `/copilot?${q({ q: text })}` };
  }
}
