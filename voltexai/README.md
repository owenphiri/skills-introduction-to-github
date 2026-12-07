# ⚡ VoltexAI — Africa's AI Trading Terminal & Managed-Alpha Platform

**By PrimeAxis ICT Trade & Solutions Ltd · Methodology by Owens Forex Academy (OFA)**
_Trade Smart · Trade Safe · Trade Consistently._

**Live:** https://voltexai.vercel.app · **API:** https://voltexai-api.onrender.com/docs

---

## 1. The concept

Most retail traders lose money for three reasons: they trade without a plan, they
size positions by emotion, and they have no honest record of what works. VoltexAI
puts the tools that address those three problems in one place, priced and paid for
in a way that works for African traders.

The platform is built on four ideas:

1. **Rules before opinions.** Signals come from a deterministic engine (trend,
   momentum, volatility and market structure), each with a stop, targets and a
   quality grade. The AI explains a signal that has already been computed; it never
   invents price levels.
2. **Safe by default.** Every account starts on a built-in paper broker with
   simulated money. Real execution only happens when the operator deliberately
   configures a broker, and a demo environment is the default even then.
3. **Honest numbers.** Win rates are computed from closed trades, backtests are
   stamped when they ran on synthetic data, and fund figures are labelled as
   illustrative. Nothing in the product promises a profit.
4. **Africa-first access.** Mobile money (MTN MoMo, Airtel Money, M-Pesa) sits
   beside cards, prices show in local currency, and the web app installs to a phone
   and keeps an offline shell.
5. **AI proposes, you decide.** The Claude-powered Copilot reads real candles,
   runs the platform's own analysis tools and drafts a trade with a stop, target
   and risk check. Nothing is sent to a broker until you press Confirm.

