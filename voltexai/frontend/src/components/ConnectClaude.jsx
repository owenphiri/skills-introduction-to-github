// src/components/ConnectClaude.jsx — personal access tokens for the hosted MCP
// server, so a trader can connect Claude Code (or any MCP client) to their account.
import { useEffect, useState } from "react";
import { api } from "../services/api";

function Copy({ text }) {
  const [done, setDone] = useState(false);
  return (
    <button type="button" className="vx-btn-ghost vx-btn-sm"
      onClick={() => navigator.clipboard?.writeText(text).then(() => { setDone(true); setTimeout(() => setDone(false), 1500); })}>
      {done ? "Copied ✓" : "Copy"}
    </button>
  );
}

export function ConnectClaude() {
  const [info, setInfo] = useState(null);
  const [tokens, setTokens] = useState([]);
  const [name, setName] = useState("Claude Code");
  const [fresh, setFresh] = useState(null);       // {token, ...} shown once
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const load = () => api.get("/api/mcp/tokens").then((r) => setTokens(r.tokens)).catch(() => {});
  useEffect(() => {
    api.get("/api/mcp/info").then(setInfo).catch(() => {});
    load();
  }, []);

  async function create(e) {
    e.preventDefault();
    setBusy(true); setErr("");
    try {
      setFresh(await api.post("/api/mcp/tokens", { name }));
      load();
    } catch (e2) { setErr(e2.message); } finally { setBusy(false); }
  }

  async function revoke(id) {
    setErr("");
    try { await api.del(`/api/mcp/tokens/${id}`); load(); } catch (e2) { setErr(e2.message); }
  }

  if (!info) return null;
  if (!info.enabled) return null;
  const tok = fresh?.token || "<your token>";
  const cli = `claude mcp add --transport http voltexai ${info.url} --header "Authorization: Bearer ${tok}"`;
  const json = JSON.stringify({ mcpServers: { voltexai: {
    type: "http", url: info.url, headers: { Authorization: `Bearer ${tok}` } } } }, null, 2);

  return (
    <section className="vx-card vx-mcp">
      <h2>Connect Claude (MCP)</h2>
      <p className="vx-muted">
        Use VoltexAI from Claude Code or any MCP client: {info.tools.length} tools for live analysis,
        your account and paper trades. Claude can propose a trade, but nothing is placed until you
        tell it to confirm{info.live_execution ? "" : ", and live-money accounts can only be traded from the Copilot"}.
      </p>

      {fresh ? (
        <div className="vx-mcp-fresh">
          <b>Your new token — copy it now, it won't be shown again:</b>
          <div className="vx-mcp-code"><code>{fresh.token}</code><Copy text={fresh.token} /></div>
          <b>Claude Code</b>
          <div className="vx-mcp-code"><code>{cli}</code><Copy text={cli} /></div>
          <b>Other clients (.mcp.json)</b>
          <div className="vx-mcp-code"><pre>{json}</pre><Copy text={json} /></div>
          <button type="button" className="vx-btn-secondary vx-btn-sm" onClick={() => setFresh(null)}>Done</button>
        </div>
      ) : (
        <form className="vx-mcp-form" onSubmit={create}>
          <input value={name} maxLength={60} onChange={(e) => setName(e.target.value)} aria-label="Token name" />
          <button className="vx-btn-primary" disabled={busy}>{busy ? "Creating…" : "Create token"}</button>
        </form>
      )}
      {err && <div className="vx-info">{err}</div>}

      {tokens.length > 0 && (
        <table className="vx-mcp-tokens">
          <thead><tr><th>Name</th><th>Token</th><th>Created</th><th>Last used</th><th /></tr></thead>
          <tbody>{tokens.map((t) => (
            <tr key={t.id}>
              <td>{t.name}</td><td><code>{t.prefix}…</code></td>
              <td>{new Date(t.created_at).toLocaleDateString()}</td>
              <td>{t.last_used_at ? new Date(t.last_used_at).toLocaleString() : "never"}</td>
              <td><button className="vx-btn-ghost vx-btn-sm" onClick={() => revoke(t.id)}>Revoke</button></td>
            </tr>
          ))}</tbody>
        </table>
      )}
      <p className="vx-fineprint">A token gives full access to your VoltexAI tools. Keep it secret and revoke it
        if it leaks. Endpoint: <code>{info.url}</code></p>
    </section>
  );
}
