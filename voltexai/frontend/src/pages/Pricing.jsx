// src/pages/Pricing.jsx
import { useEffect, useState } from "react";
import { useSearchParams, Link } from "react-router-dom";
import { paymentsService } from "../services/payments";
import { coinService } from "../services/coin";
import { geoService } from "../services/ecosystem";
import { useAuth } from "../contexts/AuthContext";
import { Testimonials } from "../components/Testimonials";
import { useI18n } from "../i18n";
import { subscribersService } from "../services/hub";

const PRICING_FAQ = [
  { q: "Is there really a free plan?",
    a: "Yes — Free is free forever. You get 10 AI Copilot calls a day, delayed market prices, community access and live-session replays, with no card required to start." },
  { q: "What billing periods can I choose from?",
    a: "Four, with the same features on each — the longer you commit, the more you save off the monthly rate: Monthly (pay as you go), 3 months (save 5%), 6 months (save 10%) and Annual (2 months free, about 17% off). Pick any of them with the selector above; the price updates instantly." },
  { q: "Why would I pay for a longer period?",
    a: "Purely to lock in a lower effective monthly rate — a 6-month plan is the same product as monthly, just 10% cheaper per month, and annual is ~17% cheaper. There's no obligation to renew, and you can cancel before the next period. Longer periods are a discount for committing, not a performance promise." },
  { q: "Can I upgrade or downgrade later?",
    a: "Anytime. Upgrades unlock the new tier's products immediately; downgrades take effect at the end of your current billing period, so you keep what you paid for until then." },
  { q: "How do I pay?",
    a: "Internationally, by card (Visa, Mastercard, Amex) through Stripe. In Africa, by mobile money — MTN MoMo, Airtel Money, M-Pesa — or local cards through Flutterwave, billed in ZMW and other local currencies." },
  { q: "Which plans include VIP Pro Signals?",
    a: "VIP Pro Signals — the Free and VIP Telegram channels plus in-app feed — are included from the Trader tier upward (Trader, Pro and Elite). Starter is a learn-the-markets tier without live signals or execution." },
  { q: "Can I cancel anytime?",
    a: "Yes. Cancel whenever you like and you keep full access through the end of the period you've already paid for — no lock-in, no cancellation fees." },
  { q: "Do you charge in my local currency?",
    a: "Prices are set in USD and shown in Zambian Kwacha (and other local currencies) for African customers. Flip the Africa / International toggle above to see your region's pricing." },
  { q: "What happens when I hit my daily AI limit?",
    a: "Each tier has a daily AI Copilot allowance (10 on Free up to 2,500 on Elite). If you reach it, the Copilot pauses until the next day — everything else on your plan keeps working. Upgrade any time for a higher limit." },
];

const MAX_REDEEM_PCT = 30, VXC_PER_USD = 100;
function coinDiscount(priceUsd, balance) {
  if (!priceUsd) return 0;
  const maxOff = priceUsd * (MAX_REDEEM_PCT / 100);
  return Math.round(Math.min(maxOff, (balance || 0) / VXC_PER_USD) * 100) / 100;
}