VoltexAI is technology and education. It is not personalised investment advice.
See the [disclaimer](#13-disclaimer).

---

## 2. What it does

| Area | What you get |
|---|---|
| 🌐 **Live 3D market stage** | On the home page: a 3D gold bar carrying the live XAUUSD price, a 3D candle ribbon, and 3D bars for metals, commodities, crypto and indices that follow live % moves, with VoltexAI Deep Analysis drawn into the scene |
| 🔐 **Accounts** | Email-confirmed sign-up, password reset, and a site that waits for a sleeping API instead of failing |
| 🖥️ **Trading Desk** | `/desk`, the home screen after login: live watchlist, TradingView chart with engine levels, the engine's signal for the selected market, a ticket that sizes each trade from your risk % and stop, open positions with live P&L, and the news clock |
| 🤖 **AI Copilot** | Claude agent at `/copilot` with 15 tools: live snapshot, price history, technical signal, top-down, chart patterns, liquidity, setup scan, sentiment, calendar, account, positions, position size, chart drawing and trade proposals. Streams its reasoning and each tool call; every trade needs your confirmation |
| 📊 **TradingView charts** | A chart panel on every analysis page (Desk, Signals, Pro Signals, Scanner, Markets, Sentiment, Trade, Dashboard, Top-Down, Patterns, Copilot). It has three views: TradingView's live chart, a two-timeframe top-down view, and a live-updating chart with the engine's entry, stop and targets |
| 🚀 **Autopilot (coming soon)** | MT5 waitlist page with the live VIP signal track record and its safety rails |
| 🛠️ **Strategy Builder** | Build a rule-based strategy without code, backtest it on candles with costs, check in-sample against out-of-sample, and run a walk-forward optimizer that warns about overfitting |
| 🚀 **EA Fleet** | Eight working Expert Advisor strategies. Backtest any of them in the browser, deploy it to paper with one click, pause, resume or close it, and see its trades |
| ⌨️ **Command bar** | Press Ctrl+K (⌘K on Mac) anywhere and type plain English: "top-down gold intraday", "backtest FX Sniper on GBPUSD", "buy EURUSD risk 1%". Claude interprets anything the instant parser can't |
| 🧠 **AI Terminal** | Claude chat with four modes (Terminal, Analysis, Signals, Academy), chart-image analysis, saved conversations, daily quota by plan |
| 📈 **Live markets** | 35 instruments across forex, metals, energy, indices, crypto and US stocks, over REST and WebSocket. Real feeds via Twelve Data, Finnhub or Alpha Vantage, OANDA bid/ask streaming for forex and metals, and a simulated fallback when no key is set |
| ⚡ **Signals** | Ranked, risk-bracketed setups with an A+ to C grade and a plain-language rationale. VIP Pro Signals reach Telegram channels and the in-app feed |
| 🌊 **ICT liquidity engine** | Maps liquidity pools, premium and discount zones and sweep-then-reversal setups around news events, with a walk-forward backtest of the score |
| 🔀 **Arbitrage scanner** | Fee-aware cross-venue spread scanner with a paper executor |
| 🧩 **Chart patterns & top-down** | Pattern library with multi-timeframe confluence, top-down analysis, sentiment board |
| 💹 **Trade execution** | One-click orders from a signal. Paper broker by default; OANDA (forex, metals, indices, energy) and Alpaca (stocks, crypto) when configured; a router that sends each order to the right venue |
| 🤖 **MT5 Expert Advisor** | `mt5/VoltexAI_EA.mq5` pulls Pro Signals and places risk-sized positions in MetaTrader 5 |
| 📓 **Journal & reconciliation** | Trade journal with heatmap and calendar; cross-venue statement of cash, equity, exposure and discrepancies |
| 🏦 **Directories** | Prop firms and regulated brokers compared on rules, payouts, funding methods and spreads |
| 💼 **Managed AUM** | Investor pitch deck, model equity curve, mandates and enquiry capture |
| 💳 **Payments** | Stripe (cards) and Flutterwave (mobile money and local cards), four billing periods, a one-time Store, branded receipts |
| 🪙 **Voltex Coin** | Cashback on purchases, redeemable for up to 30% off a checkout |
| ✉️ **Mailing & consent** | Newsletter signup, weekly digest, transactional email, cookie-consent banner |
| 👥 **Growth** | Referrals, community, competitions, white-label tenants, admin analytics |
| 🔌 **MCP server** | 19 tools that let Claude Desktop or any MCP client read markets, run the analysis engine and trade a paper book behind a risk layer, over stdio or HTTP |
| 📱 **Web + mobile** | Installable PWA and an Expo (React Native) app on the same API |

The platform runs with no external keys: markets, signals, directories, the
Strategy Builder, the EA Fleet and paper trading all work on first start. Keys
switch on the AI, real data, payments, email and live brokers.

---

## 3. Features in depth

### 3.1 AI Copilot

Open **Copilot** in the menu and ask a question such as "Top-down on XAUUSD, then
find me a setup." The Copilot is a Claude agent that works in rounds:

1. It decides which tools it needs and calls them. You see each call and its
   result as it happens, along with a short summary of its reasoning.
2. Tools run on real candles from Twelve Data or Alpha Vantage when a key is set.
   Every result says where its data came from (`data_source`), and a simulated feed
   is labelled as simulated.
3. It can draw levels on a chart and open the matching TradingView chart.
4. If a trade makes sense, it calls `propose_trade`. The backend sizes the position
   from your risk percentage, caps it to your buying power, runs a checklist (stop
   on the right side, reward-to-risk, risk limit, news nearby) and stores a
   **proposal**. The proposal expires after 15 minutes.
5. You press **Confirm** or **Reject**. Only Confirm sends an order to the broker
   set by `BROKER`, with the stop and target attached.

The agent stops after 8 tool rounds, never risks more than `COPILOT_MAX_RISK_PCT`
per trade (default 2%), and can be limited to analysis only with
`COPILOT_EXECUTION_ENABLED=false`. Server-side model fallbacks keep it answering
when the main model is busy.

### 3.2 Strategy Builder and backtester

**Strategy Builder** turns a set of rules into a strategy you can test. A strategy
is a small JSON spec: up to eight entry conditions built from price and indicators (EMA, SMA, RSI,
MACD, ATR, Bollinger bands, Donchian breakout levels and the VoltexAI confluence
score), optional session filters, a stop in ATR multiples, a target in multiples of
risk (R), and optional trailing-stop and time exits.

The backtester is built to avoid flattering itself:

- **No lookahead.** A signal on one bar is filled at the next bar's open.
- **Worst case on ambiguous bars.** If a bar touches both the stop and the target,
  the stop counts first.
- **Costs included.** Spread, commission and slippage are applied to every trade.
- **In-sample versus out-of-sample.** Results are split so you can see whether the
  edge survives on data the strategy wasn't tuned on.
- **Walk-forward optimizer.** It tunes parameters on one window, tests them on the
  next, and warns when in-sample results are much better than out-of-sample.

Reports show the equity curve, drawdown, win rate, profit factor, expectancy and the
trade list. Save strategies to your account and deploy them to the fleet.

### 3.3 EA Fleet

The EA catalogue holds eight strategies, each a real spec the engine runs:

| EA | Market | Engine |
|---|---|---|
| RL Alpha — confluence core | EURUSD H1 | Six-factor confluence score |
| Gold Hydra — 3-head ensemble | XAUUSD M15 | Breakout, mean reversion and trend heads on gold |
| Index Reaper — NY killzone breakout | NAS100 M15 | New York open breakout of the prior range |
| FX Sniper — trend pullback | EURUSD H1 | 50/200 EMA trend with an RSI pullback entry |
| Session Surge — open breakout | GBPUSD M15 | London and New York open breakouts |
| Grid Guardian — capped grid | EURUSD H1 | Mean-reversion grid with a hard cap |
| Crypto Nomad — trend rider | BTCUSD H4 | EMA crossover in the 200 EMA direction |
| Futures Phantom — momentum | NQ M15 | Momentum breakouts with confluence |

From the **EA Fleet** page you can backtest any EA on any symbol and timeframe,
deploy it with one click, and manage your deployments. The fleet runner applies the
same rules as the backtester to each newly closed bar, places orders with a stop and
target, and records every fleet trade.

The fleet trades on paper. It refuses live brokers unless the operator sets
`FLEET_ALLOW_LIVE=true`. Each user can run up to `FLEET_MAX_DEPLOYMENTS` (default 10).
To run it on a schedule, create a Render cron job:

```bash
cd voltexai && python -m scripts.run_fleet      # every 5 minutes covers M15 and slower
```

You can also run it on demand with **Run fleet** or the command "run my fleet".

> Backtests on the simulated feed test the logic, not the market. Without a data
> key the feed is random, so the EAs show losses there; that is expected. Judge an
> EA only on real-data backtests, then on a demo account.

### 3.4 Command bar

Press **Ctrl+K** (**⌘K** on Mac) or the ⌘K button in the menu. The command bar
reaches every part of the platform:

| Type | It does |
|---|---|
| `top-down gold intraday` | Opens Top-Down for XAUUSD in intraday mode |
| `chart EURUSD 4h` | Opens the TradingView chart with VoltexAI levels for that symbol and timeframe |
| `backtest FX Sniper on GBPUSD` | Opens the EA backtest with those settings |
| `price of BTC` | Shows a quote inline |
| `news this week` | Lists high-impact events inline |
| `buy EURUSD risk 1%` | Hands the trade to the Copilot to draft a proposal |
| `deploy Gold Hydra` · `run my fleet` | Fleet actions; both ask for a second Enter |
| `pricing` · `journal` · `account` | Jumps to any page |

Common commands are parsed instantly in the browser. For anything else, press Tab
or choose "Interpret with AI": Claude maps your words to one of the same actions
(one AI call). The command bar never places a trade directly; trades always go
through the Copilot for confirmation.

### 3.5 Connect Claude: hosted MCP server

The API serves an MCP server at **`https://<api>/mcp`** (streamable HTTP). Each
trader creates a personal access token under **Account → Connect Claude (MCP)**
and connects their own client to their own account:

```bash
claude mcp add --transport http voltexai https://<api>/mcp \
  --header "Authorization: Bearer vxm_..."
```

It exposes the Copilot's tools (live snapshot, price history, technical signal,
top-down, patterns, confluence, liquidity, setup scan, sentiment, calendar,
account, positions, position size, `propose_trade`) plus `list_trade_proposals`,
`confirm_trade` and `reject_trade`: 17 in all. Trading is the same two steps as
in the Copilot. `confirm_trade` runs the Copilot's checks (plan, expiry, KYC, risk
cap). On a live-money broker it is refused unless the operator sets
`HOSTED_MCP_ALLOW_LIVE=true`. Only a hash of each token is stored, and revoking a
token cuts the client off at once. `GET /api/mcp/info` lists the tools.

