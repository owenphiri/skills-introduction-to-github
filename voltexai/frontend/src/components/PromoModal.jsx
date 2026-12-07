// src/components/PromoModal.jsx — conversion CTA with live platform numbers.
// Full-screen promo shown once per session, remembered, dismissible.
import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";

// Never interrupt someone who is already signing up, logging in or confirming.
const QUIET_PATHS = ["/login", "/signup", "/verify", "/forgot", "/reset", "/pay", "/success"];
import { useAuth } from "../contexts/AuthContext";
import { subscribersService } from "../services/hub";

// Real numbers only: registered traders, countries and the closed VIP signal record.
function proofLine(s) {
  if (!s) return "";
  const parts = [];
  if (s.users > 0) parts.push(`${s.users.toLocaleString()} registered ${s.users === 1 ? "trader" : "traders"}`);
  if (s.countries > 1) parts.push(`${s.countries} countries`);
  if (s.signals_closed > 0 && s.signal_win_rate !== null) {
    parts.push(`${s.signal_win_rate}% win rate on ${s.signals_closed} closed VIP signals`);
  }
  return parts.join(" · ");
}

const KEY = "vx_promo_seen_v1";

export function PromoModal() {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  const quiet = QUIET_PATHS.some((p) => pathname.startsWith(p));
  const [stats, setStats] = useState(null);

  useEffect(() => {
    if (open) subscribersService.live().then((r) => setStats(r.stats)).catch(() => {});
  }, [open]);

  useEffect(() => {
    let seen = false;
    try { seen = sessionStorage.getItem(KEY) === "1"; } catch { /* ignore */ }
    if (seen || user || quiet) return;            // don't nag logged-in users or mid-sign-up
    const t = setTimeout(() => setOpen(true), 2600);
    return () => clearTimeout(t);
  }, [user, quiet]);

  const close = () => {
    setOpen(false);
    try { sessionStorage.setItem(KEY, "1"); } catch { /* ignore */ }
  };

  if (!open || quiet) return null;
  return (
    <div className="vx-promo-backdrop" onClick={close}>
      <div className="vx-promo" onClick={(e) => e.stopPropagation()}>
        <button className="vx-promo-x" onClick={close} aria-label="Close">×</button>
        <div className="vx-promo-ribbon">LAUNCH OFFER · LAUNCH OFFER · LAUNCH OFFER</div>

        <div className="vx-promo-brand"><span className="vx-logo-mark">⚡</span> Voltex<span className="vx-logo-ai">AI</span></div>
        <h2 className="vx-promo-head">See the trade<br />before it happens</h2>
        <p className="vx-promo-sub">
          Stop guessing. <b>Voltex AI</b> scores every setup 0–100 and streams only the
          <b> A+ signals</b> — with entries, SL, TP1–TP4 and live management.
        </p>

        {proofLine(stats) && (
          <div className="vx-promo-rating">
            <span className="vx-muted">{proofLine(stats)}</span>
          </div>
        )}

        <ul className="vx-promo-list">
          <li>🔥 A+ setups only — weak signals auto-rejected</li>
          <li>🎯 1:3R+ TP ladder on every trade</li>
          <li>📲 Free & VIP Telegram + MT5 auto-execution</li>
          <li>📊 Verified win-rate &amp; performance dashboard</li>
        </ul>

        <Link to="/pricing" className="vx-promo-cta" onClick={close}>
          Get AI Trading Plans <span>→</span>
        </Link>
        <button className="vx-promo-dismiss" onClick={close}>Maybe later</button>
      </div>
    </div>
  );
}
