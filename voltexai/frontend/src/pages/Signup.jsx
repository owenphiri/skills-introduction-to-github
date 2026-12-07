// src/pages/Signup.jsx
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { COUNTRIES, COUNTRY_BY_NAME, flagEmoji } from "../data/countries";
import { authService } from "../services/auth";
import { WakeNotice } from "../components/WakeNotice";

// Shown after sign-up when the account must be confirmed by email.
function CheckInbox({ email, message }) {
  const [state, setState] = useState("");
  return (
    <div className="vx-auth-page">
      <div className="vx-auth-card vx-inbox">
        <div className="vx-inbox-icon" aria-hidden="true">📧</div>
        <h2>Check your email</h2>
        <p>{message || <>We've sent a confirmation link to <b>{email}</b>.</>}</p>
        <p className="vx-muted">The link signs you straight in. It can take a minute to arrive,
          so check your spam or promotions folder too.</p>
        <WakeNotice />
        <button type="button" className="vx-btn-secondary vx-btn-block" disabled={state === "busy" || state === "sent"}
          onClick={() => { setState("busy"); authService.resendVerification(email)
            .then(() => setState("sent")).catch(() => setState("error")); }}>
          {state === "sent" ? "New link sent ✓" : state === "busy" ? "Sending…" : "Resend link"}
        </button>
        {state === "error" && <p className="vx-error">Couldn't send right now. Try again in a minute.</p>}
        <Link to="/login" className="vx-btn-primary vx-btn-block">I've confirmed, log me in</Link>
      </div>
    </div>
  );
}

export default function Signup() {
  const [form, setForm] = useState({
    full_name: "", email: "", password: "",
    country: "Zambia", dial: "+260", phone: "",
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState(null);     // {email, message} awaiting confirmation
  const { register } = useAuth();
  const navigate = useNavigate();

  const update = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const onCountry = (e) => {
    const name = e.target.value;
    const c = COUNTRY_BY_NAME[name];
    setForm((f) => ({ ...f, country: name, dial: c?.dial || f.dial }));
  };

  async function onSubmit(e) {
    e.preventDefault();
    setError("");
    if (form.password.length < 8) {
      setError("Password must be at least 8 characters");
      return;
    }
    setBusy(true);
    try {
      let referral_code;
      try { referral_code = localStorage.getItem("vx_ref") || undefined; } catch { /* ignore */ }
      const { dial, phone, ...rest } = form;
      const fullPhone = phone ? `${dial}${phone.replace(/[^0-9]/g, "").replace(/^0+/, "")}` : "";
      const res = await register({
        ...rest,
        phone: fullPhone,
        email: form.email.trim().toLowerCase(),
        ...(referral_code ? { referral_code } : {}),
      });
      if (res?.verification_required) setPending({ email: res.email, message: res.message });
      else navigate("/desk", { replace: true });
    } catch (err) {
      setError(err.message || "Registration failed");
    } finally {
      setBusy(false);
    }
  }

  if (pending) return <CheckInbox email={pending.email} message={pending.message} />;

  return (
    <div className="vx-auth-page vx-signup-split">
      <aside className="vx-join-panel">
        <span className="vx-eyebrow">⚡ Join the winning team</span>
        <h2>Stop guessing. <span className="vx-grad">Start trading with an edge.</span></h2>
        <p className="vx-join-sub">
          Africa's AI trading terminal puts pro-grade signals, live markets and a real
          trade desk in your pocket — funded by mobile money, built for you.
        </p>
        <ul className="vx-join-benefits">
          <li>🧠 <b>AI that mentors you</b> — Claude-powered analysis & ICT/SMC academy</li>
          <li>⚡ <b>Signals that mean business</b> — ranked setups with entry, stop & targets</li>
          <li>💹 <b>Trade risk-free today</b> — paper desk with $100k, go live when you're ready</li>
          <li>📈 <b>Real-time markets</b> — forex, crypto, metals, indices & stocks</li>
          <li>💳 <b>Pay your way</b> — MTN, Airtel, M-Pesa or card</li>
        </ul>
        <div className="vx-join-proof">
          <span>Free forever plan</span><span>·</span>
          <span>No card required</span><span>·</span>
          <span>30-second signup</span>
        </div>
      </aside>

      <div className="vx-auth-card vx-auth-card--wide">
        <header className="vx-auth-header">
          <h1>Create your free account</h1>
          <p className="vx-auth-tag">⚡ You're 30 seconds from the terminal — no card, cancel anytime</p>
        </header>

        <form onSubmit={onSubmit} className="vx-form">
          <label>
            Full name
            <input
              type="text" autoComplete="name"
              value={form.full_name} onChange={update("full_name")}
              placeholder="Owen Phiri"
            />
          </label>
          <label>
            Email
            <input
              type="email" required autoComplete="email"
              value={form.email} onChange={update("email")}
              placeholder="you@example.com"
            />
          </label>
          <label>
            Password
            <input
              type="password" required minLength={8}
              autoComplete="new-password"
              value={form.password} onChange={update("password")}
              placeholder="At least 8 characters"
            />
          </label>
          <div className="vx-form-row">
            <label>
              Country
              <select value={form.country} onChange={onCountry}>
                {COUNTRIES.map((c) => (
                  <option key={c.code} value={c.name}>{flagEmoji(c.code)} {c.name}</option>
                ))}
              </select>
            </label>
            <label>
              Mobile (for MoMo payments)
              <div className="vx-phone-group">
                <select className="vx-dial-select" value={form.dial} onChange={update("dial")}
                        aria-label="Country dial code">
                  {COUNTRIES.map((c) => (
                    <option key={c.code} value={c.dial}>{flagEmoji(c.code)} {c.dial}</option>
                  ))}
                </select>
                <input
                  type="tel" autoComplete="tel"
                  value={form.phone} onChange={update("phone")}
                  placeholder="977123456"
                />
              </div>
            </label>
          </div>

          <WakeNotice />
          {error && <div className="vx-error">{error}</div>}

          <button type="submit" disabled={busy} className="vx-btn-primary">
            {busy ? "Creating account…" : "Claim my free account →"}
          </button>
          <p className="vx-join-microcopy">
            Join traders across Zambia, Nigeria, Kenya, Ghana & South Africa. Trade smart,
            trade safe, trade consistently.
          </p>
        </form>

        <div className="vx-auth-links">
          <span>Already a member?</span>
          <Link to="/login">Sign in</Link>
        </div>
      </div>
    </div>
  );
}