### 3.6 Fleet daily review and AI-written emails

The engine trades; Claude explains. `GET /api/fleet/review` (the **Daily review**
panel on the EA Fleet page) gathers the last 24 hours of a trader's fleet trades
and computes risk flags in code: a losing streak, a day at or below -3R, a
deployment that stopped running, a live broker, simulated prices. Claude then
writes a short plain-English summary of exactly those numbers. It is told not to
invent figures, forecast markets or promise profit. Without an Anthropic key, or
once the daily AI quota is used, the panel shows a plain summary instead.

Two emails use the same writer:

- **Daily fleet review**: `python -m scripts.send_fleet_reviews` emails each trader
  with deployments their review, only on days a trade closed or a flag was raised.
- **Weekly digest**: the opening paragraph is written by Claude from the week's
  setups, event calendar and market mood; the default line is used without a key.

### 3.7 Trading Desk and live charts

**`/desk`** is the home screen after login. One page holds:

- **Watchlist:** streaming quotes. A green marker means a live price, amber
  means simulated. You can add and remove markets.
- **Chart panel:** TradingView, top-down or engine levels.
- **The engine's signal** for the market and timeframe, with *Load into ticket*.
- **Order ticket:** set a stop and a risk percentage, and the desk works out the
  size, the amount at risk and the reward-to-risk. It refuses an order with no
  stop, or with the stop on the wrong side of the price.
- **Open positions:** live P&L, the stop and target, and a close button.
- **News clock:** upcoming high-impact news.

Every signal card on Signals, Pro Signals and Scanner has **📈 Chart** and
**Take this signal**. Take this signal opens the Trade Desk with the side, stop
and target filled in.

**Stops and targets are enforced on paper.** The order API accepts
`stop_loss` and `take_profit`. The paper broker closes a position when either
level is reached, at the current price, so a gap fills at the worse price. It
rejects levels on the wrong side of the entry. OANDA and Alpaca attach them to
the order. EA Fleet orders keep managing their own exits.

**Where prices come from:**

| Data | Source |
|---|---|
| TradingView charts | TradingView's own live feed, for every market, with no key |
| Crypto (BTC, ETH, SOL, BNB, XRP) | Live from Binance public market data (`data-api.binance.vision`), with no key |
| Forex, metals, indices, stocks | Twelve Data, then Alpha Vantage, when a key is set; otherwise simulated and labelled |

The engine's chart pushes each quote into the candle that is still forming, so
it moves with the market. Every analysis result carries `data_source`, so a
simulated number is never shown as live.

### 3.8 Live 3D market stage and VoltexAI Deep Analysis

The home page opens with a Three.js scene fed by live data:

- **Gold:** a polished gold bar with the live XAU/USD price and today's change.
  Gold dust drifts up when gold is up on the day and falls, turning red, when
  it's down.
- **Candle ribbon:** the focused market's last 44 hourly candles in 3D. The
  newest candle moves with every price tick.