export default function Pricing() {
  const { user } = useAuth();
  const { t } = useI18n();
  const [plans, setPlans] = useState([]);
  const [live, setLive] = useState(null);      // real platform numbers
  useEffect(() => { subscribersService.live().then((r) => setLive(r.stats)).catch(() => {}); }, []);
  const [coins, setCoins] = useState(null);
  const [geo, setGeo] = useState(null);
  const [currency, setCurrency] = useState("USD");
  const [billing, setBilling] = useState(null);
  const [interval, setInterval] = useState("month"); // "month" | "year"
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [params] = useSearchParams();
  const reason = params.get("reason");
  const checkoutStatus = params.get("checkout");

  useEffect(() => {
    paymentsService.listPlans().then((r) => {
      // API returns { billing, plans }; tolerate a bare array for safety.
      const list = Array.isArray(r) ? r : r.plans;
      setPlans(list || []);
      if (!Array.isArray(r)) setBilling(r.billing);
    }).catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    if (user) coinService.wallet().then((w) => setCoins(w.balance)).catch(() => {});
  }, [user]);

  useEffect(() => {
    geoService.config(user?.country).then((g) => {
      setGeo(g);
      setCurrency(g.detected_currency || "USD");
    }).catch(() => {});
  }, [user]);

  const annual = interval === "year";
  const cc = geo?.currencies?.find((c) => c.code === currency)
    || { code: "USD", symbol: "$", per_usd: 1, rail: "stripe" };
  const money = (usd) => {
    const v = usd * cc.per_usd;
    const n = v >= 100 ? Math.round(v) : Math.round(v * 100) / 100;
    return `${cc.symbol}${n.toLocaleString()}`;
  };

  // Billing periods for the selector. Prefer the catalog from the API; fall
  // back to the known four so the UI still renders before /plans resolves.
  const PERIODS = billing?.periods?.length ? billing.periods : [
    { interval: "month", label: "Monthly", discount_pct: 0, months: 1 },
    { interval: "quarter", label: "3 months", discount_pct: 5, months: 3 },
    { interval: "semiannual", label: "6 months", discount_pct: 10, months: 6 },
    { interval: "year", label: "Annual", discount_pct: 17, months: 12 },
  ];
  const activePeriod = PERIODS.find((o) => o.interval === interval) || PERIODS[0];
  // Per-plan figures for the selected period (usd_total / usd_monthly_equiv /
  // savings_usd / discount_pct), computed server-side in pricing_service.
  const planPeriod = (p) => (p.periods || []).find((o) => o.interval === interval) || null;

  async function startCheckout(plan, provider) {
    setError(""); setBusy(`${plan}-${provider}`);
    try {
      if (!user) { window.location.href = "/login"; return; }
      let res;
      if (provider === "stripe") {
        res = await paymentsService.stripeCheckout(plan, interval);
      } else {
        // Flutterwave charges in a local African currency; fall back to ZMW
        const flwCcy = cc.rail === "flutterwave" ? cc.code : "ZMW";
        res = await paymentsService.flutterwaveCheckout({
          plan, interval, currency: flwCcy, phone: user.phone,
        });
      }
      window.location.href = res.checkout_url;
    } catch (e) {
      setError(e.message || "Checkout failed");
    } finally {
      setBusy("");
    }
  }

  return (
    <div className="vx-pricing">
      <header className="vx-pricing-header">
        <h1>{t("price.title")}</h1>
        <p>{t("price.sub")}</p>

        {coins > 0 && (
          <div className="vx-coin-banner" style={{ maxWidth: 640, margin: "0 auto 1rem" }}>
            🪙 You have <b>{coins.toLocaleString()} VXC</b> — up to <b>{MAX_REDEEM_PCT}% off</b> your
            first payment, applied automatically. <Link to="/coin" className="vx-inline-link">Wallet →</Link>
          </div>
        )}
        {reason === "upgrade" && (
          <div className="vx-banner vx-banner--info">
            That feature needs a paid plan. Pick one below to unlock it.
          </div>
        )}
        {checkoutStatus === "cancelled" && (
          <div className="vx-banner vx-banner--warn">
            Checkout cancelled — no charges made.
          </div>
        )}
        {checkoutStatus === "success" && (
          <div className="vx-banner vx-banner--success">
            Payment received — your plan is being activated. Refresh in a moment.
          </div>
        )}

        <div className="vx-currency-bar">
          <label className="vx-currency-select">
            🌍 Currency
            <select value={currency} onChange={(e) => setCurrency(e.target.value)}>
              {(geo?.currencies || [{ code: "USD", name: "US Dollar", symbol: "$" }]).map((c) => (
                <option key={c.code} value={c.code}>{c.code} · {c.name} ({c.symbol})</option>
              ))}
            </select>
          </label>
          <span className="vx-currency-rail">
            {cc.rail === "flutterwave" ? "Mobile money & cards" : "Card · Stripe"}
          </span>
        </div>
        {geo?.reach && (
          <p className="vx-billing-note">
            🌐 Available in <b>{geo.reach.countries} countries</b> · {geo.reach.languages} languages ·
            {" "}{geo.reach.currencies} currencies · card + mobile money
          </p>
        )}

        <div className="vx-billing-toggle vx-billing-toggle--multi" role="group" aria-label="Billing period">
          {PERIODS.map((opt) => (
            <button
              key={opt.interval}
              className={interval === opt.interval ? "active" : ""}
              onClick={() => setInterval(opt.interval)}
            >
              {opt.label}
              {opt.discount_pct > 0 && (
                <span className="vx-save-pill">−{opt.discount_pct}%</span>
              )}
            </button>
          ))}
        </div>
        {activePeriod?.months > 1 && (
          <p className="vx-billing-note">
            {interval === "year" && billing?.label
              ? `Billed yearly — ${billing.label}. Cancel anytime.`
              : `Billed every ${activePeriod.months} months — save ${activePeriod.discount_pct}% vs monthly. Cancel anytime.`}
          </p>
        )}

        <div className="vx-pricing-trust">
          {live?.users > 0 && (
            <span className="vx-trust-text">
              <b>{live.users.toLocaleString()}</b> registered {live.users === 1 ? "trader" : "traders"}
              {live.countries > 1 && <> in <b>{live.countries} countries</b></>}
              {live.signals_closed > 0 && live.signal_win_rate !== null && (
                <> · <b>{live.signal_win_rate}%</b> win rate on {live.signals_closed} closed VIP signals</>
              )}
            </span>
          )}
          {billing?.discount_pct ? (
            annual ? (
              <span className="vx-trust-chip is-on">✓ Saving {billing.discount_pct}% with annual</span>
            ) : (
              <button className="vx-trust-chip" onClick={() => setInterval("year")}>
                Save {billing.discount_pct}% — switch to annual
              </button>
            )
          ) : null}
        </div>
      </header>

      {error && <div className="vx-error">{error}</div>}

      <div className="vx-plan-grid">
        {plans.map((p) => {
          const isCurrent = user?.plan === p.id;
          const isPaid = p.id !== "free";
          return (
            <div key={p.id} className={`vx-plan vx-plan--${p.id}`}>
              <div className="vx-plan-head">
                <h2>{p.name}</h2>
                {p.id === "elite" && <span className="vx-badge">Most powerful</span>}
                {p.id === "pro" && <span className="vx-badge vx-badge--accent">Popular</span>}
                {p.id === "starter" && <span className="vx-badge vx-badge--soft">Best value</span>}
              </div>
              {p.tagline && <p className="vx-plan-tagline">{p.tagline}</p>}
              {(() => {
                // all figures convert from the plan's USD base into the selected currency
                const fmt = (usd) => money(usd);
                const pp = planPeriod(p);
                const months = pp?.months || 1;
                // headline is always the per-month equivalent; the period total
                // and savings sit beneath it
                const perMonthUsd = pp ? pp.usd_monthly_equiv : p.usd;
                const periodTotalUsd = pp ? pp.usd_total : p.usd;
                const savedUsd = pp ? pp.savings_usd : 0;
                const periodLabel = pp?.label || activePeriod?.label || "";
                return (
                  <div className="vx-plan-price-wrap">
                    <div className="vx-plan-price">
                      <span className="vx-price-amount">
                        {p.id === "free" ? "Free" : fmt(perMonthUsd)}
                      </span>
                      {isPaid && <span className="vx-price-period">/month</span>}
                    </div>
                    {isPaid && months > 1 && (
                      <p className="vx-price-annual">
                        {fmt(periodTotalUsd)} billed {periodLabel.toLowerCase()}
                        {savedUsd > 0 && <span className="vx-price-saved"> · save {fmt(savedUsd)}</span>}
                      </p>
                    )}
                    {isPaid && months === 1 && p.annual_discount_pct > 0 && (
                      <button className="vx-price-switch" onClick={() => setInterval("year")}>
                        Save {p.annual_discount_pct}% with annual
                      </button>
                    )}
                    {isPaid && coins > 0 && (() => {
                      const off = coinDiscount(periodTotalUsd, coins);
                      return off > 0 ? (
                        <p className="vx-coin-save">🪙 −${off} with VXC on your first payment</p>
                      ) : null;
                    })()}
                  </div>
                );
              })()}
              <ul className="vx-plan-features">
                {p.features.map((f) => <li key={f}>{f}</li>)}
              </ul>

              {isCurrent ? (
                <button className="vx-btn-current" disabled>{t("price.currentPlan")}</button>
              ) : p.id === "free" ? (
                <a href="/signup" className="vx-btn-secondary">{t("price.startFree")}</a>
              ) : cc.rail === "flutterwave" ? (
                <button
                  className="vx-btn-primary"
                  disabled={busy === `${p.id}-flutterwave`}
                  onClick={() => startCheckout(p.id, "flutterwave")}
                >
                  {busy === `${p.id}-flutterwave` ? "…" : t("price.payMomo")}
                </button>
              ) : (
                <button
                  className="vx-btn-primary"
                  disabled={busy === `${p.id}-stripe`}
                  onClick={() => startCheckout(p.id, "stripe")}
                >
                  {busy === `${p.id}-stripe` ? "…" : t("price.payCard")}
                </button>
              )}

              {p.id !== "free" && (
                <p className="vx-plan-finetext">
                  {cc.rail === "flutterwave"
                    ? "MTN MoMo · Airtel Money · M-Pesa · Visa/Mastercard"
                    : "Visa · Mastercard · Amex · Secured by Stripe"}
                </p>
              )}
            </div>
          );
        })}
      </div>

      <section className="vx-pricing-social">
        <div className="vx-pricing-social-head">
          <span className="vx-eyebrow">Loved across the globe</span>
          <h2>Traders who bet on themselves — and won.</h2>
          <p className="vx-muted">
            Join a community spanning 14+ countries. Trade Smart. Trade Safe. Trade Consistently.
          </p>
        </div>
        <Testimonials limit={3} />
      </section>

      <section className="vx-pricing-faq">
        <div className="vx-pricing-social-head">
          <span className="vx-eyebrow">Questions</span>
          <h2>Everything you need to know</h2>
        </div>
        <div className="vx-faq-list">
          {PRICING_FAQ.map((f, i) => (
            <details key={i} className="vx-faq-item">
              <summary>{f.q}</summary>
              <p>{f.a}</p>
            </details>
          ))}
        </div>
      </section>

      <section className="vx-pricing-cta">
        <div>
          <h2>Financial freedom — bridging the gap.</h2>
          <p>
            Start free today, upgrade the moment you're ready. Pay monthly, or
            commit for 3 months (−5%), 6 months (−10%) or a year (−17%) to lock
            in a lower rate. Cancel anytime.
          </p>
        </div>
        <div className="vx-pricing-cta-actions">
          {user ? (
            <a href="#top" className="vx-btn-primary" onClick={(e) => { e.preventDefault(); window.scrollTo({ top: 0, behavior: "smooth" }); }}>
              Choose your plan
            </a>
          ) : (
            <>
              <a href="/signup" className="vx-btn-primary">Get started free</a>
              <a href="/login" className="vx-btn-secondary">I already have an account</a>
            </>
          )}
          <small className="vx-muted">No card required to start · Cancel anytime</small>
        </div>
      </section>
    </div>
  );
}
