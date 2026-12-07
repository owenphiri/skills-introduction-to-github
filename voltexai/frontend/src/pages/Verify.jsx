// src/pages/Verify.jsx — email verification landing (linked from the verify email)
import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { authService } from "../services/auth";
import { useAuth } from "../contexts/AuthContext";
import { WakeNotice } from "../components/WakeNotice";

export default function Verify() {
  const [params] = useSearchParams();
  const [state, setState] = useState("verifying"); // verifying | ok | error
  const [email, setEmail] = useState("");
  const [resent, setResent] = useState("");
  const token = params.get("token");
  const { refreshUser } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    if (!token) { setState("error"); return; }
    authService.verify(token)
      .then(async (r) => {
        setState("ok");
        if (r.access_token) {                     // the API signed us in
          await refreshUser();
          setTimeout(() => navigate("/desk", { replace: true }), 1500);
        }
      })
      .catch(() => setState("error"));
  }, [token, refreshUser, navigate]);

  return (
    <div className="vx-auth-page">
      <div className="vx-auth-card vx-center">
        <div className="vx-logo" style={{ marginBottom: 16 }}>
          <span className="vx-logo-mark">⚡</span> Voltex<span className="vx-logo-ai">AI</span>
        </div>
        {state === "verifying" && <><p className="vx-muted">Verifying your email…</p><WakeNotice /></>}
        {state === "ok" && (
          <>
            <h2>You're verified ✅</h2>
            <p className="vx-muted">Your account is active and you're signed in. Taking you to
              your Trading Desk…</p>
            <Link to="/desk" className="vx-btn-primary vx-btn-block" style={{ marginTop: 16 }}>
              Open the Trading Desk
            </Link>
          </>
        )}
        {state === "error" && (
          <>
            <h2>Link invalid or expired</h2>
            <p className="vx-muted">Links expire after 3 days. Enter your email for a fresh one.</p>
            <form className="vx-form" onSubmit={(e) => { e.preventDefault();
              authService.resendVerification(email).then(() => setResent("If that account needs confirming, a new link is on its way."))
                .catch((er) => setResent(er.message)); }}>
              <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com" aria-label="Email" />
              <button className="vx-btn-primary" disabled={!!resent}>Send a new link</button>
            </form>
            {resent && <p className="vx-muted">{resent}</p>}
            <Link to="/login" className="vx-btn-secondary vx-btn-block" style={{ marginTop: 16 }}>
              Go to login
            </Link>
          </>
        )}
      </div>
    </div>
  );
}