- **3D bars:** Gold & Metals, Commodities, Crypto and Indices. Height is today's
  % move, colour is the direction. Groups rotate every 7 seconds or can be
  picked from the tabs. Click a bar to analyse that market.
- **VoltexAI Deep Analysis:** a panel and in-scene levels from
  `GET /api/signals/deep/{symbol}`, cached for a minute. It shows the top-down
  verdict and grade, the higher-timeframe bias and entry timeframe, entry, stop
  and targets, the range zone and equilibrium, the liquidity draw, the latest
  sweep and the session. Entry, stop, TP1-TP3, equilibrium and buy- and
  sell-side liquidity are drawn as glowing lines across the ribbon.
- **TradingView beside it:** TradingView's own mini price widget for the same
  market, so the two feeds can be compared. Crypto comes from Binance on both
  sides. For gold and forex, the TradingView charts use OANDA. Set the OANDA
  practice variables (section 8) and the backend streams the same OANDA prices.

Three.js (about 130 kB compressed) loads after the page. The scene pauses when
off-screen or when the tab is hidden, and respects *reduced motion*. Phones get
a stacked portrait layout, and browsers without WebGL get simple 2D bars.

### 3.9 Autopilot (coming soon)

`/autopilot` describes the coming MT5 Autopilot. The trader connects an MT5
account, picks a mandate and a risk level, and the engine trades with a stop and
target on every order. Claude reviews the trades but never places them. There is
a kill switch.

The page has a waitlist and shows the **live** VIP signal track record from
closed signals: count, win rate, profit factor and net R. Below 30 closed
signals it warns that the sample is too small to judge.

### 3.10 Real numbers only

Every public counter comes from the database (`services/platform_stats.py`):
registered traders, countries, sign-ups this week, closed VIP signals and their
win rate. That covers the pop-up, the Pricing trust line, the live trader
counter, the company page and the stats tiles. The activity notifications show
only real events from the last 14 days: sign-ups by country, competition
entries and closed VIP signals. They never show a trader's name, and they show
nothing when nothing has happened. There are no seeded or auto-incrementing
figures.

### 3.11 Standalone MCP server

`mcp_server/` is a separate server for running locally (stdio) against a demo
broker account:

| Group | Tools |
|---|---|
| Market data | `list_symbols`, `get_quote`, `get_quotes`, `get_candles` |
| Account | `get_account`, `list_positions`, `get_account_summary` |
| Paper trading | `place_order`, `close_position`, `get_risk_status` |
| Analysis | `top_down_analysis`, `technical_signal`, `chart_pattern`, `pattern_confluence`, `liquidity_assessment`, `scan_setups`, `position_size`, `market_sentiment`, `economic_calendar` |

Orders go only to a paper book and pass a risk layer the agent cannot change
(`MCP_MAX_ORDER_SIZE`, `MCP_MAX_OPEN_POSITIONS`, `MCP_MAX_DAILY_LOSS`,
`MCP_SYMBOL_ALLOWLIST`, `MCP_KILL_SWITCH`). It runs over stdio by default; set
`MCP_TRANSPORT=streamable-http` to serve it over HTTP. Setup:
[mcp_server/README.md](mcp_server/README.md).

---

## 4. How it fits together

```
 Browser / PWA / Expo app
          │  HTTPS + WebSocket
          ▼
 React + Vite frontend ──────────►  Vercel
          │  VITE_API_URL
          ▼
 FastAPI backend (Python) ───────►  Render
   ├─ JWT auth, plan gates, rate limits
   ├─ signal engine · liquidity · arbitrage · patterns
   ├─ Copilot agent (15 tools) · trade proposals
   ├─ strategy engine · backtester · walk-forward · EA fleet runner
   ├─ execution router ──► paper │ OANDA │ Alpaca
   ├─ market data ───────► Twelve Data │ Finnhub │ Alpha Vantage │ simulated
   ├─ Claude (Anthropic API): Copilot · Terminal · command bar
   ├─ Stripe + Flutterwave (checkout and webhooks)
   └─ email (console │ SMTP │ Resend) · Telegram bot
          │  SQLAlchemy
          ▼
 Postgres ───────────────────────►  Supabase (SQLite in development)
```

The frontend never talks to the database. Every request goes through the API,
which checks the user's token and plan.

```
voltexai/
├── backend/         FastAPI app: routes · services · models · middleware · tests
├── frontend/        React + Vite single-page app and PWA
├── mobile/          Expo / React Native app
├── mt5/             MetaTrader 5 Expert Advisor
├── mcp_server/      MCP server: market data, analysis, paper orders behind a risk layer
├── supabase/        schema.sql and connection guide
├── scripts/         run_fleet.py (EA fleet cron), send_digest.py (weekly email), deriv_smoke.py
├── docs/            Deployment, API, trading, webhooks, market data, pitch deck
├── docker-compose.yml   api + web + Postgres in one command
└── render.yaml      Render blueprint
```

---

## 5. Run it locally

**Backend** (Python 3.11 or 3.12)

```bash
cd voltexai/backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # set JWT_SECRET; everything else is optional
cd ..                           # run from voltexai/ so `backend` is importable
uvicorn backend.main:app --reload --port 8000
# API docs → http://localhost:8000/docs
```

**Frontend** (Node 20)

```bash
cd voltexai/frontend
npm install
cp .env.example .env.local      # VITE_API_URL=http://localhost:8000
npm run dev
# App → http://localhost:5173
```

**Everything with Docker**

```bash
cd voltexai && docker compose up --build    # web :8080 · api :8000 · Postgres
```

**Mobile**

```bash
cd voltexai/mobile && npm install && npx expo start
```

**Tests**

```bash
cd voltexai/backend && pip install -r requirements-dev.txt
cd .. && pytest                 # 368 tests
cd frontend && npm run build    # production build check
```

---

## 6. Deploy to production

The production setup is **Vercel** (web), **Render** (API) and **Supabase**
(database). Do the steps in this order.

### Step 1 — Database on Supabase

1. Create a project at supabase.com.
2. Copy the connection string from Project Settings → Database. Use the session
   pooler or direct connection on port `5432`.
3. Keep it for step 2 as `DATABASE_URL`. Tables are created on first start.
   `supabase/schema.sql` also locks the public data API with deny-all row security.

Details: [supabase/README.md](supabase/README.md).

### Step 2 — API on Render

1. New → Web Service → connect this repository, branch `main`.
2. Build command: `pip install -r voltexai/backend/requirements.txt`
3. Start command: `cd voltexai && uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
4. Health check path: `/health`
5. Add the environment variables from [section 7](#7-environment-variables). The
   minimum is `ENVIRONMENT=production`, `DATABASE_URL`, `JWT_SECRET`,
   `FRONTEND_URL` and `CORS_ORIGINS`.

`render.yaml` describes the same service as a blueprint if you prefer one click.

The free Render instance sleeps when idle and wipes local disk on every deploy. Use
a paid instance for live streaming, and never run production on the SQLite default.

### Step 3 — Web on Vercel

1. New Project → import this repository.
2. Root directory: `voltexai/frontend`. Vercel detects Vite.
3. Set `VITE_API_URL` to the Render URL, plus `VITE_STRIPE_PUBLISHABLE_KEY` and
   `VITE_FLW_PUBLIC_KEY` if you take payments.
4. Deploy. Every push to `main` redeploys.

### Step 4 — Custom domain

1. Add the domain to the Vercel project and follow its DNS instructions.
2. On Render, set `FRONTEND_URL` and `CORS_ORIGINS` to the new address so checkout
   redirects, email links and browser requests work.

### Step 5 — Payment webhooks

| Provider | Webhook URL | Secret to set |
|---|---|---|
| Stripe | `https://<api>/api/payments/stripe/webhook` | `STRIPE_WEBHOOK_SECRET` |
| Flutterwave | `https://<api>/api/payments/flutterwave/webhook` | `FLW_WEBHOOK_HASH` |

A plan is only activated when the webhook confirms payment. Details:
[docs/WEBHOOKS_SETUP.md](docs/WEBHOOKS_SETUP.md).

### Step 6 — Automatic backend deploys

The CI workflow can deploy the API after tests pass on `main`. In the GitHub
repository settings, under Secrets and variables → Actions:

- Secret `RENDER_DEPLOY_HOOK_URL` — from Render → service → Settings → Deploy Hook
- Variable `ENABLE_RENDER_DEPLOY` = `true`

Without these, deploy the API by hand from the Render dashboard after each merge.

### Step 7 — EA fleet schedule (optional)

On Render, add a **Cron Job** from the same repository with the same environment
variables:

- Build command: `pip install -r voltexai/backend/requirements.txt`
- Command: `cd voltexai && python -m scripts.run_fleet`
- Schedule: `*/5 * * * *` (covers M15 and slower timeframes)

Without it, deployments only act when a user presses **Run fleet**.

Add a second cron job for the daily review email, with the same build command:
`cd voltexai && python -m scripts.send_fleet_reviews`, schedule `0 18 * * *`. A
weekly digest job runs `python -m scripts.send_digest` (e.g. `0 6 * * 1`). Both
need an email provider (`EMAIL_PROVIDER=resend`, `RESEND_API_KEY`, `EMAIL_FROM`).

### Step 8 — Sign-up, login and email

**Keep the API awake.** On Render's free plan the API sleeps after about 15
minutes idle and takes up to a minute to wake. The site wakes it as soon as a
page opens, and the login and sign-up forms show *Starting the VoltexAI
server…* and wait instead of failing. The `voltexai-keepalive` GitHub Actions
workflow pings `/health` every 10 minutes, so it rarely sleeps at all. That's
free for this public repository; set the repository variable
`ENABLE_KEEPALIVE=false` to stop it. A paid Render instance never sleeps.

**Use Supabase.** A free Render instance loses its disk whenever it restarts.
Without `DATABASE_URL`, every account disappears on the next sleep or deploy,
and users then see "Invalid email or password".

**Email confirmation.** Sign-up sends a confirmation link. The link opens
`/verify`, confirms the address and signs the user straight in. With
`REQUIRE_EMAIL_VERIFICATION=auto` (the default), confirmation is required only
when email can actually be sent: `EMAIL_PROVIDER=resend` with `RESEND_API_KEY`,
or `EMAIL_PROVIDER=smtp` with `SMTP_HOST`, `SMTP_USER` and `SMTP_PASSWORD`.
Setting the provider without its credentials never locks anyone out; sign-up
logs users straight in and startup prints a `CONFIG` warning naming what's
missing.

| Variable | Value |
|---|---|
| `EMAIL_PROVIDER` | `resend` (or `smtp`) |
| `RESEND_API_KEY` | from resend.com → API Keys |
| `EMAIL_FROM` | `VoltexAI <no-reply@yourdomain.com>` once your domain is verified in Resend. Before that, Resend only sends from `onboarding@resend.dev`, and only to your own Resend account email |
| `REQUIRE_EMAIL_VERIFICATION` | `auto` (default), `true` or `false` |
| `FRONTEND_URL` | the site address used in email links; defaults to `https://voltexai.vercel.app` in production. Set it to your domain later |

To send to anyone before you own a domain, use Gmail SMTP instead:
`EMAIL_PROVIDER=smtp`, `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`,
`SMTP_USER=<your Gmail>`, `SMTP_PASSWORD=<a Google app password>` and
`EMAIL_FROM=VoltexAI <your Gmail>`. Google requires 2-step verification for app
passwords and caps sending at about 500 emails a day.

Login refuses an unconfirmed account and sends a fresh link, with a *Resend*
button on the form. Sign-up, login, resend and password reset are rate-limited
per visitor. Behind Render's proxy the visitor's IP is read from the last
`X-Forwarded-For` hop (`TRUST_PROXY_HEADERS`, on in production).

### Step 9 — Speed on small servers

The API is tuned to stay quick on Render's free plan, which has about a tenth of
a CPU:

- **Shared results.** Signal scans, the quality scan, market mood and the
  dashboard are cached for 20–30 seconds. One visitor's request computes them;
  everyone else in that window gets the stored answer (repeat requests take a
  few milliseconds).
- **Prices within vendor limits.** Quotes are fetched in parallel. Crypto comes
  from Binance first. A real vendor price is reused for 60 seconds, and kept for
  up to 30 minutes if the vendor is busy, rather than switching to simulated
  prices. Twelve Data calls stay inside the free plan (8 a minute, 800 a day),
  with 300 a day kept for the analysis candles. When Twelve Data reports a
  limit, the API waits a minute, or until midnight UTC for the daily limit.
  On a paid Twelve Data plan, raise `TWELVEDATA_CREDITS_PER_MIN` and
  `TWELVEDATA_CREDITS_PER_DAY`.
- **Smaller first download.** Each page's code loads only when that page opens
  (the main file is about 95 kB compressed). Requests without a body skip an
  extra browser security round trip.
- **Every project address works.** Besides `voltexai.vercel.app`, the API
  accepts this project's own Vercel deployment and preview addresses
  (`voltexai-…-prime-axis-ict-trade.vercel.app`) and its Netlify previews,
  through `CORS_ORIGIN_REGEX`. Other sites are refused. Add a custom domain to
  `CORS_ORIGINS`.

For real-time prices on every forex, metal and index market, add the free OANDA
practice account (section 8): the API streams OANDA's live bid/ask with no
request limits. For more CPU and no sleeping, Render's Starter plan is the next
step.

### Step 10 — Check it

- `https://<api>/health/ready` returns OK when the database is reachable.
- `https://<api>/api/payments/plans` returns five plans, each with four periods.
- `https://<api>/api/copilot/status` shows whether the Copilot has a key and which
  data source it will use.
- Sign up on the web app, open Markets, and place a paper trade.
- Open Copilot, ask for a top-down on EURUSD, and confirm a paper proposal.
- Open EA Fleet, backtest FX Sniper, and deploy it.
- Press Ctrl+K and type `top-down gold`.
- Open the Trading Desk, pick BTCUSD and check that the engine chart says
  *Live data · binance*. Set a stop and buy on paper, then check the position
  shows its stop and target.
- Under Account → Connect Claude, create a token and run the Claude Code command
  it shows.

> If Render doesn't redeploy after a merge, open the service and choose
> **Manual Deploy → Deploy latest commit**, or set up Step 6.

Other targets: Docker on your own server and Netlify are covered in
[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) and [docs/GO_LIVE.md](docs/GO_LIVE.md);
GitLab CI with Firebase Hosting is in
[../docs/DEPLOY_GITLAB_FIREBASE.md](../docs/DEPLOY_GITLAB_FIREBASE.md).

---

## 7. Environment variables

Set these on the API host. Only the first group is required.

| Group | Variables | Notes |
|---|---|---|
| **Core (required)** | `ENVIRONMENT`, `DATABASE_URL`, `JWT_SECRET`, `FRONTEND_URL`, `BASE_URL`, `CORS_ORIGINS` | `JWT_SECRET` must be 32+ random characters |
| **AI** | `ANTHROPIC_API_KEY`, `CLAUDE_MODEL` (default `claude-opus-5-5`), `CLAUDE_MAX_TOKENS` (16000) | Without a key the AI Terminal, Copilot and AI command interpretation are off; signal rationales fall back to a rule-based text, and the instant command bar still works |
| **Copilot** | `COPILOT_EFFORT` (`medium`), `COPILOT_MAX_TOOL_ROUNDS` (8), `COPILOT_FALLBACKS` (`true`), `COPILOT_MAX_RISK_PCT` (2.0), `COPILOT_PROPOSAL_TTL_MIN` (15), `COPILOT_EXECUTION_ENABLED` (`true`) | Set `COPILOT_EXECUTION_ENABLED=false` for analysis only |
| **Hosted MCP & AI writer** | `HOSTED_MCP_ENABLED` (`true`), `HOSTED_MCP_ALLOW_LIVE` (`false`), `AI_WRITER_EFFORT` (`low`) | `/mcp` endpoint; fleet review and email prose |
| **EA Fleet** | `FLEET_ALLOW_LIVE` (`false`), `FLEET_MAX_DEPLOYMENTS` (10) | Leave live off until you have tested on demo |
| **MCP server** | `MCP_BROKER`, `MCP_TRANSPORT`, `MCP_MAX_ORDER_SIZE`, `MCP_MAX_OPEN_POSITIONS`, `MCP_MAX_DAILY_LOSS`, `MCP_SYMBOL_ALLOWLIST`, `MCP_KILL_SWITCH` | Only where you run `mcp_server` |
| **Speed & limits** | `TWELVEDATA_CREDITS_PER_MIN` (8), `TWELVEDATA_CREDITS_PER_DAY` (800), `TWELVEDATA_CANDLE_RESERVE` (300), `VENDOR_QUOTE_REFRESH_S` (60), `CORS_ORIGIN_REGEX` | Match the credits to your Twelve Data plan. The regex allows this project's preview addresses |
| **Market data** | `MARKET_DATA_PROVIDER`, `TWELVEDATA_API_KEY`, `FINNHUB_API_KEY`, `ALPHAVANTAGE_API_KEY` | `auto` picks the first provider with a key, else simulated prices. The Copilot, Top-Down, signals and backtests use Twelve Data first, then Alpha Vantage, for real candles. Crypto (BTC, ETH, SOL, BNB, XRP) is live without any key, from Binance's public market data. TradingView charts always show TradingView's live feed |
| **Brokers** | `BROKER`, `OANDA_API_TOKEN`, `OANDA_ACCOUNT_ID`, `OANDA_ENVIRONMENT`, `ALPACA_API_KEY`, `ALPACA_API_SECRET`, `ALPACA_BASE_URL`, `PAPER_STARTING_BALANCE`, `REQUIRE_KYC_FOR_LIVE` | See [section 8](#8-from-paper-to-a-live-account) |
| **Stripe** | `STRIPE_SECRET_KEY`, `STRIPE_PUBLISHABLE_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_PRICE_<PLAN>`, `STRIPE_PRICE_<PLAN>_ANNUAL` | Price IDs are optional; without them the amount is sent inline |
| **Flutterwave** | `FLW_SECRET_KEY`, `FLW_PUBLIC_KEY`, `FLW_ENCRYPTION_KEY`, `FLW_WEBHOOK_HASH`, `USD_TO_ZMW_RATE` | Mobile money and African cards |
| **Email** | `EMAIL_PROVIDER` (`console`, `smtp`, `resend`), `EMAIL_FROM`, `SMTP_*`, `RESEND_API_KEY` | `console` only writes to the log |
| **Telegram & MT5** | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_FREE_CHANNEL`, `TELEGRAM_VIP_CHANNEL`, `TELEGRAM_WEBHOOK_SECRET`, `MT5_GATEWAY_KEY`, `TRADINGVIEW_WEBHOOK_SECRET` | Signal delivery and the Expert Advisor |

Full list with defaults: `backend/.env.example` and `backend/config.py`. Never
commit real keys; set them in the host's dashboard.

---

## 8. From paper to a live account

`BROKER` decides where orders go:

| `BROKER` | Orders go to |
|---|---|
| `paper` (default) | Built-in simulated broker. No real money. It holds each position's stop and target and closes the position at them |
| `oanda` | OANDA only |
| `alpaca` | Alpaca only |
| `router` | OANDA for forex, metals, indices and energy; Alpaca for stocks and crypto; paper for anything not configured |

If the chosen broker's keys are missing, the API falls back to paper.

Move up one stage at a time:

1. **Paper.** Leave `BROKER=paper`. Learn the flow with simulated money.
2. **Demo with real prices.** Set `OANDA_API_TOKEN` and `OANDA_ACCOUNT_ID` from an
   OANDA practice account, keep `OANDA_ENVIRONMENT=practice`, set `BROKER=oanda` or
   `router`, and add a market-data key. Check that orders, stops, targets and
   position sizes match what you asked for, and that Reconciliation shows no
   discrepancies.
3. **Small live account.** Only after stage 2 is clean: switch the token and
   account ID to a live account and set `OANDA_ENVIRONMENT=live`. For Alpaca, point
   `ALPACA_BASE_URL` at the live host. Start with the smallest position size, and
   consider `REQUIRE_KYC_FOR_LIVE=true`.

Read [docs/TRADING.md](docs/TRADING.md) before stage 3. The liquidity backtest
currently runs on synthetic candles and says so in its output; treat its results as
a test of the logic, not as evidence of live performance.

---

## 9. Plans and billing

| Plan | Monthly | AI calls / day | Adds |
|---|---|---|---|
| Free | $0 | 10 | Delayed prices, community, session replays |
| Starter | $19 | 60 | Real-time data, calendar, basic journal, pattern scanner |
| Trader | $49 | 300 | VIP Pro Signals, full pattern library, chart vision, advanced journal |
| Pro | $99 | 800 | MT5 Expert Advisor, copy trading, prop-firm challenges, backtest critique |
| Elite | $199 | 2,500 | 1:1 monthly call, public API access, priority support |

Each paid plan can be billed four ways. Longer periods cost less per month:

| Period | Discount | Trader example |
|---|---|---|
| Monthly | none | $49.00 |
| 3 months | 5% | $139.65 |
| 6 months | 10% | $264.60 |
| Annual | 2 months free (about 17%) | $490.00 |

All prices and discounts live in `backend/services/pricing_service.py` and the
`PLAN_*_USD` settings. Change them there and the catalog, checkout amounts,
receipts and the Pricing page all follow.

---

## 10. CI/CD

`.github/workflows/voltexai-ci.yml` runs on every push that touches `voltexai/`:

- Backend test suite
- Frontend production build
- Dependency audit (advisory)
- Optional deploy jobs from `main`, each switched on by a repository variable:
  `ENABLE_VERCEL_DEPLOY`, `ENABLE_NETLIFY_DEPLOY`, `ENABLE_RENDER_DEPLOY`

`.github/workflows/voltexai-keepalive.yml` pings the API's `/health` every 10
minutes so the free Render instance doesn't sleep. Set the repository variable
`ENABLE_KEEPALIVE=false` to stop it, and `VOLTEXAI_API_URL` if the API moves.

---

## 11. API overview

Interactive reference: `https://<api>/docs`. Written reference:
[docs/API_REFERENCE.md](docs/API_REFERENCE.md).

```
/api/auth         register · login · refresh · verify · resend-verification · forgot · reset · me
/api/markets      instruments · quotes · candles · movers · WS stream
/api/signals      scanner board · quality scan · per-symbol signal · top-down · deep analysis · rationale
/api/pro-signals  VIP feed · performance · MT5 pull
/api/liquidity    map · assess · news board · backtest
/api/arbitrage    scan · quotes · status · run (paper)
/api/patterns     chart-pattern scanner
/api/trade        account · positions · orders · reconciliation
/api/autotrade    automated execution settings
/api/ai           chat · stream · signal · analyze-chart
/api/copilot      status · candles · stream (SSE) · proposals · confirm · reject
/api/strategies   catalog · backtest · optimize · preset backtests · saved strategies
/api/fleet        deployments · deploy · pause · resume · close · run
/api/command      interpret (AI command bar)
/api/mcp          info · tokens (create · list · revoke)      /mcp   hosted MCP server
/api/fleet/review daily fleet review (engine numbers, Claude summary)
/api/payments     plans · stripe/flutterwave checkout · webhooks · store · cancel
/api/coin         Voltex Coin wallet and redemption
/api/mailing      newsletter subscribe · campaigns · digest
/api/journal      trade journal          /api/kyc        submit · status · review
/api/referrals    referral program       /api/community  posts and social
/api/directory    prop firms · brokers   /api/fund       AUM summary · enquiry
/api/tenant       white-label tenants    /api/admin      analytics (admin only)
/health  ·  /health/ready
```

---

## 12. More documentation

| Document | Covers |
|---|---|
| [docs/GO_LIVE.md](docs/GO_LIVE.md) | Full launch runbook |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Docker, Expo and alternative hosts |
| [docs/TRADING.md](docs/TRADING.md) | Brokers, order types, risk controls |
| [docs/MARKET_DATA.md](docs/MARKET_DATA.md) | Data providers and fallbacks |
| [docs/WEBHOOKS_SETUP.md](docs/WEBHOOKS_SETUP.md) | Stripe, Flutterwave, Telegram, TradingView |
| [docs/SIGNALS_SAAS.md](docs/SIGNALS_SAAS.md) | Pro Signals product |
| [docs/VOLTEX_COIN.md](docs/VOLTEX_COIN.md) | Cashback and redemption rules |
| [docs/WHITE_LABEL.md](docs/WHITE_LABEL.md) | Running VoltexAI for another brand |
| [docs/INTEGRATION_GUIDE.md](docs/INTEGRATION_GUIDE.md) | Using the API from other systems |
| [docs/PITCH_DECK.md](docs/PITCH_DECK.md) | Investor story |
| [mt5/README.md](mt5/README.md) | Installing the Expert Advisor |
| [mcp_server/README.md](mcp_server/README.md) | MCP server for Claude Desktop and other AI agents |

---

## 13. Disclaimer

VoltexAI provides **technology and educational analysis, not personalised
investment advice**. Trading leveraged products carries a high risk of loss, and
most retail traders lose money. Signals, backtests, Copilot analysis, EA results
and scanner output are not guarantees, and AI output can be wrong; check every
proposal before you confirm it. AUM and performance figures shown in the app and deck are
**illustrative model figures**, not audited live results. Hypothetical and
backtested results have inherent limitations and do not represent actual trading.
Managed programs are offered only where lawful and to eligible investors. Directory
listings are editorial reference, not endorsements.

— OFA / PrimeAxis ICT · Built for African traders.
